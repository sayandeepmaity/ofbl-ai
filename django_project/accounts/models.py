from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.Model):
    """
    Role model for defining user roles.
    Roles can be departmental (matching department names in Complaint) or special roles.
    Special roles: wordcloud_viewer, ai_chat_viewer, user_management, admin
    """
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True, default="")
    is_departmental = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class User(AbstractUser):
    phone_number = models.CharField(max_length=15, blank=True, default="")
    designation = models.CharField(max_length=100, default="")

    def get_roles_with_localities(self):
        """
        Returns a list of roles with their associated localities for API response.
        Format: [
            {
                "id": role_id,
                "name": "RTO",
                "is_departmental": True,
                "localities": [
                    {"id": user_role_id, "block": "Bhawanipatna", "gp": null, "village": null}
                ]
            }
        ]
        """
        roles_dict = {}
        for user_role in self.user_roles.select_related('role').all():
            role = user_role.role
            if role.id not in roles_dict:
                roles_dict[role.id] = {
                    "id": role.id,
                    "name": role.name,
                    "is_departmental": role.is_departmental,
                    "localities": []
                }
            roles_dict[role.id]["localities"].append({
                "id": user_role.id,
                "block": user_role.block,
                "gp": user_role.gp,
                "village": user_role.village,
            })
        return list(roles_dict.values())

    def has_role(self, role_name):
        """Check if user has a specific role by name."""
        return self.user_roles.filter(role__name=role_name).exists()

    def is_admin(self):
        """Check if user has admin role."""
        return self.has_role('admin')

    def can_manage_users(self):
        """Check if user can manage users (has admin or user_management role)."""
        return self.user_roles.filter(role__name__in=['admin', 'user_management']).exists()

    def can_view_wordcloud(self):
        """Check if user can view wordcloud."""
        return self.user_roles.filter(role__name__in=['admin', 'wordcloud_viewer']).exists()

    def can_view_ai_chat(self):
        """Check if user can view AI chat."""
        return self.user_roles.filter(role__name__in=['admin', 'ai_chat_viewer']).exists()

    def can_view_statistics(self):
        """Check if user can view statistics."""
        return self.user_roles.filter(role__name__in=['admin', 'stat_viewer']).exists()


class UserRole(models.Model):
    """
    Junction table linking users to roles with optional locality scope.
    - No locality: User has access to all complaints for this department
    - Block only: User has access to department complaints in that block
    - Block + GP: User has access to department complaints in that GP
    - Block + GP + Village: User has access to department complaints only in that village
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_roles')
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='user_roles')
    block = models.CharField(max_length=200, null=True, blank=True)
    gp = models.CharField(max_length=200, null=True, blank=True)
    village = models.CharField(max_length=200, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['user', 'role', 'block', 'gp', 'village']
        ordering = ['role__name', 'block', 'gp', 'village']

    def __str__(self):
        locality = ""
        if self.block:
            locality = f" ({self.block}"
            if self.gp:
                locality += f" > {self.gp}"
                if self.village:
                    locality += f" > {self.village}"
            locality += ")"
        return f"{self.user.username} - {self.role.name}{locality}"
