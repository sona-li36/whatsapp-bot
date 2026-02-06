import re
import requests
import dateparser
from flask import Flask, request, jsonify
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
LINK_DB_ID = os.getenv("LINK_DATABASE_ID")
EVENT_DB_ID = os.getenv("EVENT_DATABASE_ID")
MEDIA_DB_ID = os.getenv("MEDIA_DATABASE_ID")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")

HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Content-Type": "application/json",
    "Notion-Version": "2022-06-28"
}
# ===================================================

def save_to_notion(db_id, properties):
    """Universal function to send data to any Notion database."""
    url = "https://api.notion.com/v1/pages"
    payload = {"parent": {"database_id": db_id}, "properties": properties}
    response = requests.post(url, json=payload, headers=HEADERS)
    return response.status_code == 200

@app.route('/webhook', methods=['GET', 'POST'])
def whatsapp_webhook():
    if request.method == 'GET':
        mode = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        challenge = request.args.get("hub.challenge")
        if mode == "subscribe" and token == VERIFY_TOKEN:
            return challenge, 200
        return "Verification Failed", 403

    if request.method == 'POST':
        data = request.get_json()
        try:
            val = data['entry'][0]['changes'][0]['value']
            if 'messages' in val:
                message_obj = val['messages'][0]
                
                # --- TYPE 1: TEXT MESSAGES (Links & Events) ---
                if message_obj['type'] == 'text':
                    text_body = message_obj['text']['body']
                    print(f"📩 Text received: {text_body}")

                    # A. Link Detection
                    links = re.findall(r'(https?://[^\s]+)', text_body)
                    if links:
                        for link in links:
                            save_to_notion(LINK_DB_ID, {
                                "Name": {"title": [{"text": {"content": text_body[:50]}}]},
                                "URL": {"url": link}
                            })

                    # B. Event/Date Detection
                    detected_date = dateparser.parse(text_body, settings={'PREFER_DATES_FROM': 'future'})
                    if detected_date:
                        save_to_notion(EVENT_DB_ID, {
                            "Name": {"title": [{"text": {"content": text_body[:50]}}]},
                            "Event Date": {"date": {"start": detected_date.strftime("%Y-%m-%d")}}
                        })

                # --- TYPE 2: IMAGES ---
                elif message_obj['type'] == 'image':
                    image_id = message_obj['image']['id']
                    caption = message_obj['image'].get('caption', 'WhatsApp Image')
                    print(f"🖼️ Image ID received: {image_id}")
                    
                    # For now, we save the ID. (Next step: Add Imgur/Cloudinary for public URL)
                    save_to_notion(MEDIA_DB_ID, {
                        "Name": {"title": [{"text": {"content": caption}}]},
                        "Source ID": {"rich_text": [{"text": {"content": image_id}}]},
                        "Date Added": {"date": {"start": datetime.now().strftime("%Y-%m-%d")}}
                    })

        except Exception as e:
            print(f"Error: {e}")
            
        return jsonify({"status": "success"}), 200

if __name__ == "__main__":
    app.run(port=5000, debug=True)