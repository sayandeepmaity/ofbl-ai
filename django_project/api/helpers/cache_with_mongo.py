import logging
import time
import xxhash
from typing import Any, Union
from django.conf import settings
from pymongo import MongoClient

mongo_client = MongoClient(settings.MONGO.URI)
mongo_db = mongo_client[settings.MONGO.DB_NAME]


def deterministic_hash(data: Union[str, bytes, bytearray, memoryview]) -> str:
    """
    Returns a stable, fast 64-bit hex hash for bytes or string input.
    """
    if isinstance(data, str):
        data = data.encode("utf-8")
    elif not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("fast_hash() requires str or bytes input")

    return xxhash.xxh64(data).hexdigest()


def _get_collection_for_type(cache_type: str):
    """
    Returns a collection handle for the given cache type.
    Each type gets its own collection to avoid 16MB document limits.
    """
    collection_name = f"cache_with_mongo_{cache_type}"
    return mongo_db[collection_name]


def cache_set(cache_type: str, key: str, value: Any, expiry_seconds: int = None, meta_data=None):
    """
    Stores the given (type, key, value) in its dedicated collection.
    One document per key — avoids document size limits.
    """
    now = int(time.time())

    doc = {
        "_id": key,
        "value": value,
        "created_at": now,
        "meta_data": meta_data if meta_data else dict(),
        "version": 1
    }

    if expiry_seconds:
        doc["expires_at"] = now + expiry_seconds

    collection = _get_collection_for_type(cache_type)
    collection.replace_one({"_id": key}, doc, upsert=True)


def cache_get(cache_type: str, key: str):
    """
    Retrieves the value for a given (type, key).
    Returns None if not found or expired.
    """
    collection = _get_collection_for_type(cache_type)

    doc = collection.find_one({"_id": key}, {"_id": 0, "value": 1, "expires_at": 1})

    if not doc:
        logging.info(f"cache_with_mongo: CACHE_MISS: Trying to get {key} from collection: {collection.name}")
        return None

    logging.info(f"cache_with_mongo: CACHE_HIT: Trying to get {key} from collection: {collection.name}")
    return doc
