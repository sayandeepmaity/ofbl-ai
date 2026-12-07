import datetime
import logging

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.db import models
import uuid
from io import BytesIO
from django.conf import settings
from qdrant_client.http import models as qdrant_models

from api.rag_background.qdrant_manager import QdrantService
from django.utils import timezone


class Complaint(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('invalid', 'Invalid'),
        ('completed', 'Completed'),
        ('moved_to_janasunani', 'Moved to Janasunani'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, blank=False)
    user_phone_number = models.CharField(max_length=100, blank=False, null=False)
    user_address = models.TextField(blank=False)
    user_locality = models.CharField(max_length=200, default="", null=False)
    user_block = models.CharField(max_length=200, default="", null=False)
    user_gp = models.CharField(max_length=200, default="", null=False)
    user_village = models.CharField(max_length=200, default="", null=False)
    complaint_message = models.TextField(blank=False, null=False)
    department = models.CharField(max_length=100)
    raw_conversation = models.TextField(blank=False, null=False)
    raw_complaint_json = models.TextField(blank=False, null=False)
    complaint_number = models.IntegerField(unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # New fields for complaint management
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        db_index=True
    )
    status_updated_at = models.DateTimeField(null=True, blank=True)
    status_updated_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_complaints'
    )
    notes = models.TextField(blank=True, default="")
    janasunani_token_number = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Token number when complaint is moved to Janasunani system"
    )

    def __str__(self):
        return str(self.id)

    def save(self, *args, **kwargs):
        starting_complaint_number = 1000
        if not self.complaint_number:
            last = Complaint.objects.order_by('-complaint_number').first()
            self.complaint_number = (last.complaint_number + 1) if last else starting_complaint_number
        super().save(*args, **kwargs)


class ComplaintAuditLog(models.Model):
    """Audit trail for tracking changes to complaint fields"""
    FIELD_CHOICES = [
        ('status', 'Status'),
        ('department', 'Department'),
        ('notes', 'Notes'),
        ('janasunani_token_number', 'Janasunani Token Number'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name='audit_logs'
    )
    field_name = models.CharField(max_length=50, choices=FIELD_CHOICES)
    old_value = models.TextField(blank=True, default="")
    new_value = models.TextField(blank=True, default="")
    changed_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        related_name='complaint_changes'
    )
    changed_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-changed_at']
        indexes = [
            models.Index(fields=['complaint', '-changed_at']),
            models.Index(fields=['changed_by', '-changed_at']),
        ]

    def __str__(self):
        return f"{self.complaint.complaint_number} - {self.field_name} changed"


class RAGInputFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, blank=False)
    client_file_id = models.CharField(max_length=150, null=True)
    file = models.FileField(storage=default_storage, max_length=200)
    path = models.CharField(max_length=1024, db_index=True)
    status = models.CharField(
        choices=(
            ("FILE_RECEIVED", "File received"),
            ("SCHEDULED_FOR_EMBEDDING", "Scheduled for embedding"),
            ("STARTING_EMBEDDING", "Starting embedding"),
            ("INDEXING_COMPLETED", "Indexing completed"),
            ("NO_TEXT_IN_FILE", "No text found in file"),
            ("ERROR", "Error"),
            ("SKIPPED_UNSUPPORTED_FILE_TYPE", "Skipped unsupported file type"),
            ("REINDEXING_REQUESTED", "Reindexing requested"),
        )
    )
    logs = models.TextField(blank=True, default="")
    file_modified_at = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def create_or_update_file(
            self,
            s3_path: str,
            client_file_id: str,
            content: BytesIO,
            file_modified_at: datetime.datetime,
    ):
        """
        Save file content to a specific S3 path, overwriting if exists.
        :param content: BytesIO content of the file
        :param client_file_id: The file ID provided by the client
        :param s3_path: Desired path in S3, e.g., 'uploads/myfile.pdf'
        :param file_modified_at: the timestamp when the file was last modified
        """
        # Check if this path already exists in DB
        if client_file_id:
            existing = RAGInputFile.objects.filter(
                client_file_id=client_file_id
            ).first()
        else:
            existing = RAGInputFile.objects.filter(path=s3_path).first()

        if existing:
            obj = existing
            obj.logs += "\nUpdating file"
        else:
            obj = self
            obj.logs += "\nCreating file"

        obj.file.save(
            name=s3_path,
            content=ContentFile(content.getvalue()),
            save=False,  # prevent premature save
        )
        obj.path = s3_path
        obj.client_file_id = client_file_id
        obj.name = s3_path.split("/")[-1]
        obj.status = "FILE_RECEIVED"
        obj.file_modified_at = file_modified_at
        obj.save()
        return obj

    def update_status(self, status):
        self.logs += f"\nUpdating status. Old: {self.status}, New: {status}"
        self.status = status
        self.save()
        return self

    def append_log(self, line):
        self.logs += f"\nError: {line}"
        logging.info(f"Appending log line: {line} to {self}")
        self.save()

    def record_exception(self, exception: Exception, status="ERROR"):
        self.update_status(status)
        self.append_log(str(exception))

    def __str__(self):
        return f"ID: {self.id}, client_file_id: {self.client_file_id}, s3_path: {self.file}"


