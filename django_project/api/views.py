import logging
import tiktoken

from django_guid import get_guid, set_guid
import os.path
import re
from datetime import datetime, timezone
import threading

import requests
from django.core.files.base import ContentFile

from api.helpers.route_mobile_helper import (
    send_whatsapp_message,
    send_typing_indicator,
    send_feedback_interactive_message,
)
from api.rag_background.s3_manager import generate_public_url
from openpyxl import Workbook
from wordcloud import WordCloud
from nltk.corpus import stopwords
import io
from pymongo import MongoClient

import importlib.resources
import json
import uuid
from functools import wraps

import pika
import redis
from django.conf import settings
from django.contrib.auth import authenticate
from django.db import connection
from django.db.models import Q
from django.http import HttpResponse
from django.utils.translation import activate, override
from django.utils.translation import gettext as _
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from twilio.twiml.messaging_response import MessagingResponse
from qdrant_client.conversions.common_types import QueryResponse
from qdrant_client.models import Filter, FieldCondition, MatchText
import api.helpers.exceptions

import api.utils
from .helpers.embedding_providers import *
from .helpers.exceptions import AppException
from .models import Complaint, RAGInputFile, MediaItem, ComplaintAuditLog, UserFeedback
from .rag_background.qdrant_manager import QdrantService
from .utils import get_language_name_from_code
from django.shortcuts import redirect
import api.helpers.translation
import django_project.utils
from django.utils import timezone
from api.helpers import cache_with_mongo

CHAT_HISTORY_SIZE = 30

# Redis setup
redis_client = redis.from_url(settings.REDIS_APP_URL, decode_responses=True)

mongo_client = MongoClient(settings.MONGO.URI)
mongo_db = mongo_client[settings.MONGO.DB_NAME]
whatsapp_webhook_logs_collection = mongo_db["whatsapp_webhook_logs"]
user_conversations_mongo_collection = mongo_db["user_conversations"]
ULBs = ('Dharmagarh NAC', 'Kesinga NAC', 'Junagarh NAC', 'Bhawanipatna Municipality')

conversational_message_code = "MESSAGE_TYPE_CONVERSATIONAL"
request_feedback_code = "REQUEST_FEEDBACK"


with open(
    os.path.join(
        settings.BASE_DIR,
        "api",
        "resources",
        "llm_prompts",
        "final_user_response_system_prompt.txt",
    ),
    "r",
) as file:
    SYSTEM_PROMPT = file.read()


with open(
    os.path.join(
        settings.BASE_DIR,
        "api",
        "resources",
        "llm_prompts",
        "db_query_generation_prompt.txt",
    ),
    "r",
) as file:
    DB_QUERY_SYSTEM_PROMPT = file.read()

with importlib.resources.open_text("api.resources", "block-gp-village.json") as f:
    block_village_gp_data = json.loads(f.read())

with open(
    os.path.join(settings.BASE_DIR, "api", "resources", "departments_list.txt")
) as file:
    departments_list = file.read().splitlines()


def get_block_gp_village_names(data, block=None, gp=None, village=None):
    """
    Returns enumerated names of children:
    - No args → all blocks
    - block only → all GPs in that block
    - block + gp → all villages in that GP
    - village only → returns the village itself
    """
    result = []

    if not block and not gp and not village:
        # Return all block names
        result = [f"{i + 1}. {b['name']}" for i, b in enumerate(data["blocks"])]

    elif block and not gp:
        # Return all GPs in the block
        for b in data["blocks"]:
            if b["name"] == block:
                result = [f"{i + 1}. {g['name']}" for i, g in enumerate(b["GPs"])]
                break

    elif block and gp:
        # Return all villages in the GP under the block
        for b in data["blocks"]:
            if b["name"] == block:
                for g in b["GPs"]:
                    if g["name"] == gp:
                        result = [
                            f"{i + 1}. {v['name']}" for i, v in enumerate(g["villages"])
                        ]
                        break

    else:
        raise ValueError(
            f"Invalid arguments passed block: {block}, gp: {gp}, village: {village}"
        )

    return result


def get_block_gp_village_name_by_index(data, index, block=None, gp=None, village=None):
    """
    it will return the name corresponding to that index
    for example, if block Dharamgarh is passed
    gp is none, village is none
    index is 2
    then it will return "Badfurla" because that is 2nd GP in Dharamgarh.
    We will use this feature to select names when user chooses a number.
    """

    if not block and not gp and not village:
        # Return block name
        for i, b in enumerate(data["blocks"], start=1):
            if i == index:
                return b["name"]

    elif block and not gp:
        # Return GP in the block
        for b in data["blocks"]:
            if b["name"] == block:
                for i, g in enumerate(b["GPs"], start=1):
                    if i == index:
                        return g["name"]
                break

    elif block and gp:
        # Return village in the GP under the block
        for b in data["blocks"]:
            if b["name"] == block:
                for g in b["GPs"]:
                    if g["name"] == gp:
                        for i, v in enumerate(g["villages"], start=1):
                            if i == index:
                                return v["name"]
                        break
    else:
        raise ValueError(
            f"Invalid arguments passed block: {block}, gp: {gp}, village: {village}, index: {index}"
        )

    # if we are here, it means, an index was provided but matching entry couldn't be selected.
    return None


