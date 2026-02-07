import re
import requests
import dateparser
from flask import Flask, request, jsonify
from datetime import datetime
import os
from dotenv import load_dotenv
import cloudinary
import cloudinary.uploader

# Load environment variables
load_dotenv()

# --- Configuration ---
NOTION_TOKEN = os.getenv("NOTION_TOKEN")
LINK_DATABASE_ID = os.getenv("LINK_DATABASE_ID")
EVENT_DATABASE_ID = os.getenv("EVENT_DATABASE_ID")
MEDIA_DATABASE_ID = os.getenv("MEDIA_DATABASE_ID")
DOCUMENT_DATABASE_ID = os.getenv("DOCUMENT_DATABASE_ID")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")

# Cloudinary Configuration
cloudinary.config(
  cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME"),
  api_key = os.getenv("CLOUDINARY_API_KEY"),
  api_secret = os.getenv("CLOUDINARY_API_SECRET"),
  secure = True
)

app = Flask(__name__)

HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Content-Type": "application/json",
    "Notion-Version": "2022-06-28"
}

# --- Helper Functions ---

def save_to_notion(db_id, properties):
    """Saves a page to the specified Notion database."""
    url = "https://api.notion.com/v1/pages"
    payload = {"parent": {"database_id": db_id}, "properties": properties}
    try:
        res = requests.post(url, json=payload, headers=HEADERS)
        if res.status_code == 200:
            print(f"✅ Success! Saved to Database: {db_id[:5]}...")
            return True
        else:
            print(f"❌ Notion Error: {res.status_code} - {res.text}")
            return False
    except Exception as e:
        print(f"❌ Network Error saving to Notion: {e}")
        return False

def process_text_message(text):
    """Parses text for links and events, then saves to Notion."""
    print(f"📩 New Message: {text}")
    
    links = re.findall(r'(https?://[^\s]+)', text)
    if links:
        for l in links:
            save_to_notion(LINK_DATABASE_ID, {
                "Name": {"title": [{"text": {"content": text[:50]}}]},
                "URL": {"url": l}
            })

    date_match = re.search(r'(\d{1,2}\s+\w+\s+\d{4})|tomorrow|today|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday', text, re.IGNORECASE)
    if date_match:
        date_str = date_match.group(0)
        dt = dateparser.parse(date_str, languages=['en'], settings={'PREFER_DATES_FROM': 'future'})
        if dt:
            save_to_notion(EVENT_DATABASE_ID, {
                "Name": {"title": [{"text": {"content": text[:50]}}]},
                "evenet type": {"date": {"start": dt.strftime("%Y-%m-%d")}}
            })

def process_media_message(msg_id, media_type, filename=None):
    """Universal handler with forced Public Access and Raw Resource Type."""
    print(f"📦 New {media_type.upper()} ID: {msg_id}")
    
    # 1. Get WhatsApp Media URL
    url = f"https://graph.facebook.com/v18.0/{msg_id}"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}"}
    
    try:
        media_info_res = requests.get(url, headers=headers)
        media_info = media_info_res.json()
        actual_url = media_info.get('url')

        if actual_url:
            # 2. Download Media Bytes
            media_data = requests.get(actual_url, headers=headers).content
            
            # 3. Aggressive Upload to Cloudinary
            print(f"☁️ Uploading {media_type} to Cloudinary...")
            
            # Force 'raw' for documents to fix the 401 and 'Failed to load' errors
            r_type = "raw" if media_type == 'document' else "image"
            
            # This specific command overrides dashboard security settings
            upload_res = cloudinary.uploader.upload(
                media_data, 
                resource_type=r_type,
                upload_preset="ml_default", # Ensure this is 'Unsigned' in your dashboard
                access_mode="public",       # CRITICAL: Overrides private settings
                type="upload",              # Ensures standard public delivery
                flags="attachment" if media_type == 'document' else None # Forces file download/view
            )
            
            public_url = upload_res.get("secure_url")

            if public_url:
                # 4. Save to Notion
                db_id = DOCUMENT_DATABASE_ID if media_type == 'document' else MEDIA_DATABASE_ID
                # Matches your Notion header 'Files'
                property_name = "Files" if media_type == 'document' else "Media"
                title_text = filename if filename else f"{media_type.capitalize()} {datetime.now().strftime('%H:%M')}"

                save_to_notion(db_id, {
                    "Title": {"title": [{"text": {"content": title_text}}]},
                    property_name: {
                        "files": [{
                            "name": filename if filename else "whatsapp_file.jpg",
                            "type": "external",
                            "external": {"url": public_url}
                        }]
                    }
                })
        else:
            print(f"❌ WhatsApp URL Error: {media_info}")
    except Exception as e:
        print(f"❌ Processing Error: {e}")

# --- Webhook ---

@app.route('/webhook', methods=['GET', 'POST'])
def whatsapp_webhook():
    if request.method == 'GET':
        if request.args.get("hub.verify_token") == VERIFY_TOKEN:
            return request.args.get("hub.challenge"), 200
        return "Failed", 403

    if request.method == 'POST':
        data = request.get_json()
        try:
            if 'entry' in data and data['entry']:
                changes = data['entry'][0].get('changes', [])
                if changes:
                    value = changes[0].get('value', {})
                    if 'messages' in value:
                        msg = value['messages'][0]
                        if msg['type'] == 'text':
                            process_text_message(msg['text']['body'])
                        elif msg['type'] == 'image':
                            process_media_message(msg['image']['id'], 'image')
                        elif msg['type'] == 'document':
                            doc_info = msg.get('document', {})
                            filename = doc_info.get('filename', 'document.pdf')
                            process_media_message(doc_info.get('id'), 'document', filename)
        except Exception as e:
            print(f"❌ Webhook Error: {e}")
            
        return jsonify({"status": "success"}), 200

if __name__ == "__main__":
    app.run(port=5000, debug=True)