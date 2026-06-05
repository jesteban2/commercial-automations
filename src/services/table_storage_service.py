import os
import logging
from azure.data.tables import TableServiceClient
from azure.core.exceptions import ResourceNotFoundError, HttpResponseError, AzureError
from io import BytesIO
import pandas as pd
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

class TableStorageService():
    def __init__(self):
    
        connection_string = os.getenv("STORAGE_ACCOUNT_CONNECTION_STRING") 
        if not connection_string:
            raise ValueError("STORAGE_ACCOUNT_CONNECTION_STRING environment variable not set")
    
        # Create a BlobServiceClient
        self.table_service_client = TableServiceClient.from_connection_string(connection_string)
    

    def save_table_entity(self, table_name: str, entity: dict):
        """
        Creates or updates an entity in an Azure Table Storage table.
        The entity must contain PartitionKey and RowKey.
        """

        if "PartitionKey" not in entity or "RowKey" not in entity:
            raise ValueError("Entity must contain PartitionKey and RowKey")

        try:
            self.create_table(table_name)
            table_client = self.table_service_client.get_table_client(table_name)
            table_client.upsert_entity(entity=entity)
            return True

        except AzureError as e:
            logging.error(f"**********************************+\nAzure error saving entity in table {table_name}: {e}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error saving entity in table {table_name}: {str(e)}")

        return False

    def read_table_entity(self, table_name: str, partition_key: str, row_key: str):
        """
        Returns a single entity from Azure Table Storage.
        """
        try:
            table_client = self.table_service_client.get_table_client(table_name)
            entity = table_client.get_entity(partition_key=partition_key, row_key=row_key)
            return dict(entity)

        except ResourceNotFoundError:
            logging.warning(
                f"Entity not found in table {table_name}. PartitionKey={partition_key}, RowKey={row_key}"
            )
        except AzureError as e:
            logging.error(f"**********************************+\nAzure error reading entity from table {table_name}: {e}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error reading entity from table {table_name}: {str(e)}")

        return None

    def create_table_entity(self, table_name: str, entity: dict):
        """
        Creates a new entity in Azure Table Storage.
        Fails if the entity already exists.
        """
        try:
            table_client = self.table_service_client.get_table_client(table_name)
            table_client.create_entity(entity=entity)
            return True
        except AzureError as e:
            logging.error(f"**********************************+\nAzure error creating entity in table {table_name}: {e}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error creating entity in table {table_name}: {str(e)}")

        return False

    def update_table_entity(self, table_name: str, entity: dict, mode="replace"):
        """
        Updates an existing entity in Azure Table Storage.
        mode can be 'replace' or 'merge'.
        """
        try:
            table_client = self.table_service_client.get_table_client(table_name)
            table_client.update_entity(entity=entity, mode=mode)
            return True
        except AzureError as e:
            logging.error(f"**********************************+\nAzure error updating entity in table {table_name}: {e}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error updating entity in table {table_name}: {str(e)}")

        return False

    def delete_table_entity(self, table_name: str, partition_key: str, row_key: str):
        """
        Deletes an entity from Azure Table Storage.
        """
        try:
            table_client = self.table_service_client.get_table_client(table_name)
            table_client.delete_entity(partition_key=partition_key, row_key=row_key)
            return True
        except ResourceNotFoundError:
            logging.warning(
                f"Entity not found in table {table_name}. PartitionKey={partition_key}, RowKey={row_key}"
            )
        except AzureError as e:
            logging.error(f"**********************************+\nAzure error deleting entity from table {table_name}: {e}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error deleting entity from table {table_name}: {str(e)}")

        return False

    def query_table_entities(self, table_name: str, filter_query: str = None):
        """
        Returns a list of entities from Azure Table Storage.
        """
        try:
            table_client = self.table_service_client.get_table_client(table_name)

            if filter_query:
                entities = table_client.query_entities(query_filter=filter_query)
            else:
                entities = table_client.list_entities()

            return [dict(entity) for entity in entities]

        except AzureError as e:
            logging.error(f"**********************************+\nAzure error querying table {table_name}: {e}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error querying table {table_name}: {str(e)}")

        return []

    def get_all_table_entities(self, table_name: str):
        """
        Returns all entities from an Azure Table Storage table.
        """
        try:
            table_client = self.table_service_client.get_table_client(table_name)
            return [dict(entity) for entity in table_client.list_entities()]

        except AzureError as e:
            logging.error(f"**********************************+\nAzure error retrieving all entities from table {table_name}: {e}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error retrieving all entities from table {table_name}: {str(e)}")

        return []

    def create_table(self, table_name: str):
        """
        Creates an Azure Table Storage table.
        """
        try:
            self.table_service_client.create_table_if_not_exists(table_name=table_name)
            return True

        except AzureError as e:
            logging.error(f"**********************************+\nAzure error creating table {table_name}: {e}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error creating table {table_name}: {str(e)}")

        return False

    def delete_table(self, table_name: str):
        """
        Deletes an Azure Table Storage table.
        """
        try:
            self.table_service_client.delete_table(table_name=table_name)
            return True

        except ResourceNotFoundError:
            logging.warning(f"Table not found: {table_name}")
        except AzureError as e:
            logging.error(f"**********************************+\nAzure error deleting table {table_name}: {e}")
        except Exception as e:
            logging.error(f"**********************************+\nUnexpected error deleting table {table_name}: {str(e)}")

        return False