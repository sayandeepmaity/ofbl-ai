from rest_framework import permissions
from django.db.models import Q
from .models import Complaint


class IsAdmin(permissions.BasePermission):
    """Permission class for admin-only access."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_admin()


class CanManageUsers(permissions.BasePermission):
    """Permission class for user management access (admin or user_management role)."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.can_manage_users()


class CanViewWordCloud(permissions.BasePermission):
    """Permission class for wordcloud access."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.can_view_wordcloud()


class CanViewAIChat(permissions.BasePermission):
    """Permission class for AI chat access."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.can_view_ai_chat()


class CanViewStatistics(permissions.BasePermission):
    """Permission class for statistics access."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.can_view_statistics()


def get_complaint_filter_for_user(user):
    """
    Build a Q filter object for complaints based on user's roles.

    Permission logic:
    1. Admin users → Access all complaints
    2. Department role without locality → Access all complaints for that department
    3. Department role with block only → Access department complaints in that block
    4. Department role with block + gp → Access department complaints in that GP
    5. Department role with block + gp + village → Access department complaints in that village
    6. Multiple roles → Union of all accessible complaints
    """
    if user.is_admin():
        return Q()  # Empty Q means no filter (all complaints)

    # Get all user roles
    user_roles = user.user_roles.select_related('role').all()

    if not user_roles.exists():
        # User has no roles, deny access to all complaints
        return Q(pk__isnull=True)  # This will match nothing

    q_filter = Q()
    has_any_departmental_role = False

    for user_role in user_roles:
        role = user_role.role

        # Only departmental roles provide complaint access
        if not role.is_departmental:
            continue

        has_any_departmental_role = True
        department_filter = Q(department=role.name)

        # Apply locality restrictions
        if user_role.block:
            locality_filter = Q(user_block=user_role.block)
            if user_role.gp:
                locality_filter &= Q(user_gp=user_role.gp)
                if user_role.village:
                    locality_filter &= Q(user_village=user_role.village)
            # Combine department and locality filters
            q_filter |= (department_filter & locality_filter)
        else:
            # No locality restriction - access all complaints for this department
            q_filter |= department_filter

    if not has_any_departmental_role:
        # User has roles but none are departmental - deny access
        return Q(pk__isnull=True)

    return q_filter


def get_accessible_complaints(user, extra_filters=None):
    """
    Return a queryset of complaints the user can access.

    Args:
        user: The user making the request
        extra_filters: Optional dict of additional filters (status, etc.)

    Returns:
        QuerySet of accessible Complaint objects
    """
    base_filter = get_complaint_filter_for_user(user)
    queryset = Complaint.objects.filter(base_filter)

    if extra_filters:
        queryset = queryset.filter(**extra_filters)

    return queryset.order_by('-created_at')


def can_user_access_complaint(user, complaint):
    """
    Check if a user can access a specific complaint.

    Args:
        user: The user making the request
        complaint: The Complaint object to check

    Returns:
        Boolean indicating access permission
    """
    if user.is_admin():
        return True

    user_roles = user.user_roles.select_related('role').filter(role__is_departmental=True)

    for user_role in user_roles:
        role = user_role.role

        # Check department match
        if complaint.department != role.name:
            continue

        # Check locality restrictions
        if not user_role.block:
            # No locality restriction - can access all complaints for this department
            return True

        if complaint.user_block != user_role.block:
            continue

        if not user_role.gp:
            # Only block restriction - matches any GP/village in this block
            return True

        if complaint.user_gp != user_role.gp:
            continue

        if not user_role.village:
            # Block + GP restriction - matches any village in this GP
            return True

        if complaint.user_village == user_role.village:
            return True

    return False


def get_accessible_departments(user):
    """
    Get list of department names the user can access.

    Returns:
        List of department names or None if user has admin access (all departments)
    """
    if user.is_admin():
        return None  # None means all departments

    departments = set()
    for user_role in user.user_roles.select_related('role').filter(role__is_departmental=True):
        departments.add(user_role.role.name)

    return list(departments)


def get_accessible_localities(user):
    """
    Get list of localities the user can access per department.

    Returns:
        Dict mapping department names to list of locality restrictions
        Example: {
            "RTO": [{"block": "Bhawanipatna", "gp": None, "village": None}],
            "Police": []  # Empty list means all localities
        }
    """
    if user.is_admin():
        return None  # None means all localities

    localities = {}
    for user_role in user.user_roles.select_related('role').filter(role__is_departmental=True):
        dept = user_role.role.name
        if dept not in localities:
            localities[dept] = []

        if user_role.block:
            localities[dept].append({
                'block': user_role.block,
                'gp': user_role.gp,
                'village': user_role.village,
            })
        else:
            # No locality restriction for this role assignment
            # Empty list indicates full access to department's complaints
            localities[dept] = []

    return localities


class CanAccessComplaint(permissions.BasePermission):
    """Permission class to check if user can access a specific complaint."""

    def has_object_permission(self, request, view, obj):
        return can_user_access_complaint(request.user, obj)