def chat_error_handler(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        try:
            return view_func(request, *args, **kwargs)
        except AppException as e:
            api.helpers.exceptions.log_exception(e)
            return f"{e.error_code}: {e.message}", False, settings.DEFAULT_LANGUAGE
        except Exception as e:
            logging.exception(e)
            api.helpers.exceptions.log_exception(e)
            return "An internal error occurred", False, settings.DEFAULT_LANGUAGE

    return wrapper


def log_exceptions(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        try:
            return view_func(*args, **kwargs)
        except Exception as e:
            logging.exception(e)
            api.helpers.exceptions.log_exception(e)
            django_project.utils.send_ntfy(
                settings.ALERTS.NTFY_TOPIC_NAME,
                f"{settings.ALERTS.TITLE_PREFIX} | Django Internal Error",
                f"{type(e).__name__}: {str(e)}",
            )
            raise e
    return wrapper


def generate_text(messages, temperature=None):
    kwargs = {
        "model": settings.OPENAI.LLM_MODEL,
        "messages": messages,
    }
    if temperature is not None:
        kwargs["temperature"] = temperature

    try:
        response = openai_client.chat.completions.create(**kwargs)
        logging.info(f"Response from LLM model-dump-json: {response.model_dump_json()}")

        raw_text = response.choices[0].message.content
        logging.info(f"Response from LLM raw_text: {raw_text}")
        return raw_text
    except Exception as e:
        logging.exception(e)
        raise AppException(
            error_code="LLM_PROXY_ERROR",
            http_status=500,
            message="LLM failed to generate text. Could be a rate limit issue."
        )


class RedisKeys:
    USER_CONVERSATION_INFO = "user:{user_id}:conversation:{conversation_id}:info"
    ACTIVE_CONVERSATION_BY_USER = "user:{user_id}:active_conversation"
    MESSAGE_PROCESSING_LOCK_BY_USER = (
        "user:{user_id}:active_conversation:message_processing:lock"
    )
    USER_MESSAGES_HISTORY = "user:{user_id}:messages"
    FEEDBACK_PENDING = "feedback:pending:{feedback_message_id}"


def rule_based_flow_if_needed(
        user_id: str, active_conversation_id: str, user_reply: str
):
    user_conversation_info_redis_key = RedisKeys.USER_CONVERSATION_INFO.format(
        user_id=user_id, conversation_id=active_conversation_id
    )
    user_conversation_info = redis_client.hgetall(user_conversation_info_redis_key)

    def update_user_conversation_info(key, value):
        user_conversation_info[key] = value
        redis_client.hset(user_conversation_info_redis_key, key, value)

    def add_message_to_history(message):
        history = json.loads(
            redis_client.get(RedisKeys.USER_MESSAGES_HISTORY.format(user_id=user_id))
            or "[]"
        )
        history.append(message)
        redis_client.set(
            RedisKeys.USER_MESSAGES_HISTORY.format(user_id=user_id),
            json.dumps(history),
            ex=settings.CHAT.SESSION_TIMEOUT_SECONDS,
        )

    user_reply = user_reply.strip()
    try:
        user_reply = int(user_reply)
    except (
            ValueError
    ):  # could be the first message or user wrote something we can't process here
        pass

    # these need to be if chains not if-else (because of how the flow works)

    if user_reply == 99:
        active_conversation_id = start_new_conversation(user_id)
        user_conversation_info = dict()
        redis_client.delete(user_conversation_info_redis_key)
        user_reply = None  # for further if-conditions

    if user_conversation_info.get("language") is None:
        match user_reply:
            case 1:
                update_user_conversation_info("language", "or")
                activate("or")
                add_message_to_history(
                    {"role": "system", "content": f"User has selected language Odia."}
                )
                user_reply = None  # for further if-conditions
            case 2:
                update_user_conversation_info("language", "en")
                activate("en")
                add_message_to_history(
                    {
                        "role": "system",
                        "content": f"User has selected language English.",
                    }
                )
                user_reply = None  # for further if-conditions
            case _:
                return _(
                    "language_selection",
                )

    if user_conversation_info.get("selected_product") is None:
        match user_reply:
            case 1:
                update_user_conversation_info("selected_product", "grievance")
                user_reply = None  # for further if-conditions
            case 2:
                update_user_conversation_info("selected_product", "rag")
                user_reply = None  # for further if-conditions
                return _("rag_start")
            case _:
                return _("product_selection")

    if user_conversation_info.get("selected_product") == "rag":
        # Automatically defaults to RAG
        return None

    if user_conversation_info.get("block") is None:
        selected_block = get_block_gp_village_name_by_index(
            block_village_gp_data, index=user_reply
        )
        if selected_block is not None:
            update_user_conversation_info("block", selected_block)
            user_reply = None  # for further if-conditions
        else:
            return (
                    _("block_selection_message")
                    + "\n\n"
                    + "\n".join(get_block_gp_village_names(block_village_gp_data))
            )

    if user_conversation_info.get("gram_panchayat") is None:
        selected_gp = get_block_gp_village_name_by_index(
            block_village_gp_data,
            index=user_reply,
            block=user_conversation_info.get("block"),
        )
        if selected_gp is not None:
            update_user_conversation_info("gram_panchayat", selected_gp)
            if user_conversation_info.get("block") in ULBs:
                update_user_conversation_info("village", "Not Applicable")

            user_reply = None  # for further if-conditions
        else:
            return _("gp_selection_message").format(
                block_name=user_conversation_info.get("block"),
                options="\n".join(
                    get_block_gp_village_names(
                        block_village_gp_data, block=user_conversation_info.get("block")
                    )
                ),
            )

    if user_conversation_info.get("village") is None:
        selected_village = get_block_gp_village_name_by_index(
            block_village_gp_data,
            index=user_reply,
            block=user_conversation_info["block"],
            gp=user_conversation_info.get("gram_panchayat"),
        )
        if selected_village is not None:
            update_user_conversation_info("village", selected_village)
            user_reply = None  # for further if-conditions
            add_message_to_history(
                {
                    "role": "system",
                    "content": f"User has selected their locality. "
                               f"Block {user_conversation_info['block']}, "
                               f"Gram panchayat: {user_conversation_info['gram_panchayat']}, "
                               f"Village: {user_conversation_info['village']}",
                }
            )
            return _("write_full_name")
        else:
            return _("village_selection_message").format(
                block_name=user_conversation_info.get("block"),
                gp_name=user_conversation_info.get("gram_panchayat"),
                options="\n".join(
                    get_block_gp_village_names(
                        block_village_gp_data,
                        block=user_conversation_info.get("block"),
                        gp=user_conversation_info.get("gram_panchayat"),
                    )
                ),
            )

    if user_conversation_info.get("full_name") is None:
        if user_reply:
            if str(user_reply).lower() == "no":
                update_user_conversation_info("full_name", "Not provided")
                user_reply = None  # for further if-conditions

            elif api.utils.validate_input_field_using_llm("Full name", user_reply):
                update_user_conversation_info("full_name", user_reply)
                user_reply = None  # for further if-conditions

            else:
                return _("llm_input_validation_error") + "\n\n" + _("write_full_name")
        else:
            return _("write_full_name")

    if user_conversation_info.get("address") is None:
        if user_reply:
            if str(user_reply).lower() == "no":
                update_user_conversation_info("address", "Not provided")
                user_reply = None  # for further if-conditions

            elif api.utils.validate_input_field_using_llm("Address", user_reply):
                update_user_conversation_info("address", user_reply)
                user_reply = None  # for further if-conditions
            else:
                return _("llm_input_validation_error") + "\n\n" + _("write_address")
        else:
            return _("write_address")

    if user_conversation_info.get("complaint") is None:
        if user_reply:
            if len(user_reply) > 500:
                return _("complaint_character_limit_exceeded").format(length=len(user_reply))

            elif api.utils.validate_input_field_using_llm("Complaint", user_reply):
                update_user_conversation_info("complaint", user_reply)
                user_reply = None  # for further if-conditions

            else:
                return _("llm_input_validation_error") + "\n\n" + _("write_complaint")
        else:
            return _("write_complaint")

    if user_conversation_info.get("attachments") is None:
        if user_reply:
            if str(user_reply).lower() == "no":
                update_user_conversation_info("attachments", json.dumps([]))
                redis_client.hdel(
                    user_conversation_info_redis_key, "receive_media"
                )
                user_reply = None  # for further if-conditions
                return save_complaint(user_conversation_info, user_id)

            elif api.utils.get_file_type_from_url(user_reply).lower() in ('jpg', 'jpeg', 'png'):
                update_user_conversation_info("attachments", json.dumps([user_reply]))
                redis_client.hdel(
                    user_conversation_info_redis_key, "receive_media"
                )
                user_reply = None  # for further if-conditions
                return save_complaint(user_conversation_info, user_id)
            else:
                return _("llm_input_validation_error") + "\n\n" + _("attach_image")
        else:
            redis_client.hset(
                user_conversation_info_redis_key, "receive_media", "yes"
            )
            return _("attach_image")

    raise ValueError("This line of code should be unreachable")


def save_complaint(user_conversation_info: dict, user_id: str):
    complaint = Complaint(
        name=user_conversation_info.get("full_name", "not-available"),
        user_phone_number=user_id.replace("whatsapp:", ""),
        user_address=user_conversation_info.get("address", "not-available"),
        user_locality=f"Block: {user_conversation_info.get('block')}, "
                      f"Gram panchayat: {user_conversation_info.get('gram_panchayat')}, "
                      f"Village: {user_conversation_info.get('village')}",
        user_block=user_conversation_info.get('block'),
        user_gp=user_conversation_info.get('gram_panchayat'),
        user_village=user_conversation_info.get('village'),
        department=api.utils.get_department_by_complaint_text(
            user_conversation_info.get("complaint"),
            user_conversation_info.get('block')
        ),
        complaint_message=user_conversation_info.get("complaint"),
        raw_conversation=json.dumps([], indent=4),
        raw_complaint_json=json.dumps({}, indent=4),
    )
    complaint.save()
    media_items = list()
    for url in json.loads(user_conversation_info.get('attachments')):
        file_name = api.utils.get_filename(url)
        media = MediaItem(
            name=file_name,
            file_type=api.utils.get_file_type_from_url(url).lower(),
            complaint=complaint,
        )
        media.file.save(file_name, ContentFile(requests.get(url).content), save=True)
        media_items.append(media)

    start_new_conversation(user_id)
    return _("complaint_saved").format(
        complaint_number=complaint.complaint_number,
        department=complaint.department
    )


def start_new_conversation(user_id: str) -> str:
    redis_client.delete(RedisKeys.USER_MESSAGES_HISTORY.format(user_id=user_id))

    # if any active conversation is going on, clear it
    active_conversation = redis_client.get(
        RedisKeys.ACTIVE_CONVERSATION_BY_USER.format(user_id=user_id)
    )
    if active_conversation:
        redis_client.delete(
            RedisKeys.USER_CONVERSATION_INFO.format(
                user_id=user_id, conversation_id=active_conversation
            )
        )
        redis_client.delete(
            RedisKeys.ACTIVE_CONVERSATION_BY_USER.format(user_id=user_id)
        )
        del active_conversation

    new_conversation_id = str(uuid.uuid4())
    user_conversation_info_redis_key = RedisKeys.USER_CONVERSATION_INFO.format(
        user_id=user_id, conversation_id=new_conversation_id
    )

    redis_client.hset(
        user_conversation_info_redis_key, "conversation_id", new_conversation_id
    )
    redis_client.expire(
        user_conversation_info_redis_key, settings.CHAT.SESSION_TIMEOUT_SECONDS
    )

    redis_client.set(
        RedisKeys.ACTIVE_CONVERSATION_BY_USER.format(user_id=user_id),
        new_conversation_id,
        ex=settings.CHAT.SESSION_TIMEOUT_SECONDS,
    )
    return new_conversation_id


def log_request_to_mongo(request):
    try:
        body = json.loads(request.body.decode("utf-8"))
    except json.JSONDecoder:
        body = request.body.decode("utf-8", errors="ignore")

    data = {
        "created_at": timezone.now(),
        "method": request.method,
        "path": request.path,
        "GET": dict(request.GET),
        "POST": dict(request.POST),
        "headers": {k: v for k, v in request.headers.items()},
        "body": body,
        "META": {
            "REMOTE_ADDR": request.META.get("REMOTE_ADDR"),
            "HTTP_USER_AGENT": request.META.get("HTTP_USER_AGENT"),
        },
    }
    logging.info(f"Incoming request: {data}")
    whatsapp_webhook_logs_collection.insert_one(data)


def log_conversation_message(phone_number, display_name, conversation_id, message):
    now = timezone.now()

    message['created_at'] = now
    message['guid'] = get_guid()
    # Try to find the document for this phone number
    doc = user_conversations_mongo_collection.find_one({"_id": phone_number})

    if not doc:
        # Create new document for phone number
        doc = {
            "_id": phone_number,
            "display_name": display_name,
            conversation_id: {"started_at": now, "messages": [message]},
        }
        user_conversations_mongo_collection.insert_one(doc)
    else:
        # If conversation_id does not exist, create it
        if conversation_id not in doc:
            user_conversations_mongo_collection.update_one(
                {"_id": phone_number},
                {"$set": {conversation_id: {"started_at": now, "messages": [message]}}},
            )
        else:
            # Append message to existing conversation
            user_conversations_mongo_collection.update_one(
                {"_id": phone_number},
                {"$push": {f"{conversation_id}.messages": message}},
            )


def save_conversation_debug_message(phone_number, display_name, conversation_id, message: dict):
    assert isinstance(message, dict)
    now = timezone.now()

    message['created_at'] = now
    message['guid'] = get_guid()
    # Try to find the document for this phone number
    doc = user_conversations_mongo_collection.find_one({"_id": phone_number})

    if not doc:
        # Create new document for phone number
        doc = {
            "_id": phone_number,
            "display_name": display_name,
            conversation_id: {"started_at": now, "data": [message]},
        }
        user_conversations_mongo_collection.insert_one(doc)
    else:
        # If conversation_id does not exist, create it
        if conversation_id not in doc:
            user_conversations_mongo_collection.update_one(
                {"_id": phone_number},
                {"$set": {conversation_id: {"started_at": now, "data": [message]}}},
            )
        else:
            # Append message to existing conversation
            user_conversations_mongo_collection.update_one(
                {"_id": phone_number},
                {"$push": {f"{conversation_id}.data": message}},
            )


def prepare_and_send_message(user_phone_number, display_name, user_message, reply_to):
    reply, ask_feedback, active_language_code = chat(
        user_phone_number, display_name, user_message
    )
    if reply:
        send_whatsapp_message(
            to_number=user_phone_number, text=reply, reply_to=reply_to
        )
    if ask_feedback:
        feedback_msg_id = send_feedback_interactive_message(
            to_number=user_phone_number,
            language_code=active_language_code,
        )
        if feedback_msg_id:
            active_conversation_id = redis_client.get(
                RedisKeys.ACTIVE_CONVERSATION_BY_USER.format(user_id=user_phone_number)
            ) or ""
            redis_client.set(
                RedisKeys.FEEDBACK_PENDING.format(feedback_message_id=feedback_msg_id),
                json.dumps({"phone": user_phone_number, "lang": active_language_code, "conversation_id": active_conversation_id}),
                ex=86400,
            )
            logging.info(f"Feedback requested. msg_id={feedback_msg_id}, user={user_phone_number}")
    if not reply and not ask_feedback:
        logging.info(f"No reply received from the system")
    return reply


def _handle_feedback_interactive_response(data: dict):
    """Stores user feedback when they tap a button on the interactive feedback message."""
    try:
        message = data["messages"][0]
        interactive = message.get("interactive", {})
        if interactive.get("type") != "button_reply":
            return

        user_phone_number = message["from"]
        button_id = interactive["button_reply"]["id"]      # "yes" / "no" / "somewhat"
        button_title = interactive["button_reply"]["title"]
        replied_to_id = message.get("context", {}).get("id", "")

        if not replied_to_id:
            logging.warning("Received button_reply with no context.id. Ignoring.")
            return

        redis_key = RedisKeys.FEEDBACK_PENDING.format(feedback_message_id=replied_to_id)
        stored_raw = redis_client.get(redis_key)
        if not stored_raw:
            logging.info(f"No pending feedback for message_id={replied_to_id}. Ignoring.")
            return

        stored = json.loads(stored_raw)
        if stored.get("phone") != user_phone_number:
            logging.warning(f"Phone mismatch: stored={stored.get('phone')}, got={user_phone_number}")
            return

        if button_id not in {"yes", "no", "somewhat"}:
            logging.warning(f"Unexpected button_id={button_id}. Ignoring.")
            return

        UserFeedback.objects.create(
            user_phone_number=user_phone_number,
            feedback_message_id=replied_to_id,
            helpfulness=button_id,
            response_raw=button_title,
            language_code=stored.get("lang", ""),
            conversation_id=stored.get("conversation_id", ""),
        )
        redis_client.delete(redis_key)

        # Send thank-you message in user's language
        user_language = stored.get("lang", "en")
        with override(user_language):
            thank_you_msg = _("feedback_thanks")
        send_whatsapp_message(to_number=user_phone_number, text=thank_you_msg)

        # Save feedback exchange into conversation history so LLM has full context
        active_conversation_id = redis_client.get(
            RedisKeys.ACTIVE_CONVERSATION_BY_USER.format(user_id=user_phone_number)
        )
        if active_conversation_id:
            history = json.loads(
                redis_client.get(RedisKeys.USER_MESSAGES_HISTORY.format(user_id=user_phone_number)) or "[]"
            )
            history.append({"role": "user", "content": f"[Feedback] {button_title}"})
            history.append({"role": "assistant", "content": thank_you_msg})
            redis_client.set(
                RedisKeys.USER_MESSAGES_HISTORY.format(user_id=user_phone_number),
                json.dumps(history[-CHAT_HISTORY_SIZE:]),
                ex=3600,
            )
            log_conversation_message(
                user_phone_number, None, active_conversation_id,
                {"role": "user", "content": f"[Feedback] {button_title}"},
            )
            log_conversation_message(
                user_phone_number, None, active_conversation_id,
                {"role": "assistant", "content": thank_you_msg},
            )

        logging.info(f"Feedback saved. user={user_phone_number}, helpfulness={button_id}")

    except Exception as e:
        logging.exception(f"Error handling feedback interactive: {e}")
        api.helpers.exceptions.log_exception(e)


@csrf_exempt
def route_mobile_whatsapp_webhook(request):
    log_request_to_mongo(request)
    data = json.loads(request.body)
    message_type = "messages" in data and data["messages"][0].get("type")
    if message_type in ("text", "image"):
        user_phone_number = data["messages"][0]["from"]
        display_name = data.get("contacts", [{}])[0].get("profile", {}).get("name")

        if message_type == "text":
            user_message = data["messages"][0]["text"]["body"]
        elif message_type == "image":
            user_message = data["messages"][0]["image"]["media_url"]

        incoming_message_id = data["messages"][0]["id"]

        @log_exceptions
        def process_message(guid):
            set_guid(guid)
            lock = redis_client.lock(
                RedisKeys.MESSAGE_PROCESSING_LOCK_BY_USER.format(user_id=user_phone_number),
                timeout=30
            )
            if lock.acquire(blocking=False):
                try:
                    send_typing_indicator(incoming_message_id)
                    final_reply = []
                    user_messages_list = []

                    if user_message.startswith('DEV MULTILINE_INPUT'):
                        # split and remove the first line
                        user_messages_list = user_message.split('\n')[1:]

                        # they didn't write the actual messages
                        if not user_messages_list:
                            logging.warning(f"Actual messages missing in dev multiline: '{user_message}'")
                            return "Please write the actual message"
                    else:
                        user_messages_list.append(user_message)

                    for line in user_messages_list:
                        final_reply.append(
                            prepare_and_send_message(
                                user_phone_number, display_name, line, incoming_message_id
                            )
                        )

                    return "\n\n----\n\n".join(final_reply)
                finally:
                    lock.release()
            else:
                logging.info(
                    f"Already processing a message from the same user. Ignoring this message."
                )
                return HttpResponse("")

        if settings.DEBUG:
            # In debug, run directly and return the result
            reply = process_message(get_guid())
            return HttpResponse(reply)
        else:
            # In production, run in a background thread
            threading.Thread(target=process_message, args=(get_guid(), ), daemon=False).start()
    elif message_type == "interactive":
        _handle_feedback_interactive_response(data)
    else:
        logging.info(f"Ignoring non text webhook call")

    return HttpResponse("ok")


@csrf_exempt
def twilio_whatsapp_webhook(request):
    log_request_to_mongo(request)
    user_id = request.POST.get("From")
    message = request.POST.get("Body", "").strip()

    reply, _, _ = chat(user_id, None, message)
    logging.info(f"Sending user reply: {reply}")
    twilio_resp = MessagingResponse()
    twilio_resp.message(reply)
    return HttpResponse(str(twilio_resp), content_type="application/xml")


@csrf_exempt
@chat_error_handler
def chat(user_phone_number, display_name, message):
    active_conversation_id = redis_client.get(
        RedisKeys.ACTIVE_CONVERSATION_BY_USER.format(user_id=user_phone_number)
    ) or start_new_conversation(user_phone_number)

    log_conversation_message(
        user_phone_number,
        display_name,
        active_conversation_id,
        {"role": "user", "content": message},
    )

    if message.strip().lower() == "restart":
        start_new_conversation(user_phone_number)
        reply = _("conversation_restarted") + "\n\n" + _("language_selection")
        log_conversation_message(
            user_phone_number,
            display_name,
            active_conversation_id,
            {"role": "rule_based_chat_system", "content": reply},
        )
        return reply, False, settings.DEFAULT_LANGUAGE

    active_language_code = (
            redis_client.hget(
                RedisKeys.USER_CONVERSATION_INFO.format(
                    user_id=user_phone_number, conversation_id=active_conversation_id
                ),
                "language",
            )
            or settings.DEFAULT_LANGUAGE
    )
    activate(active_language_code)

    if message.strip().lower().startswith("https://"):
        if not redis_client.hget(
                RedisKeys.USER_CONVERSATION_INFO.format(
                    user_id=user_phone_number, conversation_id=active_conversation_id
                ),
                "receive_media"
        ):
            return _("write_text"), False, active_language_code

    rule_based_message = rule_based_flow_if_needed(
        user_phone_number, active_conversation_id, message
    )
    if rule_based_message:
        log_conversation_message(
            user_phone_number,
            display_name,
            active_conversation_id,
            {"role": "rule_based_chat_system", "content": rule_based_message},
        )
        return rule_based_message, False, active_language_code

    # Load history or start new
    history = json.loads(
        redis_client.get(
            RedisKeys.USER_MESSAGES_HISTORY.format(user_id=user_phone_number)
        )
        or "[]"
    )

    llm_messages = list()

    # insert system messages
    llm_messages.extend(
        [
            {
                "role": "system",
                "content": SYSTEM_PROMPT.format(
                    user_language=get_language_name_from_code(active_language_code),
                    conversational_message_code=conversational_message_code,
                    request_feedback_code=request_feedback_code,
                ),
            }
        ]
    )
    llm_messages.extend(history)

    citations = []
    db_query_llm_prompt = list()
    db_query_llm_prompt.append({"role": "system", "content": DB_QUERY_SYSTEM_PROMPT})
    db_query_llm_prompt.extend(history)
    db_query_llm_prompt.append({"role": "user", "content": message})
    db_query = generate_text(db_query_llm_prompt, temperature=0.1)

    if not api.utils.is_mostly_english(db_query):
        logging.warning(f"DB Query not generated in english. Retrying. Received {db_query}")
        db_query_llm_prompt.append({"role": "assistant", "content": f"{db_query}"})
        db_query_llm_prompt.append({"role": "user", "content": "Please respond in english only"})
        db_query = generate_text(db_query_llm_prompt, temperature=0.1)

    if not len(db_query.split('\n')) == 2:
        logging.warning(f"DB Query not generated in required format. Retrying. Received {db_query}")
        db_query_llm_prompt.append({"role": "assistant", "content": f"{db_query}"})
        db_query_llm_prompt.append({"role": "user", "content": "Please generate your response in the mentioned foramt only."})
        db_query = generate_text(db_query_llm_prompt, temperature=0.1)

    logging.info(f"db_query: {db_query}")
    if "CODE_NO_DB_QUERY" in db_query:
        db_query = None
        directories = ''
        logging.info("Skipping db query")

    elif len(db_query.split('\n')) != 2:
        logging.error(f"DB Query {db_query} is still not in the required format. Will use the whole string as query.")
        directories = ""

    else:
        db_query, directories = db_query.split('\n')
        db_query = db_query.strip()
        if directories.lower() == 'None':
            directories = ''

    directories = [item.replace('"', '').replace("'", '').strip() for item in directories.split(',')]

    if db_query:
        # Step 1: Main semantic query
        all_response_points = list()

        # find using full text search
        response = QdrantService.get_client().query_points(
            collection_name=settings.QDRANT.COLLECTION_NAME,
            query_filter=Filter(
                should=[
                    FieldCondition(key="text", match=MatchText(text=token))
                    for token in api.utils.get_keywords_for_full_text_search(db_query)
                ]
            ),
            with_payload=True,
            with_vectors=False,
            limit=3,
        )
        all_response_points.extend(response.points)

        # find using vectors
        query_vector = globals()[settings.EMBEDDINGS.CLASS]().embed_query(
            db_query, cache_meta_data={'type': 'user_query'}
        )

        kwargs = dict()

        if directories:
            kwargs['query_filter'] = Filter(
                should=[
                    FieldCondition(key="source_file_path", match=MatchText(text=directory))
                    for directory in directories
                ]
            )

        response: QueryResponse = QdrantService.get_client().query_points(
            collection_name=settings.QDRANT.COLLECTION_NAME,
            query=query_vector,
            limit=3,
            score_threshold=settings.RAG.CITATION_SCORE_THRESHOLD,
            with_payload=True,
            **kwargs
        )
        all_response_points.extend(response.points)
        logging.info(f"DB Query results all_response_points: {all_response_points}")

        # Step 2: Expand each hit with its neighbors (same source, same source_type, adjacent chunks)
        citations = []

        for point in all_response_points:
            payload = point.payload
            source = payload.get("source")
            source_type = payload.get("source_type")
            chunk_index = payload.get("chunk_index")

            # Include current chunk
            citations.append(payload)

            if source is not None and source_type is not None and chunk_index is not None:
                # Fetch previous and next chunks
                neighbor_filter = {
                    "must": [
                        {"key": "source", "match": {"value": source}},
                        {"key": "source_type", "match": {"value": source_type}},
                        {"key": "chunk_index", "range": {"gte": chunk_index - 1, "lte": chunk_index + 1}},
                    ]
                }

                scroll_res, ignore = QdrantService.get_client().scroll(
                    collection_name=settings.QDRANT.COLLECTION_NAME,
                    scroll_filter=neighbor_filter,
                    limit=3,
                    with_payload=True,
                )

                for neighbor in scroll_res:
                    if neighbor.payload not in citations:
                        citations.append(neighbor.payload)

        logging.info(f"DB Query results citations: {citations}")
        facts = "\n\n".join(f'Source file: {item["source_file_path"]}\nText: {item["text"]}' for item in citations)
    else:
        logging.info(f"Empty db query. Not fetching citations.")
        facts = ""

    llm_message_with_facts = {
        "role": "user",
        "content": f"User Query:\n'{message}'\n\nFacts:\n{facts}",
    }
    llm_messages.append(llm_message_with_facts)

    logging.info(f"llm_messages non ascii: {json.dumps(llm_messages, ensure_ascii=False)}")
    logging.info(f"llm_messages ascii: {json.dumps(llm_messages)}")
    reply_from_llm = reply_to_user = generate_text(llm_messages)
    original_reply_from_llm = reply_from_llm
    logging.info(f"reply_from_llm: {reply_from_llm}")

    ask_feedback = request_feedback_code in reply_from_llm
    if ask_feedback:
        reply_from_llm = reply_from_llm.replace(request_feedback_code, "").strip()
        reply_to_user = reply_from_llm

    if conversational_message_code in reply_from_llm:
        reply_to_user = reply_from_llm.replace(conversational_message_code, "")
        if active_language_code == "or":
            translated_reply = api.helpers.translation.translate_using_google(
                reply_to_user, source_language="en", target_language=active_language_code
            )
            logging.info(f"Translated reply: {translated_reply}")
            reply_to_user = translated_reply

    elif reply_from_llm:
        citation_urls = list()
        for item in citations:
            try:
                if item.get("source_type") == "db_file_id":
                    rag_input_file = RAGInputFile.objects.get(id=item.get("source"))
                    citation_urls.append(
                        f"{os.path.basename(rag_input_file.file.name)} - {rag_input_file.file.url}"
                    )
                else:
                    raise ValueError(f"Unknown citation source found: {item}")
            except RAGInputFile.DoesNotExist:
                logging.error(
                    f"Tried reading {item.get('source')} but entry does not exist."
                )

        citation_urls = set(citation_urls)  # make  unique

        if active_language_code == "or":
            translated_reply = api.helpers.translation.translate_using_google(
                reply_from_llm, source_language="en", target_language=active_language_code
            )
            logging.info(f"Translated reply: {translated_reply}")
        else:
            translated_reply = reply_from_llm

        if user_phone_number in ("919861928587", "917008440913", "918328840124", "918117014347"):
            reply_to_user = (
                    translated_reply
                    + "\n\nCitations *only for you*: \n\n"
                    + "\n\n".join(f"{i + 1}. {item}" for i, item in enumerate(citation_urls))
            )
        else:
            reply_to_user = translated_reply

    # Update history
    history.append({"role": "user", "content": message})
    if original_reply_from_llm:
        history.append({"role": "assistant", "content": original_reply_from_llm})
    redis_client.set(
        RedisKeys.USER_MESSAGES_HISTORY.format(user_id=user_phone_number),
        json.dumps(history[-CHAT_HISTORY_SIZE:]),
        ex=3600,
    )  # expire in 1 hour

    log_conversation_message(
        user_phone_number,
        display_name,
        active_conversation_id,
        {"role": "assistant", "content": reply_to_user},
    )
    return reply_to_user, ask_feedback, active_language_code


class PingView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"message": "pong"})


