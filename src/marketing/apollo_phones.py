from src.services.queue_storage_service import QueueStorageService

class ApolloPhones():
    def __init__(self):
        self.queue_service = QueueStorageService()
        self.queue = "apollo-phones"

    def phone_process(self, data: dict):
        
        # filename = f"apollo_phones_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        # with open(filename, "w", encoding="utf-8") as json_file:
        #     json.dump(data, json_file, ensure_ascii=False, indent=4)
        
        self.queue_service.create_queue(self.queue)
        for person in data["people"]:
            self.queue_service.add_message(self.queue, person)

        return {"status": "success"}