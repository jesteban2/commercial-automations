import requests
import os
from src.utils.utils import handle_error, chunked, is_running_in_azure
import logging

log = logging.getLogger(__name__)


class ApolloService:
    def __init__(self):
        self.base_url = "https://api.apollo.io"
        self.api_key = os.getenv("APOLLO_API_KEY")
        if not self.api_key:
            raise ValueError("APOLLO_API_KEY environment variable is not set")
        self.function_key = os.getenv("FUNCTION_APP_KEY")
        self.running_in_azure = is_running_in_azure()
        if self.running_in_azure and not self.function_key:
            raise ValueError("FUNCTION_APP_KEY environment variable is not set")
    
    def search_contacts(self, company_names:list, company_domains:list, job_titles:list, contact_locations:list, limit:int=10):
        if not company_names and not company_domains:
            raise ValueError("Se requiere al menos un nombre de empresa o dominio")
        
        results = []
        for c in company_names:
            # Query by company names
            body = {
                    "q_organization_name": c,
                    "person_titles": job_titles,
                    "person_locations": contact_locations

                }
            results.extend(self.people_search(body))

        for chunk in chunked(company_domains, 50):
            # Query by company domains
            body = {
                    "q_organization_domains_list": chunk,
                    "person_titles": job_titles,
                    "person_locations": contact_locations
                }
            results.extend(self.people_search(body))

        return results
    
    def people_search(self, body:dict):
        url = f"{self.base_url}/api/v1/mixed_people/api_search"
        headers = {"Content-Type": "application/json", "X-Api-Key": self.api_key}

        people = []
        page = 1
        try:
            while True:
                #Handle pagination
                body["page"] = page
                body["per_page"] = 10
                r = requests.post(
                    url,
                    json=body,
                    headers=headers
                )
                r.raise_for_status()
                data = r.json()
                page_results = data.get("people", [])

                if not page_results:
                    break
                
                people.extend(page_results)
                page += 1

            log.info(f"    Apollo → {len(people)} contactos encontrados")
            return people
        except requests.exceptions.HTTPError as e:
            handle_error(e, "Apollo")
            raise Exception(f"Error consultando contactos en Apollo. {e}")
        except Exception as e:
            log.error(f"    Apollo error: {e}")
            raise Exception(f"Error consultando contactos en Apollo. {e}")
    
    def people_enrichment(self, person_id:str):
        url = f"{self.base_url}/api/v1/people/match"
        headers = {"Content-Type": "application/json", "X-Api-Key": self.api_key}
        try:
            r = requests.post(
                url,
                json={"id": person_id},
                headers=headers
            )
            r.raise_for_status()
            return r.json().get("person", {})
        except Exception as e:
            log.error(f"    Apollo people enrichment error: {e}")
            raise Exception(f"Error consultando emails y teléfonos en Apollo. {e}")
        
    
    def people_enrichment_bulk(self, people_ids:list):
        # url = f"{self.base_url}/api/v1/people/bulk_match?reveal_phone_number=true&webhook_url=https://vp8v5cgx-7071.use2.devtunnels.ms/api/marketing/webhook/apollo_phones"
        # if self.running_in_azure:
        url = f"{self.base_url}/api/v1/people/bulk_match?reveal_phone_number=true&webhook_url=https://commercial-automations-functions-hbgabyasf2d9eyg5.centralus-01.azurewebsites.net/api/marketing/webhook/apollo_phones?code={self.function_key}"
        headers = {"Content-Type": "application/json", "X-Api-Key": self.api_key}
        
        try:
            results = []
            for chunk in chunked(people_ids, 10):
                body = {"details": [{"id": pid} for pid in chunk]}
                r = requests.post(
                    url,
                    json=body,
                    headers=headers
                )
                r.raise_for_status()
                results.extend(r.json().get("matches",[]))

            return results
        except Exception as e:
            log.error(f"    Apollo bulk people enrichment error: {e}")
            raise Exception(f"Error consultando emails y teléfonos en Apollo. {e}")
