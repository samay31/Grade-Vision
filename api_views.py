from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.files.base import File
from django.http import FileResponse
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import UploadedDataset, UserPreference
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    UploadedDatasetDetailSerializer,
    UploadedDatasetListSerializer,
    UserPreferenceSerializer,
    UserSerializer,
)
from .services.analytics_engine import (
    analyze_dataset,
    build_preview_rows,
    clean_dataframe,
    compare_analytics,
    read_spreadsheet,
    resolve_columns,
)
from .services.auth import create_jwt, decode_jwt
from .services.report_builder_v2 import generate_result_pdf
from .services.syllabus_parser import extract_syllabus_names_from_text, extract_text_from_uploaded_file


def get_or_create_preferences(user):
    preferences, _ = UserPreference.objects.get_or_create(user=user)
    return preferences


def get_authenticated_user(request):
    auth_header = request.headers.get("Authorization", "")
    token = None
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1]
    elif request.query_params.get("token"):
        token = request.query_params.get("token")

    if not token:
        return None

    payload = decode_jwt(token)
    if not payload:
        return None

    try:
        return User.objects.get(id=payload["sub"])
    except User.DoesNotExist:
        return None


def require_user(request):
    user = get_authenticated_user(request)
    if not user:
        return None, Response({"detail": "Authentication required."}, status=401)
    return user, None


def dataset_payload(dataset, request):
    serialized = UploadedDatasetDetailSerializer(dataset, context={"request": request}).data
    serialized["analytics"]["insights"] = dataset.insights
    return serialized


@api_view(["POST"])
def register_view(request):
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = User.objects.create_user(
        username=serializer.validated_data["username"],
        email=serializer.validated_data["email"],
        password=serializer.validated_data["password"],
    )
    preferences = get_or_create_preferences(user)

    return Response(
        {
            "token": create_jwt(user),
            "user": UserSerializer(user).data,
            "preferences": UserPreferenceSerializer(preferences).data,
        },
        status=201,
    )


@api_view(["POST"])
def login_view(request):
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    try:
        user_record = User.objects.get(email__iexact=serializer.validated_data["email"])
    except User.DoesNotExist:
        return Response({"detail": "Invalid email or password."}, status=400)

    user = authenticate(username=user_record.username, password=serializer.validated_data["password"])
    if not user:
        return Response({"detail": "Invalid email or password."}, status=400)

    preferences = get_or_create_preferences(user)
    return Response(
        {
            "token": create_jwt(user),
            "user": UserSerializer(user).data,
            "preferences": UserPreferenceSerializer(preferences).data,
        }
    )


@api_view(["GET"])
def profile_view(request):
    user, error = require_user(request)
    if error:
        return error

    preferences = get_or_create_preferences(user)
    return Response(
        {
            "user": UserSerializer(user).data,
            "preferences": UserPreferenceSerializer(preferences).data,
        }
    )


@api_view(["GET", "PUT"])
def preferences_view(request):
    user, error = require_user(request)
    if error:
        return error

    preferences = get_or_create_preferences(user)

    if request.method == "GET":
        return Response(UserPreferenceSerializer(preferences).data)

    serializer = UserPreferenceSerializer(preferences, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(["POST"])
def preview_dataset_view(request):
    user, error = require_user(request)
    if error:
        return error

    uploaded_file = request.FILES.get("file")
    if not uploaded_file:
        return Response({"detail": "Please attach a .csv or .xlsx file."}, status=400)

    try:
        dataframe = clean_dataframe(read_spreadsheet(uploaded_file))
        column_mapping, subject_columns = resolve_columns(dataframe)
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)

    return Response(
        {
            "columnMapping": {
                "required": column_mapping,
                "subjects": [str(subject).strip() for subject in subject_columns],
            },
            "previewRows": build_preview_rows(dataframe),
            "totalRows": len(dataframe),
        }
    )


