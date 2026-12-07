import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

import requests

default_message = "Hii"


default_phone_number = "+910000000000"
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

    payload = "SmsMessageSid=SM00000000000000000000000000000000&NumMedia=0&ProfileName=Test+User&MessageType=text&SmsSid=SM00000000000000000000000000000000&WaId=PHONE_NUMBER_PLACEHOLDER&SmsStatus=received&Body=BODY_PLACEHOLDER&To=whatsapp%3A%2B14155238886&NumSegments=1&ReferralNumMedia=0&MessageSid=SM00000000000000000000000000000000&AccountSid=AC00000000000000000000000000000000&ChannelMetadata=%7B%22type%22%3A%22whatsapp%22%2C%22data%22%3A%7B%22context%22%3A%7B%22ProfileName%22%3A%22Test+User%22%2C%22WaId%22%3A%22PHONE_NUMBER_PLACEHOLDER%22%7D%7D%7D&From=whatsapp%3A%2BPHONE_NUMBER_PLACEHOLDER&ApiVersion=2010-04-01"
    payload = payload.replace("PHONE_NUMBER_PLACEHOLDER", phone_number)
    payload = payload.replace("BODY_PLACEHOLDER", quote_plus(prompt))
    url = "http://localhost:8000/api/whatsapp/webhook/"
    response = requests.post(
        url,
        data=payload,
        headers={"content-type": "application/x-www-form-urlencoded"},
    )

    root = ET.fromstring(response.text)
    message_text = root.find("Message").text
    print(f"\nAssistant: {message_text}\n\n")