class LoginView(APIView):
    permission_classes = []  # allow anyone to access

    def post(self, request):
        username = request.data.get("username")
        password = request.data.get("password")

        user = authenticate(username=username, password=password)
        if user is not None:
            refresh = RefreshToken.for_user(user)
            return Response(
                {
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                    "user": {
                        "id": user.id,
                        "username": user.username,
                        "email": user.email,
                        "first_name": user.first_name,
                        "last_name": user.last_name,
                        "name": user.get_full_name() or user.username,
                        "roles": user.get_roles_with_localities(),
                    }
                }
            )
        return Response(
            {"detail": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED
        )


class SystemHealthView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not redis_client.lock("system-health-api-lock", timeout=10).acquire(
                blocking=False
        ):
            return Response({"message": "Rate limit applied. Please wait."})

        result = {}

        # Database health
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            result["database"] = {"online": True, "error": None}
        except Exception as e:
            result["database"] = {"online": False, "error": str(e)}

        # Redis health
        try:
            redis_client.ping()
            result["redis"] = {"online": True, "error": None}
        except Exception as e:
            result["redis"] = {"online": False, "error": str(e)}

        # RabbitMQ health
        try:
            params = pika.ConnectionParameters(
                host=settings.RABBITMQ.HOST,
                port=settings.RABBITMQ.PORT,
                credentials=pika.PlainCredentials(
                    settings.RABBITMQ.USER, settings.RABBITMQ.PASSWORD
                ),
            )
            conn = pika.BlockingConnection(params)
            conn.close()
            result["rabbitmq"] = {"online": True, "error": None}
        except Exception as e:
            result["rabbitmq"] = {"online": False, "error": str(e)}

        # LLM health (OpenAI)
        try:
            openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "system", "content": "ping"}],
                max_tokens=1,
            )
            result["llm"] = {"online": True, "error": None}
        except Exception as e:
            result["llm"] = {"online": False, "error": str(e)}

        return Response(result)