@api_view(["POST"])
def extract_syllabus_view(request):
    user, error = require_user(request)
    if error:
        return error

    raw_text = request.data.get("text", "")
    uploaded_file = request.FILES.get("file")

    if uploaded_file:
        try:
            raw_text = extract_text_from_uploaded_file(uploaded_file)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)

    if not raw_text or not str(raw_text).strip():
        return Response({"detail": "Provide syllabus text or upload a supported syllabus file."}, status=400)

    names = extract_syllabus_names_from_text(raw_text)
    if not names:
        return Response(
            {
                "detail": "No syllabus subjects could be extracted. Try a text-based PDF or paste the syllabus lines manually."
            },
            status=400,
        )

    return Response({"subjects": names, "rawText": raw_text})


@api_view(["POST"])
def upload_dataset_view(request):
    user, error = require_user(request)
    if error:
        return error

    uploaded_file = request.FILES.get("file")
    if not uploaded_file:
        return Response({"detail": "Please attach a .csv or .xlsx file."}, status=400)

    preferences = get_or_create_preferences(user)

    try:
        dataframe = read_spreadsheet(uploaded_file)
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)

    previous_dataset = user.datasets.first()
    previous_analysis = previous_dataset.analytics if previous_dataset else None

    config = {
        "pass_marks": preferences.pass_marks,
        "at_risk_threshold": preferences.at_risk_threshold,
        "grade_thresholds": preferences.grade_thresholds,
        "subject_aliases": request.data.getlist("subject_aliases"),
        "faculty_aliases": request.data.getlist("faculty_aliases"),
    }

    try:
        analytics = analyze_dataset(dataframe, config, previous_analysis=previous_analysis)
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)

    title = request.data.get("title") or uploaded_file.name.rsplit(".", 1)[0]
    preview_rows = build_preview_rows(dataframe)

    dataset = UploadedDataset.objects.create(
        user=user,
        title=title,
        original_file_name=uploaded_file.name,
        data_file=uploaded_file,
        column_mapping=analytics["columnMapping"],
        preview_rows=preview_rows,
        analytics=analytics,
        insights=analytics["insights"],
    )

    pdf_path = generate_result_pdf(dataset, preferences)
    with open(pdf_path, "rb") as report_stream:
        dataset.report_file.save(f"dataset_{dataset.id}_report.pdf", File(report_stream), save=False)
    dataset.save()

    return Response(dataset_payload(dataset, request), status=201)


@api_view(["GET"])
def dataset_history_view(request):
    user, error = require_user(request)
    if error:
        return error

    serializer = UploadedDatasetListSerializer(user.datasets.all(), many=True, context={"request": request})
    return Response(serializer.data)


@api_view(["GET"])
def dataset_detail_view(request, dataset_id):
    user, error = require_user(request)
    if error:
        return error

    try:
        dataset = user.datasets.get(id=dataset_id)
    except UploadedDataset.DoesNotExist:
        return Response({"detail": "Dataset not found."}, status=404)

    return Response(dataset_payload(dataset, request))


@api_view(["GET"])
def dataset_report_view(request, dataset_id):
    user, error = require_user(request)
    if error:
        return error

    try:
        dataset = user.datasets.get(id=dataset_id)
    except UploadedDataset.DoesNotExist:
        return Response({"detail": "Dataset not found."}, status=404)

    if not dataset.report_file:
        return Response({"detail": "Report has not been generated yet."}, status=404)

    return FileResponse(dataset.report_file.open("rb"), as_attachment=True, filename=f"{dataset.title}.pdf")


@api_view(["GET"])
def dataset_compare_view(request):
    user, error = require_user(request)
    if error:
        return error

    first_id = request.query_params.get("first")
    second_id = request.query_params.get("second")

    if not first_id or not second_id:
        return Response({"detail": "Both comparison dataset ids are required."}, status=400)

    try:
        first_dataset = user.datasets.get(id=first_id)
        second_dataset = user.datasets.get(id=second_id)
    except UploadedDataset.DoesNotExist:
        return Response({"detail": "One or both datasets were not found."}, status=404)

    comparison = compare_analytics(first_dataset.analytics, second_dataset.analytics)
    return Response(
        {
            "firstDataset": {"id": first_dataset.id, "title": first_dataset.title},
            "secondDataset": {"id": second_dataset.id, "title": second_dataset.title},
            "comparison": comparison,
        }
    )
