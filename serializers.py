from django.contrib.auth.models import User
from rest_framework import serializers

from .models import UploadedDataset, UserPreference


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=6)

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Email is already registered.")
        return value

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Username is already taken.")
        return value


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name"]


class UserPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPreference
        fields = [
            "dark_mode",
            "pass_marks",
            "at_risk_threshold",
            "grade_thresholds",
            "college_name",
            "faculty_name",
        ]


class UploadedDatasetListSerializer(serializers.ModelSerializer):
    report_url = serializers.SerializerMethodField()
    summary = serializers.SerializerMethodField()

    class Meta:
        model = UploadedDataset
        fields = [
            "id",
            "title",
            "original_file_name",
            "uploaded_at",
            "updated_at",
            "insights",
            "summary",
            "report_url",
        ]

    def get_report_url(self, obj):
        request = self.context.get("request")
        if not obj.report_file:
            return None
        url = obj.report_file.url
        return request.build_absolute_uri(url) if request else url

    def get_summary(self, obj):
        return obj.analytics.get("overview", {})


class UploadedDatasetDetailSerializer(serializers.ModelSerializer):
    report_url = serializers.SerializerMethodField()

    class Meta:
        model = UploadedDataset
        fields = [
            "id",
            "title",
            "original_file_name",
            "column_mapping",
            "preview_rows",
            "analytics",
            "insights",
            "uploaded_at",
            "updated_at",
            "report_url",
        ]

    def get_report_url(self, obj):
        request = self.context.get("request")
        if not obj.report_file:
            return None
        url = obj.report_file.url
        return request.build_absolute_uri(url) if request else url
