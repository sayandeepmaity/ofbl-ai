from django.urls import path

from .views import *

urlpatterns = [
    # WhatsApp webhooks
    path("whatsapp/webhook/", twilio_whatsapp_webhook),
    path("route_mobile/whatsapp/webhook/", route_mobile_whatsapp_webhook, name="route_mobile_whatsapp_webhook"),

    # General
    path("ping/", PingView.as_view(), name="ping"),
    path("system-health/", SystemHealthView.as_view(), name="system-health"),
    path("s/<str:code>", open_short_url, name="open_short_url"),

    # Authentication
    path("login/", LoginView.as_view(), name="login"),
    path("auth/forgot-password-config/", ForgotPasswordConfigView.as_view(), name="forgot-password-config"),

    # User profile
    path("users/me/", UserProfileView.as_view(), name="user-profile"),

    # Complaints
    path("complaints/", ComplaintListView.as_view(), name="complaint-list"),
    path("complaints/export/", ComplaintExportView.as_view(), name="export-complaints"),
    path("complaints/<uuid:pk>/", ComplaintDetailView.as_view(), name="complaint-detail"),
    path("complaints/<uuid:pk>/status/", ComplaintStatusUpdateView.as_view(), name="complaint-status-update"),
    path("complaints/<uuid:pk>/notes/", ComplaintNotesUpdateView.as_view(), name="complaint-notes-update"),
    path("complaints/<uuid:pk>/department/", ComplaintDepartmentUpdateView.as_view(), name="complaint-department-update"),
    path("complaints/<uuid:pk>/janasunani-token/", ComplaintJanasunaniTokenUpdateView.as_view(), name="complaint-janasunani-token-update"),

    # Localities & Departments
    path("localities/", LocalitiesView.as_view(), name="localities"),
    path("departments/", DepartmentListView.as_view(), name="department-list"),

    # User management (admin)
    path("users/", UserListView.as_view(), name="user-list"),
    path("users/<int:pk>/", UserDetailView.as_view(), name="user-detail"),
    path("users/<int:pk>/copy-roles-from/<int:source_id>/", CopyRolesView.as_view(), name="copy-roles"),

    # Roles
    path("roles/", RoleListView.as_view(), name="role-list"),

    # User roles
    path("user-roles/", UserRoleListView.as_view(), name="user-role-list"),
    path("user-roles/<int:pk>/", UserRoleDetailView.as_view(), name="user-role-detail"),

    # Analytics
    path("wordcloud/", WordCloudView.as_view(), name="wordcloud"),
    path("statistics/", StatisticsView.as_view(), name="statistics"),
    path("user-message-summary/", UserMessageSummaryView.as_view(), name="user-message-summary"),
]