SEVEN_DAYS_IN_SECONDS = 604800


class ExportComplaintsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        complaints = Complaint.objects.all().prefetch_related("media_items")

        wb = Workbook()
        ws = wb.active
        ws.title = "Complaints"

        headers = [
            "Complaint Number",
            "Name",
            "Phone Number",
            "Address",
            "Block",
            "Gram Panchayat",
            "Village",
            "Locality",
            "Complaint Message",
            "Department",
            "Created At",
            "Attachments",
        ]
        ws.append(headers)

        for c in complaints:
            media_urls = []
            for media in c.media_items.all():
                url = generate_public_url(media.file.name, SEVEN_DAYS_IN_SECONDS)
                media_urls.append(url)

            ws.append(
                [
                    c.complaint_number,
                    c.name,
                    c.user_phone_number,
                    c.user_address,
                    c.user_block,
                    c.user_gp,
                    c.user_village,
                    c.user_locality,
                    c.complaint_message,
                    c.department,
                    c.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "\n".join(media_urls),
                ]
            )

        response = HttpResponse(
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        filename = f"complaints_export_{datetime.now().strftime('%Y-%m-%d')}.xlsx"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        wb.save(response)
        return response


ODIA_STOPWORDS = {
    "ଏହି", "ଏକ", "ଏବଂ", "ଏହା", "କି", "ଯେ", "ହେଉଛି", "ହୋଇଛି",
    "ଅଛି", "ନାହିଁ", "ପାଇଁ", "ସହିତ", "ଉପରେ", "ମଧ୍ୟ", "ଆଉ",
    "ତାହା", "ସେ", "କରି", "ହେବ", "କରିବା", "ଥିଲା", "ଯାହା",
    "ମୋ", "ମୋର", "ଆମର", "ତୁମର", "ତାଙ୍କ", "ଏଠାରେ", "ସେଠାରେ",
    "କେବେ", "କେଉଁ", "କିପରି", "ଯେତେବେଳେ", "ଯଦି", "ତେବେ",
    "ହଁ", "ନା", "ଠିକ୍", "ଭଲ", "ଖରାପ", "ବହୁତ", "ଅଳ୍ପ",
    "ସବୁ", "କିଛି", "ଅନ୍ୟ", "ପ୍ରତି", "ଦ୍ୱାରା", "ବିନା", "ପରେ", "ଆଗରୁ",
}

WORDCLOUD_FONT_PATH = "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"


class WordCloudView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Check if user can view wordcloud
        if not request.user.can_view_wordcloud():
            return Response(
                {"detail": "You don't have permission to view the word cloud."},
                status=status.HTTP_403_FORBIDDEN
            )
        all_text = []
        testers = set(settings.TESTERS.PHONE_NUMBERS)

        for doc in user_conversations_mongo_collection.find():
            phone_number = doc["_id"]
            if phone_number in testers:
                continue

            for key, value in doc.items():
                if key in ("_id", "display_name"):
                    continue
                if isinstance(value, dict) and "messages" in value:
                    for msg in value["messages"]:
                        if msg.get("role") == "user":
                            all_text.append(msg.get("content", ""))

        combined_text = " ".join(all_text)

        if not combined_text.strip():
            return HttpResponse("No user messages found", status=404)

        all_stopwords = set(stopwords.words("english")) | ODIA_STOPWORDS | {"restart", "Hii", "south", "amazonaws", "s3", "com", "hello", "ok", "hi", "https"}

        wc = WordCloud(
            width=1200,
            height=800,
            background_color="white",
            max_words=200,
            font_path=WORDCLOUD_FONT_PATH,
            stopwords=all_stopwords,
            min_word_length=2,
        ).generate(combined_text)

        buffer = io.BytesIO()
        wc.to_image().save(buffer, format="PNG")
        buffer.seek(0)

        response = HttpResponse(buffer.getvalue(), content_type="image/png")
        response["Content-Disposition"] = 'attachment; filename="wordcloud.png"'
        return response


class StatisticsView(APIView):
    """API endpoint for statistics data (unique users and conversations over time)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            # Import CanViewStatistics permission
            from .permissions import CanViewStatistics
            permission = CanViewStatistics()
            if not permission.has_permission(request, self):
                return Response(
                    {'detail': "You don't have permission to view statistics."},
                    status=status.HTTP_403_FORBIDDEN
                )

            # Parse query parameters
            start_date = request.GET.get('start_date')
            end_date = request.GET.get('end_date')
            duration = request.GET.get('duration', 'weekly')

            if not start_date or not end_date:
                return Response(
                    {'error': 'start_date and end_date are required'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            start_dt = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            end_dt = datetime.fromisoformat(end_date.replace('Z', '+00:00'))

            unique_users_data = self._aggregate_unique_users(start_dt, end_dt, duration)
            conversations_data = self._aggregate_conversations(start_dt, end_dt, duration)

            return Response({
                'unique_users': unique_users_data,
                'conversations': conversations_data,
                'start_date': start_date,
                'end_date': end_date,
                'duration': duration,
            })
        except Exception as e:
            logging.exception("Error generating statistics")
            return Response(
                {'error': 'Failed to generate statistics'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _aggregate_unique_users(self, start_dt, end_dt, duration):
        """Count unique users with activity in each time bucket."""
        date_format = self._get_date_format(duration)

        pipeline = [
            {"$project": {
                "_id": 1,
                "conversations": {"$objectToArray": "$$ROOT"}
            }},
            {"$unwind": "$conversations"},
            {"$match": {
                "conversations.k": {"$nin": ["_id", "display_name"]},
                "conversations.v.started_at": {"$exists": True}
            }},
            {"$unwind": {
                "path": "$conversations.v.messages",
                "preserveNullAndEmptyArrays": True
            }},
            {"$addFields": {
                "activity_date": {
                    "$cond": [
                        {"$and": [
                            {"$ifNull": ["$conversations.v.messages.created_at", False]},
                            {"$gte": ["$conversations.v.messages.created_at", start_dt]},
                            {"$lte": ["$conversations.v.messages.created_at", end_dt]}
                        ]},
                        "$conversations.v.messages.created_at",
                        {"$cond": [
                            {"$and": [
                                {"$gte": ["$conversations.v.started_at", start_dt]},
                                {"$lte": ["$conversations.v.started_at", end_dt]}
                            ]},
                            "$conversations.v.started_at",
                            None
                        ]}
                    ]
                }
            }},
            {"$match": {"activity_date": {"$ne": None}}},
            {"$addFields": {
                "period": {"$dateToString": {"format": date_format, "date": "$activity_date"}}
            }},
            {"$group": {
                "_id": "$period",
                "unique_users": {"$addToSet": "$_id"}
            }},
            {"$project": {
                "_id": 0,
                "period": "$_id",
                "count": {"$size": "$unique_users"}
            }},
            {"$sort": {"period": 1}}
        ]

        return list(user_conversations_mongo_collection.aggregate(pipeline))

    def _aggregate_conversations(self, start_dt, end_dt, duration):
        """Count conversations started in each time bucket."""
        date_format = self._get_date_format(duration)

        pipeline = [
            {"$project": {
                "conversations": {"$objectToArray": "$$ROOT"}
            }},
            {"$unwind": "$conversations"},
            {"$match": {
                "conversations.k": {"$nin": ["_id", "display_name"]},
                "conversations.v.started_at": {
                    "$gte": start_dt,
                    "$lte": end_dt
                }
            }},
            {"$addFields": {
                "period": {
                    "$dateToString": {
                        "format": date_format,
                        "date": "$conversations.v.started_at"
                    }
                }
            }},
            {"$group": {
                "_id": "$period",
                "count": {"$sum": 1}
            }},
            {"$project": {
                "_id": 0,
                "period": "$_id",
                "count": "$count"
            }},
            {"$sort": {"period": 1}}
        ]

        return list(user_conversations_mongo_collection.aggregate(pipeline))

    def _get_date_format(self, duration):
        """Return MongoDB date format string."""
        formats = {
            'daily': '%Y-%m-%d',
            'weekly': '%Y-W%V',
            'monthly': '%Y-%m',
            'yearly': '%Y'
        }
        return formats.get(duration, '%Y-W%V')


class UserMessageSummaryView(APIView):
    """API endpoint for LLM-generated summaries of user message topics by time period."""
    permission_classes = [IsAuthenticated]

    MAX_RECORDS = 10

    def get(self, request):
        from .permissions import CanViewStatistics
        from api.rag_background.openai_manager import openai_client

        permission = CanViewStatistics()
        if not permission.has_permission(request, self):
            return Response(
                {'detail': "You don't have permission to view statistics."},
                status=status.HTTP_403_FORBIDDEN
            )

        start_date = request.GET.get('start_date')
        end_date = request.GET.get('end_date')
        duration = request.GET.get('duration', 'weekly')

        if not start_date or not end_date:
            return Response(
                {'error': 'start_date and end_date are required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            start_dt = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            end_dt = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        except ValueError:
            return Response(
                {'error': 'Invalid date format'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate date range (max 10 records)
        is_valid, error_msg = self._validate_date_range(start_dt, end_dt, duration)
        if not is_valid:
            return Response({'error': error_msg}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        today = now.date()

        try:
            grouped_data = self._aggregate_messages_by_period(start_dt, end_dt, duration)

            result = []
            cache_hits = 0
            cache_misses = 0
            for group in grouped_data:
                period = group["_id"]
                conversations = group.get("conversations", [])

                total_messages = sum(
                    len(conv.get("messages", []))
                    for conv in conversations
                )

                period_cache_key = cache_with_mongo.deterministic_hash(f"v2_{period}_{duration}")
                period_is_complete = self._is_period_complete(period, duration, today)

                if period_is_complete:
                    cached = cache_with_mongo.cache_get("user_message_summary", period_cache_key)
                    if cached:
                        cache_hits += 1
                        result.append(cached['value'])
                        continue
                    else:
                        cache_misses += 1

                summary = self._generate_summary(conversations, period, openai_client)

                item = {
                    "period": period,
                    "display_period": self._format_period_for_display(period, duration),
                    "summary": summary,
                    "total_messages": total_messages,
                }

                if period_is_complete:
                    cache_with_mongo.cache_set(
                        cache_type="user_message_summary",
                        key=period_cache_key,
                        value=item,
                        expiry_seconds=None,
                        meta_data={"cached_at": now.isoformat(), "version": "v2"}
                    )

                result.append(item)

            logging.info(f"UserMessageSummaryView cache stats: {cache_hits} hits, {cache_misses} misses, {len(grouped_data) - cache_hits - cache_misses} skipped (incomplete periods)")

            # Fill in all periods in the date range so the table matches the graph
            all_periods = self._generate_all_period_labels(start_dt, end_dt, duration)
            result_by_period = {r['period']: r for r in result}
            result = [
                result_by_period.get(period, {
                    "period": period,
                    "display_period": self._format_period_for_display(period, duration),
                    "summary": "No user messages found for this period.",
                    "total_messages": 0,
                })
                for period in all_periods
            ]
            result.reverse()

            return Response({
                "user_message_summary": result,
                "start_date": start_date,
                "end_date": end_date,
                "duration": duration,
                "warning": None,
            })
        except Exception:
            logging.exception("Error generating user message summary")
            return Response(
                {'error': 'Failed to generate summary. Please try again.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _generate_all_period_labels(self, start_dt, end_dt, duration):
        """Generate all period label strings in the date range (matching MongoDB $dateToString format)."""
        from datetime import timedelta
        periods = []
        if duration == 'daily':
            current = start_dt.date()
            end = end_dt.date()
            while current <= end:
                periods.append(current.strftime('%Y-%m-%d'))
                current += timedelta(days=1)
        elif duration == 'weekly':
            current = start_dt.date()
            current -= timedelta(days=current.weekday())  # Monday of start week
            end = end_dt.date()
            seen = set()
            while current <= end:
                label = current.strftime('%Y-W%V')
                if label not in seen:
                    seen.add(label)
                    periods.append(label)
                current += timedelta(days=7)
        elif duration == 'monthly':
            year, month = start_dt.year, start_dt.month
            while (year, month) <= (end_dt.year, end_dt.month):
                periods.append(f'{year:04d}-{month:02d}')
                month += 1
                if month > 12:
                    month = 1
                    year += 1
        elif duration == 'yearly':
            for year in range(start_dt.year, end_dt.year + 1):
                periods.append(str(year))
        return periods

    def _calculate_expected_periods(self, start_dt, end_dt, duration):
        delta = end_dt - start_dt
        if duration == 'daily':
            return delta.days + 1
        elif duration == 'weekly':
            return (delta.days // 7) + 1
        elif duration == 'monthly':
            months = (end_dt.year - start_dt.year) * 12 + (end_dt.month - start_dt.month)
            return months + 1
        elif duration == 'yearly':
            return (end_dt.year - start_dt.year) + 1
        return 0

    def _validate_date_range(self, start_dt, end_dt, duration):
        expected = self._calculate_expected_periods(start_dt, end_dt, duration)
        if expected > self.MAX_RECORDS:
            duration_label_map = {
                'daily': 'days',
                'weekly': 'weeks',
                'monthly': 'months',
                'yearly': 'years',
            }
            label = duration_label_map.get(duration, duration)
            return False, f"Maximum {self.MAX_RECORDS} records can be shown. Please select a date range within {self.MAX_RECORDS} {label}."
        return True, None

    def _get_date_format(self, duration):
        formats = {
            'daily': '%Y-%m-%d',
            'weekly': '%Y-W%V',
            'monthly': '%Y-%m',
            'yearly': '%Y',
        }
        return formats.get(duration, '%Y-W%V')

    def _is_period_complete(self, period, duration, today):
        """Returns True if the period has fully passed (its end date is before today)."""
        from datetime import timedelta, date
        logging.debug(f"_is_period_complete: period='{period}' duration='{duration}' today={today}")
        try:
            if duration == 'daily':
                period_end = date.fromisoformat(period)
                logging.debug(f"Daily period: period_end={period_end}, complete={period_end < today}")
            elif duration == 'weekly':
                week_start = datetime.strptime(f"{period}-1", '%G-W%V-%u').date()
                period_end = week_start + timedelta(days=6)
                logging.debug(f"Weekly period: week_start={week_start}, period_end={period_end}, complete={period_end < today}")
            elif duration == 'monthly':
                dt = datetime.strptime(period, '%Y-%m')
                # Last day of the month
                if dt.month == 12:
                    period_end = date(dt.year + 1, 1, 1) - timedelta(days=1)
                else:
                    period_end = date(dt.year, dt.month + 1, 1) - timedelta(days=1)
                logging.debug(f"Monthly period: period_end={period_end}, complete={period_end < today}")
            elif duration == 'yearly':
                period_end = date(int(period), 12, 31)
                logging.debug(f"Yearly period: period_end={period_end}, complete={period_end < today}")
            else:
                logging.warning(f"_is_period_complete: unknown duration '{duration}', returning False")
                return False
            result = period_end < today
            logging.debug(f"Period '{period}' complete: {result}")
            return result
        except (ValueError, Exception) as e:
            logging.warning(f"Failed to parse period '{period}' with duration '{duration}': {type(e).__name__}: {e}")
            return False

    def _format_period_for_display(self, period, duration):
        """Convert raw period string (e.g. '2025-12-07') to human-readable format (e.g. '7 Dec 2025')."""
        try:
            if duration == 'daily':
                dt = datetime.strptime(period, '%Y-%m-%d')
                return f"{dt.day} {dt.strftime('%b')} {dt.year}"
            elif duration == 'weekly':
                # Parse ISO week (e.g. '2025-W49') → Monday of that week
                dt = datetime.strptime(f"{period}-1", '%G-W%V-%u')
                return f"{dt.day} {dt.strftime('%b')} {dt.year}"
            elif duration == 'monthly':
                dt = datetime.strptime(period, '%Y-%m')
                return f"{dt.strftime('%b')} {dt.year}"
            elif duration == 'yearly':
                return period
        except (ValueError, Exception):
            return period
        return period

    def _aggregate_messages_by_period(self, start_dt, end_dt, duration):
        date_format = self._get_date_format(duration)
        testers = list(settings.TESTERS.PHONE_NUMBERS)

        pipeline = [
            # Stage 1: Project conversations as array
            {"$project": {
                "_id": 1,
                "display_name": 1,
                "conversations": {"$objectToArray": "$$ROOT"}
            }},

            # Stage 2: Filter out testers
            {"$match": {"_id": {"$nin": testers}}},

            # Stage 3: Unwind conversations
            {"$unwind": "$conversations"},

            # Stage 4: Filter valid conversation objects
            {"$match": {
                "conversations.k": {"$nin": ["_id", "display_name"]},
                "conversations.v.messages": {"$exists": True}
            }},

            # Stage 5: Add fields for filtering
            {"$addFields": {
                "conversation_id": "$conversations.k",
                "started_at": "$conversations.v.started_at",
                "messages": {
                    "$filter": {
                        "input": "$conversations.v.messages",
                        "as": "msg",
                        "cond": {
                            "$and": [
                                {"$gte": ["$$msg.created_at", start_dt]},
                                {"$lte": ["$$msg.created_at", end_dt]},
                                {"$ne": ["$$msg.content", ""]},
                                {"$ne": ["$$msg.content", None]}
                            ]
                        }
                    }
                }
            }},

            # Stage 6: Filter conversations with user messages
            {"$addFields": {
                "user_message_count": {
                    "$size": {
                        "$filter": {
                            "input": "$messages",
                            "as": "m",
                            "cond": {
                                "$and": [
                                    {"$eq": ["$$m.role", "user"]},
                                    {"$gt": [
                                        {"$size": {"$split": [{"$ifNull": ["$$m.content", ""]}, " "]}},
                                        3
                                    ]}
                                ]
                            }
                        }
                    }
                }
            }},

            # Stage 7: Only keep conversations with valid user messages
            {"$match": {"user_message_count": {"$gt": 0}}},

            # Stage 8: Add period field
            {"$addFields": {
                "period": {
                    "$dateToString": {
                        "format": date_format,
                        "date": "$started_at"
                    }
                }
            }},

            # Stage 9: Group by period, preserving conversation structure
            {"$group": {
                "_id": "$period",
                "conversations": {
                    "$push": {
                        "user_id": "$_id",
                        "display_name": "$display_name",
                        "conversation_id": "$conversation_id",
                        "started_at": "$started_at",
                        "messages": "$messages"
                    }
                }
            }},

            # Stage 10: Sort by period
            {"$sort": {"_id": 1}}
        ]

        return list(user_conversations_mongo_collection.aggregate(pipeline))

    def _extract_keywords(self, messages, all_stopwords, top_n=20):
        word_freq = {}
        for content in messages:
            words = re.findall(r'[\w\u0B00-\u0B7F]+', content)
            for word in words:
                if len(word) < 2:
                    continue
                if word.lower() in {s.lower() for s in all_stopwords}:
                    continue
                word_freq[word] = word_freq.get(word, 0) + 1

        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        return sorted_words[:top_n]

    def _format_single_conversation(self, conv: dict) -> str:
        """Format a single conversation for LLM readability."""
        user_id = conv.get("user_id", "Unknown")
        display_name = conv.get("display_name", "Unknown")
        conversation_id = str(conv.get("conversation_id", ""))[:8]
        messages = conv.get("messages", [])

        # Filter user messages >3 words
        filtered_messages = []
        for msg in messages:
            if msg.get("role") == "user":
                word_count = len(msg.get("content", "").split())
                if word_count <= 3:
                    continue
            filtered_messages.append(msg)

        if not filtered_messages:
            return ""

        parts = []
        parts.append(f"--- Conversation {conversation_id} ---")
        parts.append(f"User: {display_name} ({str(user_id)[-4:]})")

        # Include first 3 and last 3 messages if >6 total
        if len(filtered_messages) <= 6:
            msg_sample = filtered_messages
        else:
            msg_sample = filtered_messages[:3] + ["..."] + filtered_messages[-3:]

        for msg in msg_sample:
            if msg == "...":
                parts.append("  [...middle messages omitted...]")
                continue

            role = msg.get("role", "unknown")
            content = msg.get("content", "")

            if len(content) > 200:
                content = content[:200] + "..."

            if role == "user":
                parts.append(f"  User: {content}")
            elif role == "assistant":
                parts.append(f"  Bot: {content}")

        parts.append("")
        return "\n".join(parts)

    def _format_conversations_for_llm(
        self,
        conversations: list,
        period: str,
        max_tokens: int = 25000,
        max_conversations: int = 50
    ) -> tuple:
        """
        Format conversation data for LLM consumption with token budget management.

        Returns:
            Tuple of (formatted_text, metadata_dict)
        """
        import random

        encoding = tiktoken.encoding_for_model("gpt-4o-mini")

        if len(conversations) > max_conversations:
            random.seed(hash(period))
            conversations = random.sample(conversations, max_conversations)

        formatted_parts = []
        formatted_parts.append(f"=== USER CONVERSATIONS FOR PERIOD: {period} ===\n")
        formatted_parts.append(f"Total Conversations: {len(conversations)}\n\n")

        token_count = len(encoding.encode("\n".join(formatted_parts)))
        included_conversations = 0
        total_messages = 0
        skipped_conversations = 0

        for conv in conversations:
            conv_text = self._format_single_conversation(conv)
            if not conv_text:
                continue

            conv_tokens = len(encoding.encode(conv_text))

            if token_count + conv_tokens > max_tokens:
                skipped_conversations += 1
                continue

            formatted_parts.append(conv_text)
            token_count += conv_tokens
            included_conversations += 1
            total_messages += len(conv.get("messages", []))

        formatted_parts.append(f"\n=== END OF CONVERSATIONS ===")
        formatted_parts.append(f"\nIncluded: {included_conversations} conversations, {total_messages} messages")

        formatted_text = "\n".join(formatted_parts)

        metadata = {
            "total_conversations": len(conversations),
            "included_conversations": included_conversations,
            "skipped_conversations": skipped_conversations,
            "total_messages": total_messages,
            "estimated_tokens": token_count
        }

        return formatted_text, metadata

    def _generate_summary(self, conversations_data: list, period: str, openai_client):
        """
        Generate LLM summary from structured conversation data.

        Args:
            conversations_data: List of conversation objects from aggregation
            period: Period label for display
            openai_client: OpenAI client instance

        Returns:
            Summary string (2-4 bullet points)
        """
        if not conversations_data:
            return "No user messages found for this period."

        formatted_text, metadata = self._format_conversations_for_llm(
            conversations_data,
            period,
            max_tokens=25000,
            max_conversations=50
        )

        logging.info(
            f"Summary generation for {period}: "
            f"{metadata['included_conversations']}/{metadata['total_conversations']} conversations, "
            f"{metadata['total_messages']} messages, "
            f"~{metadata['estimated_tokens']} tokens"
        )

        try:
            system_prompt = """You are an analyst summarizing user conversations with a government chatbot for Odisha government services.

Your task: Analyze the provided conversation snippets and identify the main topics users wanted to know about.

Focus on:
- What government schemes, services, or information users asked about
- Common questions or concerns across multiple users
- Any patterns in the types of queries

Do NOT:
- List individual users or conversation IDs
- Quote specific messages verbatim
- Mention technical details like bot responses

Output format:
- Write 2-4 concise bullet points using '•' character
- Each point should represent a major topic/theme
- Combine related queries together
- Be specific about schemes/services mentioned
- Keep each point under 20 words"""

            user_prompt = (
                f"Based on the following user conversations from {period}, "
                f"summarize the main topics people wanted to know about:\n\n"
                f"{formatted_text}\n\n"
                "Write 2-4 bullet points about the main topics."
            )

            response = openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=500
            )

            summary = response.choices[0].message.content.strip()

            if '•' not in summary and '-' not in summary:
                lines = [line.strip() for line in summary.split('\n') if line.strip()]
                summary = '\n'.join([f"• {line}" for line in lines[:4]])

            return summary

        except Exception as e:
            logging.exception(f"LLM summary generation failed for {period}: {e}")

            noise_words = {
                "restart", "Hii", "south", "amazonaws", "s3", "com",
                "hello", "ok", "hi", "https", "http", "www", "whatsapp",
                "msg", "message", "hii", "okay"
            }
            all_stopwords = set(stopwords.words("english")) | ODIA_STOPWORDS | noise_words

            all_user_messages = []
            for conv in conversations_data[:10]:
                for msg in conv.get("messages", []):
                    if msg.get("role") == "user":
                        all_user_messages.append(msg.get("content", ""))

            if not all_user_messages:
                return "No user messages found."

            keywords = self._extract_keywords(all_user_messages, all_stopwords, top_n=5)
            return "\n".join([f"• {kw[0]}" for kw in keywords[:5]])


@csrf_exempt
def open_short_url(request, code):
    url = redis_client.get(f"short-url-{code}")
    if url:
        return redirect(url, permanent=False)
    else:
        return HttpResponse("Not found", status=404)


# ============================================================================
# New API Views for Role-Based Complaint Management System
# ============================================================================

from django.contrib.auth import get_user_model
from django.utils import timezone as django_timezone
from rest_framework.generics import get_object_or_404
from accounts.models import Role, UserRole
from .serializers import (
    RoleSerializer, UserRoleSerializer, UserRoleCreateSerializer,
    UserSerializer, UserCreateSerializer, UserUpdateSerializer,
    ComplaintListSerializer, ComplaintDetailSerializer,
    ComplaintStatusUpdateSerializer, ComplaintNotesUpdateSerializer,
    ComplaintDepartmentUpdateSerializer, ComplaintJanasunaniTokenUpdateSerializer,
    ForgotPasswordConfigSerializer,
)
from .permissions import (
    IsAdmin, CanManageUsers, CanViewWordCloud,
    get_complaint_filter_for_user, get_accessible_complaints,
    can_user_access_complaint,
)

User = get_user_model()


class UserProfileView(APIView):
    """GET /api/users/me/ - Current user profile with roles"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        return Response({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "name": user.get_full_name() or user.username,
            "phone_number": user.phone_number,
            "designation": user.designation,
            "roles": user.get_roles_with_localities(),
        })


