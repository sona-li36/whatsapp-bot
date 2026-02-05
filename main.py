import re
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

import os
from dotenv import load_dotenv

load_dotenv()

# ================== CONFIGURATION ==================
# 1. Your Permanent Token from Meta Business Settings
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")

# 2. Your Notion Integration Secret (starts with 'ntn_')
NOTION_TOKEN = os.getenv("NOTION_TOKEN")
# 3. Your 32-character Notion Database ID
DATABASE_ID = os.getenv("DATABASE_ID")

# 4. Your secret password (MUST MATCH what you type in Meta Dashboard)
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
# ===================================================

def save_to_notion(message_text, found_url):
    """Sends the extracted link and message to your Notion Database."""
    notion_url = "https://api.notion.com/v1/pages"
    headers = {
        "Authorization": f"Bearer {NOTION_TOKEN}",
        "Content-Type": "application/json",
        "Notion-Version": "2022-06-28"
    }
    payload = {
        "parent": {"database_id": DATABASE_ID},
        "properties": {
            "Name": {"title": [{"text": {"content": message_text[:100]}}]},
            "Link": {"url": found_url}
        }
    }
    response = requests.post(notion_url, json=payload, headers=headers)
    if response.status_code == 200:
        print(f"✅ Success! Saved to Notion: {found_url}")
    else:
        print(f"❌ Notion Error: {response.status_code} - {response.text}")

@app.route('/webhook', methods=['GET', 'POST'])
def whatsapp_webhook():
    # --- STEP 1: WEBHOOK VERIFICATION (GET) ---
    # This part fixes the 'couldn't be validated' error
    if request.method == 'GET':
        mode = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        challenge = request.args.get("hub.challenge")
        
        if mode == "subscribe" and token == VERIFY_TOKEN:
            print("Successfully verified with Meta!")
            return challenge, 200  # Returns the challenge as plain text
        return "Verification Failed", 403

    # --- STEP 2: MESSAGE PROCESSING (POST) ---
    if request.method == 'POST':
        data = request.get_json()
        try:
            # Drills down into the WhatsApp JSON structure
            if 'messages' in data['entry'][0]['changes'][0]['value']:
                message_obj = data['entry'][0]['changes'][0]['value']['messages'][0]
                
                if message_obj['type'] == 'text':
                    text_body = message_obj['text']['body']
                    print(f"📩 New Message: {text_body}")

                    # Find links using Regex
                    links = re.findall(r'(https?://[^\s]+)', text_body)
                    
                    if links:
                        for link in links:
                            save_to_notion(text_body, link)
                    else:
                        print("No links found in this message.")

        except Exception as e:
            print(f"Error processing message: {e}")
            
        return jsonify({"status": "success"}), 200

if __name__ == "__main__":
    # Runs on port 5000 (must match your 'ngrok http 5000' command)
    app.run(port=5000, debug=True)