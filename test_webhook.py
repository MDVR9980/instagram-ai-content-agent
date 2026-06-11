import os
import requests
from dotenv import load_dotenv

# Load configurations from .env
load_dotenv()
webhook_url = os.getenv("MAKE_WEBHOOK_URL")

# Prepare dummy payload to send to Make.com
payload = {
    "image_url": "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=800",
    "caption": "سلام! این یک پست تست برای ربات اینستاگرام من است. #هوش_مصنوعی"
}

print("Sending test payload to Make.com Webhook...")
response = requests.post(webhook_url, json=payload)
print("Response Status Code:", response.status_code)
print("Response Body:", response.text)