class ForgotPasswordConfigView(APIView):
    """GET /api/auth/forgot-password-config/ - Returns contact info for password reset"""
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({
            "email": getattr(settings, 'FORGOT_PASSWORD_CONTACT_EMAIL', 'admin@example.com'),
            "phone": getattr(settings, 'FORGOT_PASSWORD_CONTACT_PHONE', ''),
            "message": getattr(settings, 'FORGOT_PASSWORD_MESSAGE', 'Contact administrator to reset password.'),
        })


class LocalitiesView(APIView):
    """GET /api/localities/ - Returns full block-gp-village data"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(block_village_gp_data)


class DepartmentListView(APIView):
    """GET /api/departments/ - Returns list of all departments with block-specific variants"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        departments = []
        block_specific_departments = [
            'Tehsildar (Revenue)',
            'Block Development Officer (Panchayati Raj)'
        ]

        # Get list of blocks from the block_village_gp_data
        block_names = [block['name'] for block in block_village_gp_data.get('blocks', [])]

        for dept in departments_list:
            if not dept or dept == "Unknown":
                continue

            if dept in block_specific_departments:
                # Create one entry for each block
                for block_name in block_names:
                    departments.append({"name": f"{dept} - {block_name}"})
            else:
                # Add department as-is
                departments.append({"name": dept})

        # Add Unknown at the end
        departments.append({"name": "Unknown"})

        return Response(departments)


