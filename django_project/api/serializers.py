from rest_framework import serializers
from django.contrib.auth import get_user_model
from accounts.models import Role, UserRole
from .models import Complaint, MediaItem, ComplaintAuditLog

User = get_user_model()


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ['id', 'name', 'description', 'is_departmental', 'created_at']
        read_only_fields = ['created_at']


class UserRoleSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source='role.name', read_only=True)
    is_departmental = serializers.BooleanField(source='role.is_departmental', read_only=True)

    class Meta:
        model = UserRole
        fields = ['id', 'user', 'role', 'role_name', 'is_departmental', 'block', 'gp', 'village', 'created_at']
        read_only_fields = ['created_at']


class UserRoleCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserRole
        fields = ['id', 'user', 'role', 'block', 'gp', 'village']

    def validate(self, data):
        # Validate locality hierarchy
        if data.get('village') and not data.get('gp'):
            raise serializers.ValidationError("Village requires GP to be set")
        if data.get('gp') and not data.get('block'):
            raise serializers.ValidationError("GP requires block to be set")
        return data


class UserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'phone_number', 'designation', 'is_active', 'roles']
        read_only_fields = ['id', 'roles']

    def get_roles(self, obj):
        return obj.get_roles_with_localities()


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'phone_number', 'designation', 'password']
        read_only_fields = ['id']

    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User.objects.create(**validated_data)
        user.set_password(password)
        user.save()
        return user


class UserUpdateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6, required=False)

    class Meta:
        model = User
        fields = ['email', 'first_name', 'last_name', 'phone_number', 'designation', 'is_active', 'password']

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class MediaItemSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = MediaItem
        fields = ['id', 'name', 'file_type', 'url', 'created_at']

    def get_url(self, obj):
        if obj.file:
            return obj.file.url
        return None


class ComplaintListSerializer(serializers.ModelSerializer):
    status_updated_by_name = serializers.CharField(source='status_updated_by.get_full_name', read_only=True, default=None)
    media_items = MediaItemSerializer(many=True, read_only=True)

    class Meta:
        model = Complaint
        fields = [
            'id', 'complaint_number', 'name', 'user_phone_number',
            'user_block', 'user_gp', 'user_village', 'department',
            'status', 'created_at', 'status_updated_at', 'status_updated_by_name',
            'complaint_message', 'janasunani_token_number', 'media_items'
        ]


class ComplaintDetailSerializer(serializers.ModelSerializer):
    media_items = MediaItemSerializer(many=True, read_only=True)
    status_updated_by_name = serializers.CharField(source='status_updated_by.get_full_name', read_only=True, default=None)

    class Meta:
        model = Complaint
        fields = [
            'id', 'complaint_number', 'name', 'user_phone_number',
            'user_address', 'user_locality', 'user_block', 'user_gp', 'user_village',
            'complaint_message', 'department',
            'status', 'notes', 'janasunani_token_number', 'created_at',
            'status_updated_at', 'status_updated_by_name',
            'media_items'
        ]


class ComplaintStatusUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = ['status', 'janasunani_token_number']
        extra_kwargs = {
            'janasunani_token_number': {'required': False}
        }

    def validate_status(self, value):
        valid_statuses = [choice[0] for choice in Complaint.STATUS_CHOICES]
        if value not in valid_statuses:
            raise serializers.ValidationError(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")
        return value

    def validate(self, data):
        if data.get('status') == 'moved_to_janasunani':
            token = data.get('janasunani_token_number', '').strip()
            # Also check the instance's existing token
            if self.instance:
                existing_token = self.instance.janasunani_token_number or ''
            else:
                existing_token = ''
            if not token and not existing_token:
                raise serializers.ValidationError({
                    'janasunani_token_number': 'Token number is required when moving to Janasunani'
                })
        return data


class ComplaintJanasunaniTokenUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = ['janasunani_token_number']

    def validate_janasunani_token_number(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("Token number cannot be empty")
        return value.strip()


class ComplaintNotesUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = ['notes']


class ComplaintDepartmentUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = ['department']


class ComplaintAuditLogSerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source='changed_by.get_full_name', read_only=True)

    class Meta:
        model = ComplaintAuditLog
        fields = ['id', 'field_name', 'old_value', 'new_value', 'changed_by_name', 'changed_at']


class LoginResponseSerializer(serializers.Serializer):
    refresh = serializers.CharField()
    access = serializers.CharField()
    user = serializers.SerializerMethodField()

    def get_user(self, obj):
        user = obj['user']
        return {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'name': user.get_full_name() or user.username,
            'roles': user.get_roles_with_localities(),
        }


class ForgotPasswordConfigSerializer(serializers.Serializer):
    email = serializers.EmailField()
    phone = serializers.CharField(allow_blank=True)
    message = serializers.CharField()
