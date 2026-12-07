from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User, Role, UserRole


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_departmental', 'description', 'created_at')
    list_filter = ('is_departmental',)
    search_fields = ('name', 'description')
    ordering = ('name',)


class UserRoleInline(admin.TabularInline):
    model = UserRole
    extra = 1
    autocomplete_fields = ('role',)
    fields = ('role', 'block', 'gp', 'village')


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'block', 'gp', 'village', 'created_at')
    list_filter = ('role', 'block')
    search_fields = ('user__username', 'role__name', 'block', 'gp', 'village')
    autocomplete_fields = ('user', 'role')
    ordering = ('user__username', 'role__name')


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "username",
                    "password",
                )
            },
        ),
        (
            _("Personal info"),
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "phone_number",
                    "designation",
                )
            },
        ),
        (
            _("Permissions"),
            {
                "fields": (
                    "is_staff",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
    )

    readonly_fields = ("email",)
    inlines = [UserRoleInline]
    list_display = ('username', 'first_name', 'last_name', 'designation', 'is_staff')
    list_filter = ('is_staff', 'user_roles__role')
    search_fields = ('username', 'first_name', 'last_name', 'phone_number', 'designation')