class ComplaintListView(APIView):
    """
    GET /api/complaints/ - List complaints filtered by role/locality + query params

    Query params:
    - localities: Comma-separated list of block:gp:village (e.g., "Bhawanipatna:Artal:Ajarai,Dharamgarh::")
    - status: Filter by status (pending, in_progress, invalid, completed)
    - department: Filter by department name
    - search: Search in complaint message, name, phone number
    - page: Page number (default 1)
    - page_size: Items per page (default 20, max 100)
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Start with role-based filter
        base_filter = get_complaint_filter_for_user(request.user)
        queryset = Complaint.objects.filter(base_filter)

        # Apply locality filters from query params
        localities_param = request.query_params.get('localities', '')
        if localities_param:
            locality_q = Q()
            for locality in localities_param.split(','):
                parts = locality.split(':')
                if len(parts) >= 1 and parts[0]:
                    loc_filter = Q(user_block=parts[0])
                    if len(parts) >= 2 and parts[1]:
                        loc_filter &= Q(user_gp=parts[1])
                        if len(parts) >= 3 and parts[2]:
                            loc_filter &= Q(user_village=parts[2])
                    locality_q |= loc_filter
            if locality_q:
                queryset = queryset.filter(locality_q)

        # Apply status filter
        status_filter = request.query_params.get('status', '')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        # Apply department filter
        department_filter = request.query_params.get('department', '')
        if department_filter:
            queryset = queryset.filter(department=department_filter)

        # Apply search filter
        search = request.query_params.get('search', '')
        if search:
            queryset = queryset.filter(
                Q(complaint_message__icontains=search) |
                Q(name__icontains=search) |
                Q(user_phone_number__icontains=search) |
                Q(complaint_number__icontains=search)
            )

        # Apply date range filters
        created_after = request.query_params.get('created_after', '')
        if created_after:
            queryset = queryset.filter(created_at__date__gte=created_after)

        created_before = request.query_params.get('created_before', '')
        if created_before:
            queryset = queryset.filter(created_at__date__lte=created_before)

        # Order by created_at descending
        queryset = queryset.order_by('-created_at')

        # Pagination
        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 20)), 100)
        start = (page - 1) * page_size
        end = start + page_size

        total_count = queryset.count()
        complaints = queryset.prefetch_related('media_items')[start:end]

        serializer = ComplaintListSerializer(complaints, many=True)

        return Response({
            "results": serializer.data,
            "count": total_count,
            "page": page,
            "page_size": page_size,
            "total_pages": (total_count + page_size - 1) // page_size,
        })


class ComplaintDetailView(APIView):
    """GET /api/complaints/<uuid>/ - Complaint detail with images and notes"""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        complaint = get_object_or_404(Complaint, pk=pk)

        # Check permission
        if not can_user_access_complaint(request.user, complaint):
            return Response(
                {"detail": "You don't have permission to view this complaint."},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = ComplaintDetailSerializer(complaint)
        return Response(serializer.data)


class ComplaintStatusUpdateView(APIView):
    """PATCH /api/complaints/<uuid>/status/ - Update complaint status"""
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        complaint = get_object_or_404(Complaint, pk=pk)

        # Check permission
        if not can_user_access_complaint(request.user, complaint):
            return Response(
                {"detail": "You don't have permission to update this complaint."},
                status=status.HTTP_403_FORBIDDEN
            )

        old_status = complaint.status
        old_token = complaint.janasunani_token_number
        serializer = ComplaintStatusUpdateSerializer(complaint, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save(
                status_updated_at=django_timezone.now(),
                status_updated_by=request.user
            )

            # Create audit log for status change
            new_status = serializer.validated_data['status']
            ComplaintAuditLog.objects.create(
                complaint=complaint,
                field_name='status',
                old_value=old_status,
                new_value=new_status,
                changed_by=request.user
            )

            # Create audit log for token change if it changed
            new_token = serializer.validated_data.get('janasunani_token_number', old_token)
            if new_token != old_token:
                ComplaintAuditLog.objects.create(
                    complaint=complaint,
                    field_name='janasunani_token_number',
                    old_value=old_token,
                    new_value=new_token,
                    changed_by=request.user
                )

            return Response(ComplaintDetailSerializer(complaint).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ComplaintNotesUpdateView(APIView):
    """PATCH /api/complaints/<uuid>/notes/ - Update complaint notes"""
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        complaint = get_object_or_404(Complaint, pk=pk)

        # Check permission
        if not can_user_access_complaint(request.user, complaint):
            return Response(
                {"detail": "You don't have permission to update this complaint."},
                status=status.HTTP_403_FORBIDDEN
            )

        old_value = complaint.notes
        serializer = ComplaintNotesUpdateSerializer(complaint, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()

            # Create audit log
            ComplaintAuditLog.objects.create(
                complaint=complaint,
                field_name='notes',
                old_value=old_value,
                new_value=serializer.validated_data['notes'],
                changed_by=request.user
            )

            return Response(ComplaintDetailSerializer(complaint).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ComplaintDepartmentUpdateView(APIView):
    """PATCH /api/complaints/<uuid>/department/ - Update complaint department"""
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        complaint = get_object_or_404(Complaint, pk=pk)

        if not can_user_access_complaint(request.user, complaint):
            return Response(
                {"detail": "You don't have permission to update this complaint."},
                status=status.HTTP_403_FORBIDDEN
            )

        old_value = complaint.department
        serializer = ComplaintDepartmentUpdateSerializer(complaint, data=request.data, partial=True)

        if serializer.is_valid():
            serializer.save()

            # Create audit log
            ComplaintAuditLog.objects.create(
                complaint=complaint,
                field_name='department',
                old_value=old_value,
                new_value=serializer.validated_data['department'],
                changed_by=request.user
            )

            return Response(ComplaintDetailSerializer(complaint).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ComplaintJanasunaniTokenUpdateView(APIView):
    """PATCH /api/complaints/<uuid>/janasunani-token/ - Update Janasunani token number"""
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        complaint = get_object_or_404(Complaint, pk=pk)

        if not can_user_access_complaint(request.user, complaint):
            return Response(
                {"detail": "You don't have permission to update this complaint."},
                status=status.HTTP_403_FORBIDDEN
            )

        old_value = complaint.janasunani_token_number
        serializer = ComplaintJanasunaniTokenUpdateSerializer(complaint, data=request.data, partial=True)

        if serializer.is_valid():
            serializer.save()

            # Create audit log
            ComplaintAuditLog.objects.create(
                complaint=complaint,
                field_name='janasunani_token_number',
                old_value=old_value,
                new_value=serializer.validated_data['janasunani_token_number'],
                changed_by=request.user
            )

            return Response(ComplaintDetailSerializer(complaint).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ComplaintExportView(APIView):
    """GET /api/complaints/export/ - Export filtered complaints to Excel"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from openpyxl import Workbook
        from .rag_background.s3_manager import generate_public_url

        # Start with role-based filter
        base_filter = get_complaint_filter_for_user(request.user)
        queryset = Complaint.objects.filter(base_filter)

        # Apply same filters as list view
        localities_param = request.query_params.get('localities', '')
        if localities_param:
            locality_q = Q()
            for locality in localities_param.split(','):
                parts = locality.split(':')
                if len(parts) >= 1 and parts[0]:
                    loc_filter = Q(user_block=parts[0])
                    if len(parts) >= 2 and parts[1]:
                        loc_filter &= Q(user_gp=parts[1])
                        if len(parts) >= 3 and parts[2]:
                            loc_filter &= Q(user_village=parts[2])
                    locality_q |= loc_filter
            if locality_q:
                queryset = queryset.filter(locality_q)

        status_filter = request.query_params.get('status', '')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        department_filter = request.query_params.get('department', '')
        if department_filter:
            queryset = queryset.filter(department=department_filter)

        search = request.query_params.get('search', '')
        if search:
            queryset = queryset.filter(
                Q(complaint_message__icontains=search) |
                Q(name__icontains=search) |
                Q(user_phone_number__icontains=search)
            )

        created_after = request.query_params.get('created_after', '')
        if created_after:
            queryset = queryset.filter(created_at__date__gte=created_after)

        created_before = request.query_params.get('created_before', '')
        if created_before:
            queryset = queryset.filter(created_at__date__lte=created_before)

        complaints = queryset.prefetch_related("media_items").order_by('-created_at')

        wb = Workbook()
        ws = wb.active
        ws.title = "Complaints"

        headers = [
            "Complaint Number",
            "Name",
            "Phone Number",
            "Address",
            "Block",
            "Gram Panchayat",
            "Village",
            "Locality",
            "Complaint Message",
            "Department",
            "Status",
            "Notes",
            "Created At",
            "Status Updated At",
            "Attachments",
        ]
        ws.append(headers)

        for c in complaints:
            media_urls = []
            for media in c.media_items.all():
                url = generate_public_url(media.file.name, SEVEN_DAYS_IN_SECONDS)
                media_urls.append(url)

            ws.append([
                c.complaint_number,
                c.name,
                c.user_phone_number,
                c.user_address,
                c.user_block,
                c.user_gp,
                c.user_village,
                c.user_locality,
                c.complaint_message,
                c.department,
                c.status,
                c.notes,
                c.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                c.status_updated_at.strftime("%Y-%m-%d %H:%M:%S") if c.status_updated_at else "",
                "\n".join(media_urls),
            ])

        response = HttpResponse(
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        filename = f"complaints_export_{datetime.now().strftime('%Y-%m-%d')}.xlsx"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        wb.save(response)
        return response


# ============================================================================
# Admin Views for User Management
# ============================================================================

class UserListView(APIView):
    """
    GET /api/users/ - List all users (admin only)
    POST /api/users/ - Create new user (admin only)
    """
    permission_classes = [IsAuthenticated, CanManageUsers]

    def get(self, request):
        users = User.objects.all().order_by('username')
        serializer = UserSerializer(users, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = UserCreateSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserDetailView(APIView):
    """
    GET /api/users/<id>/ - Get user detail (admin only)
    PUT /api/users/<id>/ - Update user (admin only)
    DELETE /api/users/<id>/ - Delete user (admin only)
    """
    permission_classes = [IsAuthenticated, CanManageUsers]

    def get(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        serializer = UserSerializer(user)
        return Response(serializer.data)

    def put(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        serializer = UserUpdateSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(UserSerializer(user).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        if user == request.user:
            return Response(
                {"detail": "You cannot delete your own account."},
                status=status.HTTP_400_BAD_REQUEST
            )
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RoleListView(APIView):
    """
    GET /api/roles/ - List all available roles
    POST /api/roles/ - Create new role (admin only)
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        roles = Role.objects.all()
        serializer = RoleSerializer(roles, many=True)
        return Response(serializer.data)

    def post(self, request):
        if not request.user.can_manage_users():
            return Response(
                {"detail": "You don't have permission to create roles."},
                status=status.HTTP_403_FORBIDDEN
            )
        serializer = RoleSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserRoleListView(APIView):
    """
    GET /api/user-roles/ - List user roles (admin only)
    POST /api/user-roles/ - Assign role to user (admin only)
    """
    permission_classes = [IsAuthenticated, CanManageUsers]

    def get(self, request):
        # Optional filter by user_id
        user_id = request.query_params.get('user_id')
        if user_id:
            user_roles = UserRole.objects.filter(user_id=user_id).select_related('role', 'user')
        else:
            user_roles = UserRole.objects.all().select_related('role', 'user')
        serializer = UserRoleSerializer(user_roles, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = UserRoleCreateSerializer(data=request.data)
        if serializer.is_valid():
            user_role = serializer.save()
            return Response(UserRoleSerializer(user_role).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserRoleDetailView(APIView):
    """DELETE /api/user-roles/<id>/ - Remove role from user (admin only)"""
    permission_classes = [IsAuthenticated, CanManageUsers]

    def delete(self, request, pk):
        user_role = get_object_or_404(UserRole, pk=pk)
        user_role.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CopyRolesView(APIView):
    """POST /api/users/<id>/copy-roles-from/<source_id>/ - Copy roles from another user"""
    permission_classes = [IsAuthenticated, CanManageUsers]

    def post(self, request, pk, source_id):
        target_user = get_object_or_404(User, pk=pk)
        source_user = get_object_or_404(User, pk=source_id)

        # Get all roles from source user
        source_roles = source_user.user_roles.all()

        created_count = 0
        for source_role in source_roles:
            # Try to create the same role for target user
            _, created = UserRole.objects.get_or_create(
                user=target_user,
                role=source_role.role,
                block=source_role.block,
                gp=source_role.gp,
                village=source_role.village,
            )
            if created:
                created_count += 1

        return Response({
            "message": f"Copied {created_count} roles from {source_user.username} to {target_user.username}",
            "roles_copied": created_count,
        })