class ExceptionLog(models.Model):
    exception_type = models.CharField(max_length=255)
    exception_message = models.TextField()
    traceback = models.TextField()
    request_path = models.CharField(max_length=512, blank=True, null=True)
    extra_data = models.JSONField(blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.exception_type} at {self.created_at}"


class MediaItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, blank=True)
    file_type = models.CharField(max_length=10, blank=False, choices=(
        ('jpg', 'jpg'),
        ('jpeg', 'jpeg'),
        ('png', 'png'),
    ))
    file = models.FileField(storage=default_storage, max_length=200)
    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name="media_items"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"ID: {self.id}, file_type: {self.file_type}, file: {self.file}"


class UserFeedback(models.Model):
    HELPFULNESS_CHOICES = [
        ('yes', 'Yes'),
        ('no', 'No'),
        ('somewhat', 'Somewhat'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_phone_number = models.CharField(max_length=100, db_index=True)
    feedback_message_id = models.CharField(max_length=200, db_index=True)  # RM msg ID of the interactive msg sent
    helpfulness = models.CharField(max_length=10, choices=HELPFULNESS_CHOICES)
    response_raw = models.CharField(max_length=50, blank=True, default="")  # button title e.g. "ହଁ"
    language_code = models.CharField(max_length=10, blank=True, default="")
    conversation_id = models.CharField(max_length=200, blank=True, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']


@receiver(post_delete, sender=RAGInputFile)
def delete_file_from_s3(sender, instance, **kwargs):
    if instance.file:
        logging.info(
            f"post_delete signal received for RAGInputFile. ID: {instance.id}, path: {instance.path}"
        )
        instance.file.delete(save=False)
        qdrant = QdrantService.get_client()

        qdrant.delete(
            collection_name=settings.QDRANT.COLLECTION_NAME,
            points_selector=qdrant_models.FilterSelector(
                filter=qdrant_models.Filter(
                    must=[
                        qdrant_models.FieldCondition(
                            key="source",
                            match=qdrant_models.MatchValue(value=str(instance.id)),
                        ),
                        qdrant_models.FieldCondition(
                            key="source_type",
                            match=qdrant_models.MatchValue(value="db_file_id"),
                        ),
                    ]
                )
            ),
        )


@receiver(post_save, sender=Complaint)
def send_janasunani_token_notification(sender, instance, created, **kwargs):
    """Send WhatsApp template message when janasunani_token_number is set/updated."""
    if not instance.janasunani_token_number:
        return

    # Check update_fields to avoid sending on unrelated saves
    update_fields = kwargs.get('update_fields')
    if update_fields is not None and 'janasunani_token_number' not in update_fields:
        return

    # Lazy import to avoid circular import
    from api.helpers.route_mobile_helper import send_template_message

    phone = f"+{instance.user_phone_number}"
    template_name = "jstoken4"
    body = [
        {"text": str(instance.complaint_number)},
        {"text": instance.janasunani_token_number},
    ]
    send_template_message(phone=phone, template_name=template_name, body=body)
