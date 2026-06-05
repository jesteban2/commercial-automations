import azure.functions as func
import logging
import json

from src.marketing.customer_contact_processor import CustomerContactProcessor
from src.marketing.apollo_phones import ApolloPhones

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)

@app.route(route="commercial_automations")
def commercial_automations(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Python HTTP trigger function processed a request.')

    name = req.params.get('name')
    if not name:
        try:
            req_body = req.get_json()
        except ValueError:
            pass
        else:
            name = req_body.get('name')

    if name:
        return func.HttpResponse(f"Hello, {name}. This HTTP triggered function executed successfully.")
    else:
        return func.HttpResponse(
             "This HTTP triggered function executed successfully. Pass a name in the query string or in the request body for a personalized response.",
             status_code=200
        )

@app.route(route="marketing/search_company_contacts", methods=[func.HttpMethod.POST])
def search_company_contacts(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Python HTTP trigger function processed a request.')
    results=[]
    try:

        req_body = req.get_json()

        # with open("search_contact_body_excel.json", "w", encoding="utf-8") as json_file:
        #     json.dump(req_body, json_file, ensure_ascii=False, indent=4)

        prospect = CustomerContactProcessor()
        results = prospect.search_company_contacts(req_body)
    
    except ValueError:
        pass
    

    return func.HttpResponse(
            json.dumps(results),
            status_code=200
    )

@app.route(route="marketing/webhook/apollo_phones", methods=[func.HttpMethod.POST])
def apollo_phones(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Python HTTP trigger function processed a request.')
    results=[]
    try:
        req_body = req.get_json()
        phones = ApolloPhones()
        results = phones.phone_process(req_body)

    except ValueError:
        pass

    return func.HttpResponse(
            json.dumps(results),
            status_code=200
    )

@app.route(route="marketing/list_contacts", methods=[func.HttpMethod.GET])
def list_contacts(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Python HTTP trigger function processed a request.')
    results=[]
    try:
        prospect = CustomerContactProcessor()
        prospect.process_apollo_phones_queue()
        results = prospect.list_contacts()
        
    except ValueError:
        pass
    

    return func.HttpResponse(
            json.dumps(results),
            status_code=200
    )

@app.route(route="marketing/queue/process_apollo_phones", methods=[func.HttpMethod.POST])
def apollo_process_queue_phones(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Python HTTP trigger function processed a request.')
    results=[]
    try:
        prospect = CustomerContactProcessor()
        results = prospect.process_apollo_phones_queue()
        
    except ValueError:
        pass
    

    return func.HttpResponse(
            json.dumps(results),
            status_code=200
    )


