import logging
import os
import threading
from datetime import datetime, timezone
from io import BytesIO

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from pymongo import MongoClient

from api.helpers.exceptions import log_exception
from api.models import RAGInputFile
from api.rag_background import steps
from django.conf import settings

from api.utils import google_drive_timestamp_to_datetime

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

_google_drive_service = None
_drive_lock = threading.Lock()
drive_folder_id_name_mapping = dict()


def get_google_drive_service():
    """Return a lazily initialized Google Drive v3 API service client."""
    global _google_drive_service
    if _google_drive_service is None:
        with _drive_lock:
            if _google_drive_service is None:
                creds_path = settings.GOOGLE_DRIVE_CONNECTOR.CREDENTIALS_PATH
                if not creds_path or not os.path.exists(creds_path):
                    raise RuntimeError(
                        f"Google Drive credentials file not found: {creds_path}"
                    )
                creds = service_account.Credentials.from_service_account_file(
                    creds_path, scopes=SCOPES
                )
                _google_drive_service = build("drive", "v3", credentials=creds)
    return _google_drive_service


def download_file(file_id: str) -> BytesIO:
    request = get_google_drive_service().files().get_media(fileId=file_id)
    file_buffer = BytesIO()
    downloader = MediaIoBaseDownload(file_buffer, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    file_buffer.seek(0)
    return file_buffer


def google_drive_after(folder_id, last_execution_time, folder_depth=0):
    query = f"'{folder_id}' in parents and " f"trashed=false "

    logger.info(f"Drive query: {query}")
    files = []
    page_token = None
    while True:
        results = (
            get_google_drive_service()
            .files()
            .list(
                q=query,
                fields="nextPageToken, files(id, name, parents, modifiedTime, mimeType)",
                pageSize=1000,
                pageToken=page_token,
            )
            .execute()
        )
        for item in results.get("files", []):
            if item["mimeType"] == "application/vnd.google-apps.folder":
                # Recurse into subfolder
                files.extend(
                    google_drive_after(
                        item["id"], last_execution_time, folder_depth=folder_depth + 1
                    )
                )
            else:
                files.append(item)

        page_token = results.get("nextPageToken")
        if not page_token:
            break

    # print during the final return
    if folder_depth == 0:
        logger.info(f"Listed {len(files)} files from google drive")
    return files


def resolve_folder_path(parents):
    # todo: this function is too expensive, calling api recursively. Optimise this further. Caching for now.
    if not parents:
        return ""

    folder_names = []
    for parent_id in parents:
        if parent_id in drive_folder_id_name_mapping:
            folder = drive_folder_id_name_mapping[parent_id]
        else:
            folder = (
                get_google_drive_service()
                .files()
                .get(fileId=parent_id, fields="id, name, parents")
                .execute()
            )
            drive_folder_id_name_mapping[parent_id] = folder

        folder_names.insert(0, folder["name"])
        parent_path = resolve_folder_path(folder.get("parents"))
        if parent_path:
            folder_names.insert(0, parent_path)
    return "/".join([p for p in folder_names if p])


def build_s3_path(filename, parents):
    prefix = settings.GOOGLE_DRIVE_CONNECTOR.CONNECTOR_ID
    parent_path = resolve_folder_path(parents) if parents else ""

    final_path = f"{prefix}/{parent_path}/{filename}" if parent_path else f"{prefix}/{filename}"
    logger.info(f"Built s3 path: {final_path}")
    return final_path


def deindex_removed_files():
    # todo: find the deleted files and push to deletion queue
    pass


def index_with_google_drive(root_folder_id):
    logger.info(f"Starting google drive indexing for root_folder_id: {root_folder_id}")
    client = MongoClient(settings.MONGO.URI)
    mongo_db = client[settings.MONGO.DB_NAME]

    google_drive_connector_last_execution_time_key = f"google_drive_connector_last_execution_time__{root_folder_id}"

    last_execution_time = mongo_db["unstructured"].find_one(
        {"_id": google_drive_connector_last_execution_time_key}
    )

    if last_execution_time is not None:
        last_execution_time = last_execution_time["time"]
    else:
        last_execution_time = datetime(year=1970, month=1, day=1)

    files = google_drive_after(
        root_folder_id, last_execution_time
    )

    for drive_file in files:
        logger.info(f"Processing file: {drive_file}")
        file_id = drive_file["id"]
        filename = drive_file["name"]
        parents = drive_file.get("parents", [])

        if root_folder_id not in parents:
            parents.append(root_folder_id)
            logger.info(f"updated parents: {parents}")

        s3_path = build_s3_path(filename, parents)
        last_modified = google_drive_timestamp_to_datetime(drive_file["modifiedTime"])

        try:
            rag_input_file = RAGInputFile.objects.get(path=s3_path)
            if rag_input_file.file_modified_at >= last_modified:
                logger.info(
                    f"We already have the latest copy of {s3_path}. "
                    f"Google drive file id {file_id}. "
                    f"Saved copy modified at: {rag_input_file.file_modified_at}, "
                    f"latest copy modified at: {last_modified}. Skipping."
                )
                continue
            else:
                logger.info(
                    f"File needs updating: {s3_path}. "
                    f"Google drive file id {file_id}. "
                    f"Saved copy modified at: {rag_input_file.file_modified_at}, "
                    f"latest copy modified at: {last_modified}."
                )

        except RAGInputFile.DoesNotExist:
            logger.info(
                f"New file found: {s3_path}. "
                f"Google drive file id {file_id}. "
                f"Modified at: {last_modified}."
            )

        try:
            file_content = download_file(file_id)
            steps.save_file_to_rag_storage(
                filename, file_id, s3_path, last_modified, file_content
            )
        except Exception as e:
            log_exception(e, extra_data={
                'root_folder_id': root_folder_id,
                'filename': filename,
                'file_id': file_id,
                's3_path': s3_path
            })

    latest_files = set([drive_file["id"] for drive_file in files])

    mongo_db["unstructured"].update_one(
        {"_id": google_drive_connector_last_execution_time_key},
        {"$set": {"time": datetime.now(timezone.utc)}},
        upsert=True,
    )

    return latest_files
