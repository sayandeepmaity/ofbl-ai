import threading

import boto3
from django.conf import settings

THREE_DAYS_IN_SECONDS = 259200

_s3 = None
_s3_lock = threading.Lock()


def get_s3_client():
    """Return a lazily initialized S3 boto3 client using current Django settings."""
    global _s3
    if _s3 is None:
        with _s3_lock:
            if _s3 is None:
                _s3 = boto3.client(
                    "s3",
                    region_name=settings.S3.REGION,
                    aws_access_key_id=settings.S3.ACCESS_KEY,
                    aws_secret_access_key=settings.S3.SECRET_KEY,
                )
    return _s3


def generate_public_url(
    path: str, public_url_expiry_seconds=THREE_DAYS_IN_SECONDS
) -> str:
    return get_s3_client().generate_presigned_url(
        ClientMethod="get_object",
        Params={"Bucket": settings.S3.BUCKET_NAME, "Key": path},
        ExpiresIn=public_url_expiry_seconds,
    )
