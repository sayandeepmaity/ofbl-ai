import secrets
import string
from fast_langdetect import detect
from typing import List
import logging
import re
from spellchecker import SpellChecker
from nltk.corpus import stopwords, wordnet
from nltk.tokenize import word_tokenize
from wordfreq import zipf_frequency

# Download required NLTK resources only if missing locally
import nltk

for _nltk_resource, _nltk_pkg in [
    ("tokenizers/punkt", "punkt"),
    ("tokenizers/punkt_tab", "punkt_tab"),
    ("corpora/stopwords", "stopwords"),
    ("corpora/wordnet", "wordnet"),
]:
    try:
        nltk.data.find(_nltk_resource)
    except LookupError:
        nltk.download(_nltk_pkg, quiet=True)

BASE62 = string.ascii_letters + string.digits


from datetime import datetime, timezone
from django.conf import settings
from urllib.parse import urlparse
import os

from api.rag_background.openai_manager import openai_client

spell = SpellChecker()
stop_words = set(stopwords.words("english"))

with open(
    os.path.join(settings.BASE_DIR, "api", "resources", "departments_list.txt")
) as file:
    departments_list = file.read().splitlines()
    all_departments_string = ""
    for department in departments_list:
        all_departments_string += f"[{department}], "
    all_departments_string = all_departments_string[:-2]


def get_file_type_from_url(url):
    path = urlparse(url).path           # extract path without query params
    ext = os.path.splitext(path)[1]     # includes leading dot
    return ext[1:] if ext else ''       # 'pdf'


def get_filename(url):
    path = urlparse(url).path
    name = os.path.basename(path)
    return name or ''


def validate_input_field_using_llm(field_name, value):
    messages = [
        {
            "role": "system",
            "content": f"You are a system which can validate some input provided by any random user in a web form. "
                       f"Make an educated guess based on the field name and output only one word based on your guess. "
                       f"Be very lenient with your guess."
                       f"If you believe that the provided input can be a valid value for the provided field name, "
                       f"then output the word valid otherwise invalid. Say invalid only if you are 100% sure. We want "
                       f"as many valid as possible. Address fields may not be complete. That's okay.",
        },
        {"role": "user", "content": f"field name: {field_name}, value: {value}"},
    ]

    logging.info(f"validate_input_field_using_llm messages: {messages}")
    response = openai_client.chat.completions.create(
        model=settings.OPENAI.LLM_MODEL, messages=messages
    )
    logging.info(f"validate_input_field_using_llm model_dump_json: {response.model_dump_json()}")
    return response.choices[0].message.content == "valid"


def get_department_by_complaint_text(complaint_text, block_name):
    def post_process_department_name(department_name):
        if 'Tehsildar' in department_name or 'Block Development Officer' in department_name:
            return f"{department_name} - {block_name}"
        else:
            return department_name

    messages = [
        {
            "role": "system",
            "content": f"You are a system which can receive some complaints from users and based on the text, it can "
                       f"tell to which government department this complaint should go. "
                       f"Make an educated guess based on the text provided and return only the exact name of the department in "
                       f"your response. No other prefix or suffix text. "
                       f"Choose a department from one of the following: {all_departments_string}",
        },
        {"role": "user", "content": f"{complaint_text}"},
    ]

    response = openai_client.chat.completions.create(
        model=settings.OPENAI.LLM_MODEL, messages=messages
    )
    data = response.model_dump()
    logging.info(data)
    selected_department = data['choices'][0]['message']['content']
    if selected_department not in departments_list:  # retry
        logging.warning(f"selected_department: {selected_department} not valid. Retrying.")
        messages.extend(
            [
                {"role": "assistant", "content": f"{selected_department}"},
                {"role": "user", "content": "Please select a valid value"},
            ]
        )

        response = openai_client.chat.completions.create(
            model=settings.OPENAI.LLM_MODEL, messages=messages
        )
        data = response.model_dump()
        logging.info(data)
        selected_department = data['choices'][0]['message']['content']
        if selected_department not in departments_list:  # return unknown
            logging.warning(f"selected_department: {selected_department} retry failed. Returning Unknown.")
            return "Unknown"
        else:
            return post_process_department_name(selected_department)
    else:
        logging.warning(f"selected_department: {selected_department} in first attempt.")
        return post_process_department_name(selected_department)


def google_drive_timestamp_to_datetime(iso_str):
    return datetime.fromisoformat(iso_str.replace("Z", "+00:00"))


def get_language_name_from_code(language_code):
    match language_code:
        case "en":
            return "English"
        case "or":
            return "Odia"
        case _:
            raise ValueError(f"Language code {language_code} unknown")


def get_synonyms(word):
    synonyms = set()
    for syn in wordnet.synsets(word):
        for lemma in syn.lemmas():
            synonym = lemma.name().replace("_", " ")
            if synonym != word:
                synonyms.add(synonym)
    return list(synonyms)


def preprocess_user_message(message):
    # Lowercase
    message = message.lower()

    # Remove special characters (keep letters, numbers, spaces)
    message = re.sub(r"[^a-z0-9\s]", "", message)

    # Collapse multiple spaces
    message = re.sub(r"\s+", " ", message).strip()

    # Tokenize words
    words = word_tokenize(message)

    # Spell correction
    # corrected_words = list()
    # for word in words:
    #     correction = spell.correction(word)
    #     if correction:
    #         corrected_words.append(correction)
    #     else:
    #         corrected_words.append(word)

    # Remove stop words
    filtered_words = [w for w in words if w not in stop_words]

    # Synonym expansion
    # expanded_words = []
    # for word in filtered_words:
    #     expanded_words.append(word)
    #     synonyms = get_synonyms(word)
    #     # Limit number of synonyms to prevent excessive growth
    #     expanded_words.extend([word] + synonyms[:2])  # Take first 2 synonyms as example

    return " ".join(filtered_words)


def get_keywords_for_full_text_search(text: str) -> List[str]:
    known_scheme_names = {'vasundhara'}
    word_list = text.split()

    # Keep words that are either non-English OR known scheme names
    words = [
        w for w in word_list
        if zipf_frequency(w.lower(), "en") < 2.0 or (w.lower() in known_scheme_names)
    ]

    logging.info(f"get_keywords_for_full_text_search: {words}")
    return words


def detect_language(text):
    # the library incorrectly detects sometimes. We want to be sure while detecting some languages.
    logging.info(f"Language detect requested. Snippet: {text[:20]}")
    if 'କ' in text:
        return [{'lang': 'or', 'score': 1.0}]
    elif 'अ' in text:
        return [{'lang': 'hi', 'score': 1.0}]
    else:
        return detect(text)


def generate_url_short_code(length):
    return ''.join(secrets.choice(BASE62) for _ in range(length))


def is_mostly_english(s, threshold=0.5):
    ascii_count = sum(1 for c in s if ord(c) < 128)
    return ascii_count / max(len(s), 1) >= threshold
