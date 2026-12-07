from django.db import migrations


def add_stat_viewer_role(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    UserRole = apps.get_model('accounts', 'UserRole')

    # Create stat_viewer role
    stat_viewer_role, created = Role.objects.get_or_create(
        name='stat_viewer',
        defaults={
            'description': 'Can view statistics and analytics',
            'is_departmental': False,
        }
    )

    # Assign to all users with admin role
    admin_role = Role.objects.get(name='admin')
    admin_user_roles = UserRole.objects.filter(role=admin_role)
    for admin_ur in admin_user_roles:
        UserRole.objects.get_or_create(
            user=admin_ur.user,
            role=stat_viewer_role,
            defaults={'block': None, 'gp': None, 'village': None}
        )


def reverse_add_stat_viewer_role(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    Role.objects.filter(name='stat_viewer').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0003_populate_roles'),
    ]

    operations = [
        migrations.RunPython(add_stat_viewer_role, reverse_add_stat_viewer_role),
    ]
