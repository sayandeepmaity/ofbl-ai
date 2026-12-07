#!/usr/bin/env python3
"""
Route Mobile WhatsApp Simulator - Browser-based Test Script
Simulates Route Mobile API locally with a separate HTML file.

Usage:
    1. Set in .env: ROUTE_MOBILE_BASE_URL=http://localhost:9999
    2. Set in .env: WHATSAPP_ENABLE_SENDING_MESSAGES=True
    3. Start Django: python manage.py runserver
    4. Run this script: python api/temp_chat_routemobile_v2.py
    5. Browser opens at http://localhost:9999
"""

import os
import sys
import json
import uuid
import time
import logging
import threading
import webbrowser
from datetime import datetime
from queue import Queue, Empty
from http.server import HTTPServer, BaseHTTPRequestHandler
from logging.handlers import RotatingFileHandler

import requests

# Configure logging
log_formatter = logging.Formatter(
    '%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

logger = logging.getLogger('rm_simulator')
logger.setLevel(logging.DEBUG)

console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(log_formatter)
logger.addHandler(console_handler)

try:
    file_handler = RotatingFileHandler(
        'rm_simulator.log',
        maxBytes=5*1024*1024,
        backupCount=3
    )
    file_handler.setFormatter(log_formatter)
    logger.addHandler(file_handler)
except Exception as e:
    logger.warning(f"Could not create log file handler: {e}")

# Global state
message_queue = Queue()
simulator_state = {
    'phone_number': None,
    'user_name': 'Test User',
    'pending_feedbacks': {}
}

# Load HTML template
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_FILE = os.path.join(SCRIPT_DIR, 'simulator.html')


class RMSimulatorHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        """Suppress default HTTP logging"""
        pass

    def do_GET(self):
        """Handle GET requests"""
        if self.path == '/':
            self._serve_html()
        elif self.path == '/messages':
            self._get_messages()
        else:
            self.send_error(404)

    def do_POST(self):
        """Handle POST requests"""
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)

        if self.path == '/auth/v1/login/':
            self._handle_login(body)
        elif self.path == '/wba/v1/messages':
            self._handle_message(body)
        elif self.path == '/wba/management/v1/typing-indicator':
            self._handle_typing_indicator(body)
        else:
            self.send_error(404)

    def _serve_html(self):
        """Serve the HTML file with phone number placeholder replaced"""
        try:
            with open(HTML_FILE, 'r', encoding='utf-8') as f:
                html = f.read()

            # Replace phone number placeholder
            html = html.replace(
                'const PHONE_NUMBER = "PHONE_PLACEHOLDER";',
                f'const PHONE_NUMBER = "{simulator_state["phone_number"]}";'
            )

            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', len(html.encode()))
            self.end_headers()
            self.wfile.write(html.encode())
        except Exception as e:
            logger.error(f"Error serving HTML: {e}")
            self.send_error(500)

    def _get_messages(self):
        """Return queued messages as JSON"""
        messages = []
        try:
            while True:
                msg = message_queue.get_nowait()
                messages.append(msg)
        except Empty:
            pass

        response = json.dumps(messages)
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(response.encode()))
        self.end_headers()
        self.wfile.write(response.encode())

    def _handle_login(self, body):
        """Handle /auth/v1/login/ requests"""
        try:
            data = json.loads(body)
            logger.debug(f"[IN←DJANGO AUTH] username={data.get('username')}")

            response = json.dumps({"JWTAUTH": "fake-jwt-token-for-testing"})
            self.send_response(201)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', len(response.encode()))
            self.end_headers()
            self.wfile.write(response.encode())
        except Exception as e:
            logger.error(f"Login error: {e}")
            self.send_error(400)

    def _handle_message(self, body):
        """Handle /wba/v1/messages requests"""
        try:
            data = json.loads(body)
            msg_id = str(uuid.uuid4())[:8]

            logger.debug(f"Received message payload keys: {list(data.keys())}")

            # Check for text message
            if 'text' in data:
                text_data = data['text']
                if isinstance(text_data, dict):
                    text_body = text_data.get('body', '')
                else:
                    text_body = str(text_data)

                logger.info(f"[IN←DJANGO TEXT] {text_body[:100]}")
                message_queue.put({
                    'type': 'text',
                    'text': text_body
                })

            # Check for interactive message (feedback buttons)
            elif 'media' in data:
                media = data['media']
                if isinstance(media, dict):
                    media_type = media.get('type', '')
                    if media_type == 'interactive_reply':
                        header_text = media.get('header', {})
                        if isinstance(header_text, dict):
                            header_text = header_text.get('text', 'Feedback')
                        else:
                            header_text = str(header_text) if header_text else 'Feedback'

                        buttons = media.get('button', [])

                        button_list = []
                        for btn in buttons:
                            if isinstance(btn, dict):
                                button_list.append({
                                    'id': btn.get('id', ''),
                                    'title': btn.get('title', '')
                                })

                        logger.info(
                            f"[IN←DJANGO BUTTONS] header={header_text[:50]} "
                            f"buttons={[b['id'] for b in button_list]} msgid={msg_id}"
                        )

                        simulator_state['pending_feedbacks'][msg_id] = {
                            'header': header_text,
                            'buttons': button_list,
                            'timestamp': datetime.now()
                        }

                        message_queue.put({
                            'type': 'interactive',
                            'header': header_text,
                            'buttons': button_list,
                            'msg_id': msg_id
                        })

            # Return msgid response
            response = json.dumps({
                "request_id": msg_id,
                "status": "success"
            })

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', len(response.encode()))
            self.end_headers()
            self.wfile.write(response.encode())

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in message: {e}")
            self.send_error(400)
        except Exception as e:
            logger.error(f"Message handling error: {e}", exc_info=True)
            self.send_error(500)

    def _handle_typing_indicator(self, body):
        """Handle typing indicator (just acknowledge)"""
        try:
            data = json.loads(body)
            msg_id = data.get('to', '')
            logger.debug(f"[IN←DJANGO TYPING] message_id={msg_id[:8] if msg_id else 'none'}")

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"status":"success"}')
        except Exception as e:
            logger.error(f"Typing indicator error: {e}")
            self.send_error(400)


