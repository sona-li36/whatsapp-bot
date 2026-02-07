import os
import requests
from dotenv import load_dotenv

load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
# Using EVENT_DATABASE_ID as the target, assuming they are all the same based on .env
DATABASE_ID = os.getenv("EVENT_DATABASE_ID")

HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Content-Type": "application/json",
    "Notion-Version": "2022-06-28"
}

def get_database_properties():
    url = f"https://api.notion.com/v1/databases/{DATABASE_ID}"
    response = requests.get(url, headers=HEADERS)
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Connected to Database: {data.get('title', [{}])[0].get('text', {}).get('content', 'Untitled')}")
        print("\nAvailable Properties (Columns):")
        properties = data.get("properties", {})
        
        date_prop_name = None
        for name, details in properties.items():
            prop_type = details.get("type", "unknown")
            print(f"- Name: '{name}' | Type: {prop_type} | Repr: {repr(name)}")
            if prop_type == "date":
                date_prop_name = name
        
        if date_prop_name:
            print(f"\nAttempting to write using found date property: '{date_prop_name}'")
            write_url = "https://api.notion.com/v1/pages"
            payload = {
                "parent": {"database_id": DATABASE_ID},
                "properties": {
                    "Name": {"title": [{"text": {"content": "Debug Test Entry"}}]},
                    date_prop_name: {"date": {"start": "2026-02-08"}}
                }
            }
            write_res = requests.post(write_url, json=payload, headers=HEADERS)
            if write_res.status_code == 200:
                print("✅ Write successful!")
            else:
                print(f"❌ Write failed: {write_res.status_code} - {write_res.text}")
        else:
            print("\n❌ No 'date' property found in this database.")

    else:
        print(f"❌ Error fetching database: {response.status_code}")
        print(response.text)

if __name__ == "__main__":
    if not NOTION_TOKEN or not DATABASE_ID:
        print("❌ Error: Missing NOTION_TOKEN or DATABASE_ID in .env")
    else:
        get_database_properties()
