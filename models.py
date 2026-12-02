from django.conf import settings
from django.db import models


def default_grade_thresholds():
    return {
        "O": 80,
        "A": 75,
        "B": 70,
        "C": 60,
        "D": 50,
        "E": 40,
        "F": 0,
    }


class ExcelFile(models.Model):
    file = models.FileField(upload_to="uploads/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file.name


class UserPreference(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="preferences",
    )
    dark_mode = models.BooleanField(default=False)
    pass_marks = models.PositiveIntegerField(default=40)
    at_risk_threshold = models.PositiveIntegerField(default=40)
    grade_thresholds = models.JSONField(default=default_grade_thresholds)
    college_name = models.CharField(max_length=255, default="Grade Vision")
    faculty_name = models.CharField(max_length=255, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Preferences for {self.user.username}"


class UploadedDataset(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="datasets",
    )
    title = models.CharField(max_length=255)
    original_file_name = models.CharField(max_length=255)
    data_file = models.FileField(upload_to="uploads/")
    report_file = models.FileField(upload_to="reports/", blank=True, null=True)
    column_mapping = models.JSONField(default=dict)
    preview_rows = models.JSONField(default=list)
    analytics = models.JSONField(default=dict)
    insights = models.JSONField(default=list)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.title} ({self.original_file_name})"