def run_server(port=9999):
    """Run the HTTP simulator server"""
    server = HTTPServer(('localhost', port), RMSimulatorHandler)
    logger.info(f"Simulator server starting on http://localhost:{port}")
    server.serve_forever()


def send_message_to_django(phone_number, text):
    """Send a message to Django webhook"""
    if text.startswith('https://'):
        # Image message
        payload = {
            "messages": [{
                "id": str(uuid.uuid4()),
                "from": phone_number,
                "type": "image",
                "timestamp": str(int(time.time())),
                "image": {
                    "mime_type": "image/jpeg",
                    "sha256": "n5MNF9TiBWlYpZpAvjsce4HMvTEjNybj5xMyLe9AMe0=",
                    "id": str(uuid.uuid4()),
                    "media_url": text
                }
            }],
            "contacts": [{
                "profile": {"name": simulator_state['user_name']},
                "wa_id": phone_number
            }],
            "brand_msisdn": "918895028101",
            "request_id": str(uuid.uuid4())
        }
    else:
        # Text message
        payload = {
            "messages": [{
                "id": str(uuid.uuid4()),
                "from": phone_number,
                "type": "text",
                "timestamp": str(int(time.time())),
                "text": {"body": text}
            }],
            "contacts": [{
                "profile": {"name": simulator_state['user_name']},
                "wa_id": phone_number
            }],
            "brand_msisdn": "918895028101",
            "request_id": str(uuid.uuid4())
        }

    url = "http://localhost:8000/api/route_mobile/whatsapp/webhook/"
    try:
        response = requests.post(url, json=payload, timeout=10)
        text_snippet = text[:50] if len(text) <= 50 else text[:47] + "..."
        logger.info(f"[OUT→DJANGO] phone={phone_number} text=\"{text_snippet}\" status={response.status_code}")
        if response.status_code >= 400:
            logger.debug(f"Django response: {response.text[:200]}")
    except requests.exceptions.RequestException as e:
        logger.error(f"[OUT→DJANGO] Failed to send message: {e}")


def main():
    """Main function"""
    print("\n" + "="*70)
    print("WhatsApp Simulator - Browser-based Test Chat")
    print("="*70)
    print()

    # Get phone number
    default_phone = "918117014347"
    phone_input = input(
        f"Enter phone number with country code (just enter for +{default_phone}): "
    ).strip()

    if not phone_input:
        phone_number = default_phone
        print(f"Using default: +{default_phone}")
    else:
        phone_number = phone_input.replace("+", "").replace(" ", "").replace("-", "")

    simulator_state['phone_number'] = phone_number

    # Start simulator server in background thread
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    time.sleep(0.5)

    # Open browser
    logger.info("Opening browser at http://localhost:9999")
    webbrowser.open("http://localhost:9999")

    print("\n" + "="*70)
    print("✓ Simulator running at http://localhost:9999")
    print("✓ Browser should open automatically")
    print("✓ Django must be running on http://localhost:8000")
    print("="*70)
    print("\nChat instructions:")
    print("  • Type messages below to send to Django")
    print("  • Messages appear in browser within 1 second")
    print("  • Click buttons in browser to send feedback")
    print("  • Use 'https://' prefix to send image URLs")
    print("  • Use 'DEV MULTILINE_INPUT' prefix to split lines with \\n")
    print("  • Press Ctrl+C to quit\n")

    default_message = "Hii"

    # Terminal input loop
    try:
        while True:
            prompt = input(f"Message (blank for '{default_message}'): ").strip()

            if not prompt:
                prompt = default_message
                print(f"Sending: {default_message}")
            else:
                default_message = prompt

            # Handle special prefixes
            if prompt.startswith("DEV MULTILINE_INPUT "):
                lines = prompt[len("DEV MULTILINE_INPUT "):].split('\\n')
                for line in lines:
                    if line.strip():
                        send_message_to_django(phone_number, line)
                        time.sleep(0.3)
            else:
                # Replace literal \n with actual newline
                prompt = prompt.replace('\\n', '\n')
                send_message_to_django(phone_number, prompt)

    except KeyboardInterrupt:
        print("\n\nShutting down...")
        logger.info("Simulator stopped by user")


if __name__ == "__main__":
    main()
