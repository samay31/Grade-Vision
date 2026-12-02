from django.contrib import admin

from .models import ExcelFile, UploadedDataset, UserPreference


@admin.register(ExcelFile)
class ExcelFileAdmin(admin.ModelAdmin):
    list_display = ("id", "file", "uploaded_at")


@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "dark_mode", "pass_marks", "at_risk_threshold", "updated_at")
    search_fields = ("user__username", "user__email")


@admin.register(UploadedDataset)
class UploadedDatasetAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user", "original_file_name", "uploaded_at")
    search_fields = ("title", "user__username", "user__email", "original_file_name")
    list_filter = ("uploaded_at",)
