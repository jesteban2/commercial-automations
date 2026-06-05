import requests
import os
import logging
from src.utils.utils import chunked, handle_error

log = logging.getLogger(__name__)

class LushaService:
    def __init__(self):
        self.base_url = "https://api.lusha.com"
        self.api_key = os.getenv("LUSHA_API_KEY")
        if not self.api_key:
            raise ValueError("LUSHA_API_KEY environment variable is not set")
    

    def search_contacts(self, company_names:list, company_domains:list, job_titles:list, contact_locations:list, limit:int=10):
        if not company_names and not company_domains:
            raise ValueError("Se requiere al menos un nombre de empresa o dominio")
        
        results = []
        if company_names:
            for chunk in chunked(company_names, size=50):
                # Query by company names
                body = {
                        "filters": {
                            "contacts": {
                                "include": {
                                    "jobTitles": job_titles,
                                    "locations": [{"country": l} for l in contact_locations]
                                }
                            },
                            "companies": {
                                "include": {
                                    "names": chunk
                                }
                            }
                        }
                    }
                results.extend(self.prospect(body))

        if company_domains:
            for chunk in chunked(company_domains, size=50):
                # Query by company domains
                body = {
                        "filters": {
                            "contacts": {
                                "include": {
                                    "jobTitles": job_titles,
                                    "locations": [{"country": l} for l in contact_locations]
                                }
                            },
                            "companies": {
                                "include": {
                                    "domains": chunk
                                }
                            }
                        }
                    }
                results.extend(self.prospect(body))

        return results
        
        

    def prospect(self, body:dict, limit:int=10):
        url = f"{self.base_url}/v3/contacts/prospecting"
        headers = {"api_key": self.api_key,"Content-Type": "application/json"}

        contacts = []
        page = 0
        try:
            while True:
                #Handle pagination
                body["pagination"] = {
                            "page": page,
                            "size": 50
                        }
                r = requests.post(
                    url,
                    json=body,
                    headers=headers
                )
                r.raise_for_status()

                data = r.json()
                page_results = data.get("results", [])

                if not page_results:
                    break

                contacts.extend(page_results)

                page += 1

            log.info(f"    Lusha → {len(contacts)} contactos encontrados")
            return contacts

        except requests.exceptions.HTTPError as e:
            handle_error(e, "Lusha")
            raise Exception(f"Error consultando contactos en Lusha. {e}") 
        except Exception as e:
            log.error(f"    Lusha error: {e}")
            raise Exception(f"Error consultando contactos en Lusha. {e}")
    
    def enrich_contacts(self, contact_ids:list):
        url = f"{self.base_url}/v3/contacts/enrich"

        headers = {
            "api_key": self.api_key,
            "Content-Type": "application/json",
        }

        contacts = []

        try:
            for chunk in chunked(contact_ids,100):
                r = requests.post(
                    url,
                    json={
                        "ids": [c for c in chunk],
                        "reveal": [
                            "emails",
                            "phones"
                        ]
                    },
                    headers=headers
                )
                r.raise_for_status()

                data = r.json()
                page_results = data.get("results", [])

                if not page_results:
                    break

                contacts.extend(page_results)
            return contacts

        except requests.exceptions.HTTPError as e:
            handle_error(e, "Lusha")
            raise Exception(f"Error consultando emails y teléfonos en Lusha. {e}")
        except Exception as e:
            log.error(f"    Lusha error: {e}")
            raise Exception(f"Error consultando emails y teléfonos en Lusha. {e}")


