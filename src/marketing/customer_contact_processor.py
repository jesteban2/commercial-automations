from src.services.apollo_service import ApolloService
from src.services.lusha_service import LushaService
from src.services.blob_storage_service import BlobStorageService
from src.services.queue_storage_service import QueueStorageService
from src.utils.utils import clean_company_name
from datetime import datetime
from zoneinfo import ZoneInfo
from io import BytesIO
import pandas as pd
from thefuzz import fuzz
import ast

class CustomerContactProcessor:
    def __init__(self):
        self.storage_account = BlobStorageService()
        self.storage_container = "marketing"
        self.storage_path = "customer_contacts"

    def search_company_contacts(self, params:dict):
        companies = params.get("companies")
        if not companies:
            raise ValueError("El parámetro 'companies' es requerido")
        
        job_titles = params.get("jobTitles")
        if not job_titles:
            raise ValueError("El parámetro 'jobTitles' es requerido")
        
        force_refresh = params.get("forceRefresh",False)

        response = []
        company_names = []
        company_domains = []
        for c in companies:
            if c.get("domain"):
                company_domains.append(c.get("domain"))
            else:
                company_names.append(c.get("name"))
                             
        company_names = [clean_company_name(c) for c in company_names]

        contact_locations = params.get("locations",["Colombia"])

        # Búsqueda de contactos en Lusha
        contacts_to_exclude = []
        lusha_response = self.search_lusha_contacts(company_names, company_domains, job_titles, contact_locations, contacts_to_exclude, force_refresh=force_refresh)
        response.append(lusha_response)
        if len(lusha_response.get("results",[])) > 0:
            df = pd.DataFrame(lusha_response["results"])
            df = df[["firstName","lastName","companyName","channel","value"]]
            df["hasEmail"] = df["channel"].apply(lambda x: x=="email")
            df["hasPhone"] = df["channel"].apply(lambda x: x=="phone")

            df = (
                df.groupby(["firstName", "lastName", "companyName"], as_index=False, dropna=False)
                .agg(
                    hasEmail=("hasEmail", "sum"),
                    hasPhone=("hasPhone", "sum")
                )
            )
            df = df[(df["hasEmail"] > 0) & (df["hasPhone"] > 0)]
            contacts_to_exclude = df[["firstName", "lastName", "companyName"]].to_dict(orient="records")

        #Búsqueda de contactos en Apollo
        response.append(self.search_apollo_contacts(company_names, company_domains, job_titles, contact_locations, contacts_to_exclude, force_refresh=force_refresh))
        
        status = "success"
        messages = []
        for r in response:
            if r.get("status") == "Error":
                status = "Error"
            messages.extend(r.get("messages",[]))

        return {
            "status": status,
            "messages": messages
        }

    
    def search_lusha_contacts(self, company_names:list, company_domains: list, job_titles:list, contact_locations:list, contacts_to_exclude:list = None, force_refresh:bool = False):
        lusha = LushaService()
        results = []
        response = {
            "status": "Success",
            "messages": [],
            "results": results
        }
        try:
            contacts = lusha.search_contacts(company_names, company_domains, job_titles, contact_locations)
        except Exception as e:
            response["status"] = "Error"
            response["messages"].append(str(e))
            return response
        
        contact_company_domains = {c.get("id"): c.get("company",{}).get("domain","") for c in contacts if contacts}
        contact_ids = [c.get("id") for c in contacts if contacts]
        if not force_refresh:
            df = self.storage_account.read_files_as_dataframes(
            container=self.storage_container,
            folder_path=self.storage_path,
            selector="Lusha_"
            )
            if not df.empty:
                contacts_to_exclude.extend(
                            df[["firstName", "lastName", "companyName"]]
                            .drop_duplicates().to_dict(orient="records"))
                existing_ids = df["id"].astype(str).unique().tolist()
                contact_ids = [c for c in contact_ids if str(c) not in existing_ids]
        enriched_contacts = []
        if contact_ids:
            try:
                enriched_contacts = lusha.enrich_contacts(contact_ids)
            except Exception as e:
                response["status"] = "Error"
                response["messages"].append(str(e))
                return response
        else:
            response["messages"].append(f"0 contactos encontrados en Lusha")
            return response
        
        for ec in enriched_contacts:
            record = {
                "companyName": ec.get("company").get("name","") if ec.get("company") else "",
                "companyDomain": contact_company_domains.get(ec.get("id"),""),
                "country": ec.get("location").get("country","") if ec.get("location") else "",
                "id": ec.get("id"),
                "firstName": ec.get("firstName",""),
                "lastName": ec.get("lastName",""),
                "fullName": ec.get("fullName",""),
                "jobTitle": ec.get("jobTitle").get("title","") if ec.get("jobTitle") else "",
                "linkedinUrl": ec.get("socialLinks").get("linkedin","") if ec.get("socialLinks") else "",
                "channel": "",
                "value": "",
                "updateDate": "",
                "source": "Lusha"
            }
            if not ec.get("emails") and not ec.get("phones"):
                results.append(record.copy())
                continue

            for c in ec.get("emails",[]):
                record["channel"] = "email"
                record["value"] = c.get("email","")
                record["updateDate"] = c.get("updateDate")
                record["source"] = "Lusha"
                results.append(record.copy())
            
            for c in ec.get("phones",[]):
                record["channel"] = "phone"
                record["value"] = c.get("number","")
                record["updateDate"] = c.get("updateDate")
                record["source"] = "Lusha"
                results.append(record.copy())

        #Guardar datos de contactos en Azure
        df = pd.DataFrame(results)
        for id, group in df.groupby("id"):
            try:                
                # Write to Parquet in memory
                output_buffer = BytesIO()
                group.to_parquet(output_buffer, index=False)
                output_buffer.seek(0)

                filename = f"Lusha_{str(id)}.parquet"
                self.storage_account.write_file(
                    container_name=self.storage_container,
                    path=self.storage_path,
                    filename=filename,
                    data=output_buffer
                ) 
            except Exception as e:
                response["status"] = "Error"
                response["messages"].append(str(e))
                continue

        response["messages"].append(f"{len(enriched_contacts)} contactos encontrados en Lusha")
        return response


    def search_apollo_contacts(self, company_names:list, company_domains: list, job_titles:list, contact_locations:list, contacts_to_exclude:list = None, force_refresh:bool = False):    
        apollo = ApolloService()
        results = []
        response = {
            "status": "Success",
            "messages": [],
            "results": results
        }
        current_date = datetime.now(ZoneInfo("America/Bogota")).strftime("%Y-%m-%d")
        try:
            contacts = apollo.search_contacts(company_names, company_domains, job_titles, contact_locations)
        except Exception as e:
            response["status"] = "Error"
            response["messages"].append(str(e))
            return response

        refreshed_contact_dates = [{c.get("id"): c.get("last_refreshed_at")} for c in contacts if contacts]
        contact_ids = [c.get("id") for c in contacts if contacts and not self.is_excluded(c.get("first_name",""), c.get("last_name_obfuscated",""), c.get("organization",{}).get("name",""), contacts_to_exclude,obfuscate_last_name=True) ]
        
        if not force_refresh:
            df = self.storage_account.read_files_as_dataframes(
            container=self.storage_container,
            folder_path=self.storage_path,
            selector="Apollo_"
            )
            if not df.empty:
                existing_ids = df["id"].astype(str).unique().tolist()
                contact_ids = [c for c in contact_ids if str(c) not in existing_ids]
        
        enriched_contacts = []
        if contact_ids:
            try:
                enriched_contacts = apollo.people_enrichment_bulk(contact_ids)
            except Exception as e:
                response["status"] = "Error"
                response["messages"].append(str(e))
                return response
        else:
            response["messages"].append(f"0 contactos encontrados en Apollo")
            return response
        
        
        for ec in enriched_contacts:
            update_date = current_date

            refreshed_at = next(
                (list(item.values())[0] for item in refreshed_contact_dates if ec.get("id") in item),
                None
            )

            if refreshed_at:
                update_date = (
                    datetime.fromisoformat(refreshed_at)
                    .astimezone(ZoneInfo("America/Bogota"))
                    .strftime("%Y-%m-%d")
                )

            results.append({
                "companyName": ec.get("organization").get("name","") if ec.get("organization") else "",
                "companyDomain": ec.get("organization").get("primary_domain","") if ec.get("organization") else "",
                "country": ec.get("country"),
                "id": ec.get("id"),
                "firstName": ec.get("first_name",""),
                "lastName": ec.get("last_name",""),
                "fullName": ec.get("name",""),
                "jobTitle": ec.get("title",""),
                "linkedinUrl": ec.get("linkedin_url",""),
                "channel": "email" if ec.get("email") else "",
                "value": ec.get("email") if ec.get("email") else "",
                "updateDate": update_date,
                "source": "Apollo"
            })
        #Guardar datos de contactos en Azure
        df = pd.DataFrame(results)
        for id, group in df.groupby("id"):
            try:                
                # Write to Parquet in memory
                output_buffer = BytesIO()
                group.to_parquet(output_buffer, index=False)
                output_buffer.seek(0)

                filename = f"Apollo_{str(id)}.parquet"
                self.storage_account.write_file(
                    container_name=self.storage_container,
                    path=self.storage_path,
                    filename=filename,
                    data=output_buffer
                ) 
            except Exception as e:
                response["status"] = "Error"
                response["messages"].append(str(e))
                continue
        
        response["messages"].append(f"{len(enriched_contacts)} contactos encontrados en Apollo")
        return response
    
    def is_excluded(self, firstName:str, lastName:str, company_name:str, contacts_to_exclude:list, obfuscate_last_name:bool = False):
        
        for c in contacts_to_exclude:
            if self.company_matches(company_name, c.get("companyName","")):
                if self.name_matches(firstName, lastName, c, obfuscate_last_name):
                    return True
        return False


    def name_matches(self, firstName:str, lastName:str, contact_to_compare:dict, obfuscate_last_name:bool = False, threshold: float = 90.0):
        

        compare_first = contact_to_compare.get("firstName","").split(" ")[0].lower()
        compare_last = contact_to_compare.get("lastName","").split(" ")[-1].lower()

        if obfuscate_last_name and len(compare_last) > 1:
            compare_last = compare_last[:2] + "***" + compare_last[-1:] if compare_last else ""

        first_score = fuzz.ratio(firstName.lower(), compare_first)
        last_score = fuzz.ratio(lastName.lower(), compare_last)
        

        average_score = (first_score + last_score) / 2

        return average_score >= threshold
    
    def company_matches(self, company_name:str, company_to_compare:str, threshold: float = 80.0):
        score = fuzz.ratio(company_name.lower(), company_to_compare.lower())
        return score >= threshold
    
    def list_contacts(self, params:dict=None):

        df = self.storage_account.read_files_as_dataframes(
            container=self.storage_container,
            folder_path=self.storage_path,
            selector=".parquet"
        )
        if df.empty:
            return{
                "status": "Error",
                "messages": ["No se encontraron contactos almacenados"]
            }
        

        df = df.sort_values(by=["companyName","fullName","source","channel"])

        # Create channel_index as a consecutive number starting at 1
        # for each group defined by all columns except 'value'
        window_columns = [c for c in df.columns if c != "value"]

        df.to_csv("contacts_before_chindex.csv",index=False)
        df["channel_index"] = (
            df.groupby(window_columns, dropna=False)
            .cumcount()
            .add(1)
        )
        df.to_csv("contacts_after_chindex.csv",index=False)
        df["channel_index"] = df["channel_index"].fillna(0).astype(int)
        df.to_csv("contacts_after_chindex_int.csv",index=False)
        df["channel_pivot"] = df.apply(
            lambda row: "email_1"
            if pd.isna(row["channel"]) or str(row["channel"]).strip() == ""
            else f"{row['channel']}_{row['channel_index']}",
            axis=1
        )

        df = df.drop(columns=["channel", "channel_index"])

        df = df.pivot_table(
                index = [c for c in df.columns if c not in ["channel_pivot", "value"]],
                columns= "channel_pivot",
                values="value",
                aggfunc="first"
            ).reset_index()

        # Ensure email_1..email_5 and phone_1..phone_5 columns exist
        for col in [*(f"email_{i}" for i in range(1, 6)), *(f"phone_{i}" for i in range(1, 6))]:
            if col not in df.columns:
                df[col] = ""

        # Replace NaN values with empty strings
        df = df.fillna("")

        # Order contact columns as email_1, phone_1, email_2, phone_2, ...
        email_columns = []
        phone_columns = []
        for i in range(1, 6):
            idx = int(i)
            email_columns.extend([f"email_{idx}"])
            phone_columns.extend([f"phone_{idx}"])

        other_columns = [c for c in df.columns if c not in email_columns and c not in phone_columns]
        df = df[other_columns + email_columns + phone_columns]

        
        df = df.rename(columns={
            "companyName": "Empresa",
            "companyDomain": "Dominio",
            "country": "País",
            "firstName": "Nombre",
            "lastName": "Apellido",
            "fullName": "Nombre completo",
            "jobTitle": "Cargo",
            "linkedinUrl": "LinkedIn",
            "updateDate": "Fecha actualización",
            "source": "Fuente",
            "phone_1": "Teléfono_1",
            "phone_2": "Teléfono_2",
            "phone_3": "Teléfono_3",
            "phone_4": "Teléfono_4",
            "phone_5": "Teléfono_5",
            "email_1": "Email_1",
            "email_2": "Email_2",
            "email_3": "Email_3",
            "email_4": "Email_4",
            "email_5": "Email_5"
        })



        return {
            "status": "success",
            "results": df.to_dict(orient="records")
        }
    
    def process_apollo_phones_queue(self, params:dict=None):
        
        queue_storage = QueueStorageService()
        response_status = "success"
        response_messages = []
        msg_phones_count = 0
        for message in queue_storage.receive_messages("apollo-phones"):
            message_content = ast.literal_eval(message.content)
            df = self.storage_account.read_files_as_dataframes(
                container=self.storage_container,
                folder_path=self.storage_path,
                selector=f"Apollo_{message_content.get("id","")}.parquet"
            )
            if df.empty:
                response_status = "Info"
                response_messages.append(f"No se encontró registro para contacto con id {message_content.get("id")}")
                continue

            record = df.iloc[-1].to_dict()
            
            for p in message_content.get("phone_numbers",[]):
                raw_number = p.get("raw_number", "")

                if raw_number in df["value"].astype(str).values:
                    continue

                record["channel"] = "phone"
                record["value"] = raw_number
                df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
                msg_phones_count += 1
            try:                
                # Write to Parquet in memory
                output_buffer = BytesIO()
                df.to_parquet(output_buffer, index=False)
                output_buffer.seek(0)

                filename = f"Apollo_{str(record['id'])}.parquet"
                self.storage_account.write_file(
                    container_name=self.storage_container,
                    path=self.storage_path,
                    filename=filename,
                    data=output_buffer
                ) 
            except Exception as e:
                response_status = "Error"
                response_messages.append(f"Error actualizando teléfonos para contacto con id {record['id']}: {str(e)}")
                continue

            queue_storage.delete_message("apollo-phones", message.id, message.pop_receipt)
        
        response_messages.append(f"{str(msg_phones_count)} teléfonos procesados y alamacenados")
        return{
            "status": response_status,
            "messages": response_messages

        }
        
        


            


        
        
        