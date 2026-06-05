import os
import logging
from azure.storage.queue import QueueServiceClient, QueueClient, QueueMessage, BinaryBase64DecodePolicy, BinaryBase64EncodePolicy
from azure.core.exceptions import ResourceNotFoundError, HttpResponseError, AzureError, ResourceExistsError
from io import BytesIO
import pandas as pd
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

class QueueStorageService():
    def __init__(self):
    
        connection_string = os.getenv("STORAGE_ACCOUNT_CONNECTION_STRING") 
        if not connection_string:
            raise ValueError("STORAGE_ACCOUNT_CONNECTION_STRING environment variable not set")
        
        self.queue_service_client = QueueServiceClient.from_connection_string(connection_string)
    
    
 
    def create_queue(self, queue_name: str):
        queue_client = self.queue_service_client.get_queue_client(queue_name)
        try:
            return queue_client.create_queue()

        except ResourceExistsError:
            return None
        except Exception as e:
            logger.error(f"Error creating queue {queue_name}: {str(e)}")

    def delete_queue(self, queue_name: str):
        queue_client = self.queue_service_client.get_queue_client(queue_name)
        return queue_client.delete_queue()

    def add_message(self, queue_name: str, content: object | None, time_to_live: int | None = -1):
        queue_client = self.queue_service_client.get_queue_client(queue_name)
        return queue_client.send_message(content, time_to_live = time_to_live)

    def peek_messages(self, queue_name: str, max_messages: int = 1):
        queue_client = self.queue_service_client.get_queue_client(queue_name)
        return list(queue_client.peek_messages(max_messages=max_messages))

    def receive_messages(self, queue_name: str, messages_per_page: int = 5, max_messages: int | None = None, visibility_timeout: int | None = None):
        queue_client = self.queue_service_client.get_queue_client(queue_name)
        # Receive messages by batch
        messages = queue_client.receive_messages(messages_per_page=messages_per_page)
        for msg_batch in messages.by_page():
            for msg in msg_batch:
                yield(msg)

    def update_message(
        self,
        queue_name: str,
        message_id: str,
        pop_receipt: str,
        message_text: str,
        visibility_timeout: int = 30
    ):
        queue_client = self.queue_service_client.get_queue_client(queue_name)
        return queue_client.update_message(
            message_id=message_id,
            pop_receipt=pop_receipt,
            content=message_text,
            visibility_timeout=visibility_timeout
        )

    def delete_message(self, queue_name: str, message_id: str, pop_receipt: str):
        queue_client = self.queue_service_client.get_queue_client(queue_name)
        return queue_client.delete_message(message_id, pop_receipt)

    def get_queue_length(self, queue_name: str) -> int:
        queue_client = self.queue_service_client.get_queue_client(queue_name)
        properties = queue_client.get_queue_properties()
        return properties.approximate_message_count