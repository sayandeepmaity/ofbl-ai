from django.contrib import admin

from .models import Complaint, RAGInputFile, ExceptionLog, MediaItem, ComplaintAuditLog, UserFeedback


class MediaInline(admin.TabularInline):
    model = MediaItem
    extra = 1


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ("id", 'complaint_number', "name", "user_phone_number", "department", "created_at")
    search_fields = ("name", 'complaint_number', "user_phone_number", "department", "complaint_message")
    inlines = [MediaInline]
    list_filter = ("department",)
    ordering = ("-created_at",)


@admin.register(RAGInputFile)
class RAGInputFileAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "file", "status", "client_file_id", "created_at")
    search_fields = ("id", "name", "path", "status", "client_file_id")
    list_filter = ("status",)
    ordering = ("-created_at",)


@admin.register(ExceptionLog)
class ExceptionLogAdmin(admin.ModelAdmin):
    list_display = ("id", "exception_type", "exception_message", "created_at")
    search_fields = ("id", "exception_type", "exception_message", "traceback", "extra_data")
    list_filter = ("exception_type",)
    ordering = ("-created_at",)


@admin.register(ComplaintAuditLog)
class ComplaintAuditLogAdmin(admin.ModelAdmin):
    list_display = ("id", "complaint", "field_name", "old_value", "new_value", "changed_by", "changed_at")
    search_fields = ("complaint__complaint_number", "field_name", "old_value", "new_value")
    list_filter = ("field_name", "changed_at")
    readonly_fields = ("id", "complaint", "field_name", "old_value", "new_value", "changed_by", "changed_at")
    ordering = ("-changed_at",)

    def has_add_permission(self, request):
        # Audit logs should not be manually created
        return False

    def has_delete_permission(self, request, obj=None):
        # Audit logs should not be deleted through admin
        return False


@admin.register(UserFeedback)
class UserFeedbackAdmin(admin.ModelAdmin):
    list_display = ['user_phone_number', 'helpfulness', 'response_raw', 'language_code', 'created_at']
    list_filter = ['helpfulness', 'language_code', 'created_at']
    search_fields = ['user_phone_number', 'feedback_message_id']
    readonly_fields = ['id', 'created_at']
    ordering = ['-created_at']
