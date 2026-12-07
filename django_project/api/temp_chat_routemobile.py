import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

import requests

default_message = "Hii"

default_phone_number = "+918117014347"
phone_number = input(
    f"Enter the user phone number with country code (just enter for {default_phone_number}): "
)
if not phone_number:
    print(f"Using default number: {default_phone_number}")
    phone_number = default_phone_number
phone_number = phone_number.replace("+", "").replace(" ", "").replace("-", "")

while True:
    prompt = input(f"Enter the user message (enter blank for '{default_message}'): ")
    if not prompt:
        print(f"Sending '{default_message}'")
        prompt = default_message
    else:
        default_message = prompt

    prompt = prompt.replace('\\n', '\n')

    payload_text = {
        "messages": [
            {
                "id": "e36beb34-9491-11f0-9e21-0a58a9feac02",
                "from": phone_number,
                "type": "text",
                "timestamp": "1758030558",
                "text": {"body": prompt},
            }
        ],
        "contacts": [{"profile": {"name": "Ghanshyam Agrawal"}, "wa_id": phone_number}],
        "brand_msisdn": "918895028101",
        "request_id": "e36beb34-9491-11f0-9e21-0a58a9feac02",
    }

    payload_image = {
            "messages": [
                {
                    "id": "9ff1a942-c36d-11f0-b062-0a58a9feac02",
                    "from": phone_number,
                    "type": "image",
                    "timestamp": "1763353601",
                    "image": {
                        "mime_type": "image/jpeg",
                        "sha256": "n5MNF9TiBWlYpZpAvjsce4HMvTEjNybj5xMyLe9AMe0=",
                        "id": "1350110683422754",
                        "media_url": prompt
                    }
                }
            ],
            "contacts": [
                {
                    "profile": {
                        "name": "Ghanshyam Agrawal"
                    },
                    "wa_id": phone_number
                }
            ],
            "brand_msisdn": "918895028101",
            "request_id": "9ff1a942-c36d-11f0-b062-0a58a9feac02",
            "upload_url": prompt
        }

    url = "http://localhost:8000/api/route_mobile/whatsapp/webhook/"
    response = requests.post(url, json=payload_image if prompt.startswith('https://') else payload_text)

    print(f"\nAssistant: \n{response.text}\n\n")
