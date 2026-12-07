from api.utils import detect_language
from PIL import Image
import pytesseract
import datetime
import io
import logging
import re
from io import BytesIO
from pathlib import Path

import fitz  # PyMuPDF
import requests
from langchain.text_splitter import RecursiveCharacterTextSplitter

from api.exceptions import AppException
from api.helpers.embedding_providers import *
from api.models import RAGInputFile
from api.rag_background.qdrant_manager import QdrantService
from api.helpers.translation import translate_to_english
from api.helpers import cache_with_mongo

"""
    step 1: save_file_to_internal_storage
"""


def save_file_to_rag_storage(
    file_name: str,
    client_file_id: str,
    path: str,
    last_modified: datetime.datetime,
    content: BytesIO,
):
    rag_input_file = RAGInputFile().create_or_update_file(
        path, client_file_id, content, last_modified
    )
    try:
        logging.info(f"Saved file {rag_input_file.path}")
        chunking_and_embedding_single_file(rag_input_file)
    except Exception as e:
        logging.exception(e)
        rag_input_file.record_exception(e)
        raise e


"""
    step 2: chunking and embedding
"""


def chunking_and_embedding_to_db(rag_input_file: RAGInputFile):
    supported_file_extensions = ["pdf"]
    extension = Path(rag_input_file.name).suffix.lstrip(".").lower()
    if extension not in supported_file_extensions:
        raise AppException(
            message=f"'{extension}' type files are not supported",
            error_code=None,
            metadata={"rag_input_file.status": "SKIPPED_UNSUPPORTED_FILE_TYPE"},
        )

    file_url = rag_input_file.file.url
    response = requests.get(file_url)
    if response.status_code != 200:
        raise ValueError(
            f"Received http status {response.status_code} while fetching file {file_url}"
        )
    pdf_stream = io.BytesIO(response.content)
    text = ""

    # Loop through all pages and extract text
    with fitz.open(stream=pdf_stream, filetype="pdf") as doc:
        for page_index, page in enumerate(doc, start=1):
            logging.info(f"Processing page: {page_index}")
            page_text = page.get_text().strip() + "\n"
            # if "a" not in page_text.lower():  # valid english only
            #     rag_input_file.append_log(
            #         f"Page {page.number + 1} looks invalid. Content snapshot: '{page_text[:20]}' Skipping."
            #     )

            language_cache_key = cache_with_mongo.deterministic_hash(page_text)
            language_cache_value = cache_with_mongo.cache_get(
                'language__fast_langdetect',
                language_cache_key
            )
            if language_cache_value:
                logging.info(f'Found language in the cache: {language_cache_value}')
                language = language_cache_value['value']
            else:
                logging.info(f'Detecting language using fast_langdetect')
                language = detect_language(page_text)[0]
                logging.info(f"Detected language: {language}")
                cache_with_mongo.cache_set(
                    'language__fast_langdetect',
                    language_cache_key,
                    language,
                    meta_data={'source_file_path': rag_input_file.path}
                )

            if language['score'] > 0.6 and language['lang'] in ('hi', 'or'):
                text += translate_to_english(page_text, cache_meta_data={'source_file_path': rag_input_file.path})
            else:
                text += page_text

            del page_text  # so that we don't mix up during ocr

            # do OCR
            no_ocr_files = [
                'PMAY-G Guidelines.pdf',
                'MKUY GUIDELINE_FINAL.pdf',
                'User Manual of Seed License by Director of Horticulture for District.pdf'
            ]
            if not settings.RAG.OCR_ENABLED:
                logging.warning("OCR is completely disabled. Will skip.")
            elif rag_input_file.name in no_ocr_files:
                images = list()
                logging.info(f"{rag_input_file.name} is marked for No OCR. Skipping.")
            else:
                images = page.get_images(full=True)
                logging.info(f"Detected images: {images}")

            for img_index, img in enumerate(images):
                logging.info(f"Performing ocr on image {img_index + 1} on page {page_index}")
                xref = img[0]
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                width, height = base_image["width"], base_image["height"]

                # Only consider images larger than 300x300 to ignore icons and stuff
                if width > 300 and height > 300:
                    logging.info(f"Processing image of size {width}x{height}")
                    ocr_cache_key = cache_with_mongo.deterministic_hash(image_bytes)
                    ocr_cache_value = cache_with_mongo.cache_get('pytesseract_ocr', ocr_cache_key)
                    if ocr_cache_value:
                        ocr_text = ocr_cache_value['value']
                        logging.info('Found ocr text in the cache')
                    else:
                        logging.info('Extracting text using OCR')
                        img = Image.open(io.BytesIO(image_bytes))
                        ocr_text = pytesseract.image_to_string(img, lang="eng+hin+ori").strip()
                        cache_with_mongo.cache_set(
                            'pytesseract_ocr',
                            ocr_cache_key,
                            ocr_text,
                            meta_data={'source_file_path': rag_input_file.path}
                        )

                    if ocr_text:
                        logging.info(f"Got {len(ocr_text)} characters from image. Sample: '{ocr_text[:30]}'")

                        language_cache_key = cache_with_mongo.deterministic_hash(ocr_text)
                        language_cache_value = cache_with_mongo.cache_get(
                            'language__fast_langdetect',
                            language_cache_key
                        )
                        if language_cache_value:
                            logging.info(f'Found language in the cache: {language_cache_value}')
                            language = language_cache_value['value']
                        else:
                            logging.info(f'Detecting language using fast_langdetect')
                            language = detect_language(ocr_text)[0]
                            logging.info(f"Detected language: {language}")
                            cache_with_mongo.cache_set(
                                'language__fast_langdetect',
                                language_cache_key,
                                language,
                                meta_data={'source_file_path': rag_input_file.path}
                            )

                        if language['score'] > 0.6 and language['lang'] in ('hi', 'or'):
                            text += translate_to_english(ocr_text, cache_meta_data={'source_file_path': rag_input_file.path})
                        else:
                            text += ocr_text

                        text += ocr_text
                    else:
                        logging.warning(f"No text found in image")
                else:
                    logging.warning(f"Ignoring image of size {width}x{height}")

    if not re.search("[a-zA-Z]", text):
        logging.error("No text present in the provided file.")
        raise AppException(
            message=f"No text found in file. Sample: '{text[:20]}'",
            error_code=None,
            metadata={"rag_input_file.status": "NO_TEXT_IN_FILE"},
        )

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
    chunks = splitter.split_text(text)

    logging.info(f"Starting embedding for {rag_input_file}")
    embeddings = globals()[settings.EMBEDDINGS.CLASS]().embed_documents(
        chunks,
        cache_meta_data={'source_file_path': rag_input_file.path}
    )
    logging.info(f"Completed embedding for {rag_input_file}")

    logging.info(f"Starting qdrant upload for {rag_input_file}")
    qdrant = QdrantService.get_client()

    payloads = [
        {
            "source": str(rag_input_file.id),
            "source_type": "db_file_id",
            "source_file_path": rag_input_file.path,
            "text": chunk,
            "chunk_index": i,  # add sequential index
        }
        for i, chunk in enumerate(chunks)
    ]

    qdrant.upload_collection(
        collection_name=settings.QDRANT.COLLECTION_NAME,
        vectors=embeddings,
        payload=payloads,
        batch_size=64,
    )


def chunking_and_embedding_single_file(rag_input_file: RAGInputFile):
    logging.info(f"Starting chunking_and_embedding for {rag_input_file}")
    try:
        try:
            rag_input_file.update_status("STARTING_EMBEDDING")
            chunking_and_embedding_to_db(rag_input_file=rag_input_file)
            rag_input_file.update_status("INDEXING_COMPLETED")
            logging.info(f"Indexing of {rag_input_file} completed successfully.")
        except AppException as e:
            logging.exception(e)
            rag_input_file.record_exception(
                e, status=e.metadata.get("rag_input_file.status", "ERROR")
            )
        except Exception as e:
            logging.exception(e)
            rag_input_file.record_exception(e)
    except Exception as e:
        logging.exception(e)
    logging.info("chunking_and_embedding execution complete")
