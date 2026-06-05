import os
import logging
from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import ResourceNotFoundError, HttpResponseError, AzureError
from io import BytesIO
import pandas as pd
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

class BlobStorageService():
    def __init__(self):
    
        connection_string = os.getenv("STORAGE_ACCOUNT_CONNECTION_STRING") 
        if not connection_string:
            raise ValueError("STORAGE_ACCOUNT_CONNECTION_STRING environment variable not set")
    
        # Create a BlobServiceClient
        self.blob_service_client = BlobServiceClient.from_connection_string(connection_string)
    
    def write_file(self, container_name:str, path:str, filename:str, data):
        blob = f"{path}/{filename}"
        blob_client = self.blob_service_client.get_blob_client(container=container_name, blob=blob)
        # Upload the data to the blob
        blob_client.upload_blob(data, overwrite=True)
    
    
    def read_file(self, container_name:str, path:str, filename:str)->bytes:
        try:
            blob = f"{path}/{filename}"
            blob_client = self.blob_service_client.get_blob_client(container=container_name, blob=blob)

            # Download blob content
            stream = blob_client.download_blob()
            content = stream.readall()  
            return content

        except ResourceNotFoundError:
            logging.error(f"**********************************+\nFile not found {blob}: {e.message}")
        except HttpResponseError as e:
            logging.error(f"**********************************+\nHTTP error reading file {blob}: {e.message}")
        except AzureError as e:
            logging.error(f"**********************************+\nAzure error reading file {blob}: {e.message}") 
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error reading file {blob}: {str(e)}")

        return b""  # Return empty bytes on error
    
    def file_exists(self, container_name:str, path:str, filename:str):
        blob = f"{path}/{filename}"
        blob_client = self.blob_service_client.get_blob_client(container=container_name, blob=blob)
        exists = blob_client.exists()
        return exists

    def get_file_creation_datetime(self, container_name: str, path: str, filename: str):
        """
        Returns the creation datetime of a blob file in Azure Blob Storage.
        """
        try:
            blob = f"{path}/{filename}"
            blob_client = self.blob_service_client.get_blob_client(container=container_name, blob=blob)

            properties = blob_client.get_blob_properties()
            creation_time = properties.creation_time

            if creation_time is not None:
                creation_time = creation_time.astimezone(ZoneInfo("America/Bogota"))
                return creation_time.isoformat()

        except ResourceNotFoundError:
            logging.error(f"**********************************+\nFile not found {blob}")
        except HttpResponseError as e:
            logging.error(f"**********************************+\nHTTP error getting properties for file {blob}: {e.message}")
        except AzureError as e:
            logging.error(f"**********************************+\nAzure error getting properties for file {blob}: {e.message}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error getting properties for file {blob}: {str(e)}")

        return None

    def list_files(self, container_name: str, path: str):
        """
        Returns a list of file names in the given folder (path) of a container.
        """
        try:
            container_client = self.blob_service_client.get_container_client(container_name)
            # Ensure path ends with '/'
            prefix = path.rstrip("/") + "/"
            blobs = container_client.list_blobs(name_starts_with=prefix)
            # Return only the file names (without the path prefix)
            files = []
            for blob in blobs:
                name = blob.name
                if name.startswith(prefix):
                    files.append(name[len(prefix):])
                else:
                    files.append(name)
            return files
        except AzureError as e:
            logging.error(f"**********************************+\nAzure error listing files in {container_name}/{path}: {e}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error listing files in {container_name}/{path}: {str(e)}")
            
        return []
    
    def read_files_as_dataframes(self, container: str, folder_path: str, selector: str = None) -> pd.DataFrame:
        """
        Lists files in the given container/folder, loads only those that contain the
        selector in their filename, and returns a concatenated DataFrame.
        """
        files = self.list_files(container, folder_path)
        matched = [f for f in files if selector in f] if selector else files

        dataframes = []
        for filename in matched:
            # Expecting the service to provide a way to read file bytes
            # (e.g., read_file or download_file returning bytes)
            
            content = self.read_file(container, folder_path, filename)

            # Convert bytes content to DataFrame based on file extension
            buffer = BytesIO(content)
            lower_name = filename.lower()

            if lower_name.endswith(".csv"):
                df = pd.read_csv(buffer)

            elif lower_name.endswith((".xls", ".xlsx")):
                df = pd.read_excel(buffer)

            elif lower_name.endswith(".json"):
                df = pd.read_json(buffer)

            elif lower_name.endswith(".parquet"):
                df = pd.read_parquet(buffer)

            else:
                # Skip unsupported extensions
                continue

            dataframes.append(df)

        if not dataframes:
            return pd.DataFrame()
        
        return pd.concat(dataframes, ignore_index=True)
    

    def read_file_by_selector(self, container: str, path: str, selector: str):
        files = self.list_files(container, path)
        matched = [f for f in files if selector in f] if selector else files
        if not matched:
            logging.warning(f"No files found in {container}/{path}")
            return None
        
        return {
            "filename": matched[0],
            "content": self.read_file(container, path, matched[0])
        } 
