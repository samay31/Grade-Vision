from rest_framework.decorators import api_view
from rest_framework.response import Response

from .services.excel_converter import convert_excel
from .services.result_analysis import (
    detect_subject_columns,
    calculate_subject_statistics,
    calculate_kt_distribution,
    calculate_result_summary,
    calculate_marks_distribution,
    calculate_atkt_stats,
    calculate_subject_faculty_analysis
)
from .services.pdf_generator import generate_result_pdf


@api_view(['POST'])
def upload_excel(request):

    file = request.FILES.get("file")

    if not file:
        return Response({"error": "No file uploaded"}, status=400)

    # STEP 1
    df = convert_excel(file)

    # STEP 2
    subject_columns = detect_subject_columns(df)

    # STEP 3
    subject_stats = calculate_subject_statistics(df, subject_columns)
    kt_distribution = calculate_kt_distribution(df, subject_columns)
    result_summary = calculate_result_summary(df, subject_columns)
    marks_distribution = calculate_marks_distribution(df, subject_columns)
    atkt_stats = calculate_atkt_stats(df, subject_columns)
    faculty_analysis = calculate_subject_faculty_analysis(df, subject_columns)

    # STEP 4
    analysis_data = {
        "result_summary": result_summary,
        "kt_distribution": kt_distribution,
        "subject_statistics": subject_stats,
        "marks_distribution": marks_distribution,
        "atkt_stats": atkt_stats,
        "faculty_analysis": faculty_analysis
    }

    # STEP 5
    pdf_path = generate_result_pdf(analysis_data)

    # ✅ IMPORTANT FIX — RETURN FULL DATA
    return Response({
        "pdf": pdf_path,
        **analysis_data
    })