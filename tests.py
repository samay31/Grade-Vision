import pandas as pd
from django.test import SimpleTestCase

from analyzer.services.analytics_engine import analyze_dataset, clean_mark, grade_for_score, normalize_grade_thresholds


class AnalyticsEngineTests(SimpleTestCase):
    def setUp(self):
        self.config = {
            "pass_marks": 40,
            "at_risk_threshold": 40,
            "grade_thresholds": {"O": 80, "A": 75, "B": 70, "C": 60, "D": 50, "E": 40, "F": 0},
        }

    def test_grade_thresholds_follow_result_grading_scheme(self):
        thresholds = normalize_grade_thresholds({"A": 85, "B": 70, "C": 60, "D": 50, "F": 0})
        self.assertEqual(thresholds, {"O": 80, "A": 75, "B": 70, "C": 60, "D": 50, "E": 40, "F": 0})
        self.assertEqual(grade_for_score(82, thresholds), "O")
        self.assertEqual(grade_for_score(76, thresholds), "A")
        self.assertEqual(grade_for_score(71, thresholds), "B")
        self.assertEqual(grade_for_score(62, thresholds), "C")
        self.assertEqual(grade_for_score(52, thresholds), "D")
        self.assertEqual(grade_for_score(42, thresholds), "E")

    def test_clean_mark_extracts_numeric_portion_from_flagged_marks(self):
        self.assertEqual(clean_mark("18F"), 18.0)
        self.assertEqual(clean_mark("42E"), 42.0)
        self.assertEqual(clean_mark("20 *"), 20.0)
        self.assertIsNone(clean_mark("0F"))
        self.assertIsNone(clean_mark("00F"))
        self.assertIsNone(clean_mark("AB"))

    def test_component_wise_rules_drive_pass_fail_and_kt_counts(self):
        df = pd.DataFrame(
            [
                {
                    "Roll No": "1",
                    "Name": "Alice",
                    "Applied Mathematics III": 44,
                    "Data Structure": 90,
                    "Total": 134,
                    "Out Of": 200,
                    "Result": "PASS",
                },
                {
                    "Roll No": "2",
                    "Name": "Bob",
                    "Applied Mathematics III": 70,
                    "Data Structure": 90,
                    "Total": 160,
                    "Out Of": 200,
                    "Result": "PASS",
                },
            ]
        )
        df.attrs["subject_pass_marks"] = {"Applied Mathematics III": 40, "Data Structure": 40}
        df.attrs["subject_max_marks"] = {"Applied Mathematics III": 100, "Data Structure": 100}
        df.attrs["component_pass_marks"] = {
            "Applied Mathematics III": {"ESE": 24, "ISE": 8, "MSE": 8, "TOTAL": 40},
            "Data Structure": {"ESE": 24, "ISE": 8, "MSE": 8, "TOTAL": 40},
        }
        df.attrs["component_max_marks"] = {
            "Applied Mathematics III": {"ESE": 60, "ISE": 20, "MSE": 20, "TOTAL": 100},
            "Data Structure": {"ESE": 60, "ISE": 20, "MSE": 20, "TOTAL": 100},
        }
        df.attrs["component_scores"] = {
            "1": {
                "Applied Mathematics III": {"ESE": 30, "ISE": 6, "MSE": 8, "TOTAL": 44},
                "Data Structure": {"ESE": 50, "ISE": 20, "MSE": 20, "TOTAL": 90},
            },
            "2": {
                "Applied Mathematics III": {"ESE": 50, "ISE": 10, "MSE": 10, "TOTAL": 70},
                "Data Structure": {"ESE": 50, "ISE": 20, "MSE": 20, "TOTAL": 90},
            },
        }

        analysis = analyze_dataset(df, self.config)

        alice = next(student for student in analysis["students"] if student["rollNo"] == "1")
        bob = next(student for student in analysis["students"] if student["rollNo"] == "2")

        self.assertEqual(alice["result"], "Pass")
        self.assertEqual(alice["academicStatus"], "Fail")
        self.assertEqual(alice["failedSubjects"], ["Applied Mathematics III"])
        self.assertEqual(alice["subjectResults"]["Applied Mathematics III"]["failedComponents"], ["ISE", "MSE"])
        self.assertEqual(bob["result"], "Pass")
        self.assertEqual(bob["academicStatus"], "Pass")
        self.assertEqual(analysis["overview"]["officialPassCount"], 2)
        self.assertEqual(analysis["overview"]["officialFailCount"], 0)
        self.assertEqual(analysis["overview"]["studentsWithKtCount"], 1)
        self.assertEqual(analysis["overview"]["clearedAllSubjectsCount"], 1)
        self.assertEqual(analysis["ktAnalysis"]["summary"]["1"], 1)
        self.assertEqual(analysis["ktAnalysis"]["summary"]["0"], 1)

        applied_math_row = next(row for row in analysis["resultAnalysis"] if row["subject"] == "Applied Mathematics III")
        self.assertEqual(applied_math_row["pass"], 1)
        self.assertEqual(applied_math_row["fail"], 1)

        subject_failure_row = next(
            row for row in analysis["subjectWiseFailedStudents"] if row["subject"] == "Applied Mathematics III"
        )
        self.assertEqual(subject_failure_row["failedCount"], 1)

    def test_ise_and_mse_can_clear_subject_by_combined_internal_threshold(self):
        df = pd.DataFrame(
            [
                {
                    "Roll No": "1",
                    "Name": "Alice",
                    "Applied Mathematics III": 50,
                    "Total": 50,
                    "Out Of": 100,
                    "Result": "PASS",
                }
            ]
        )
        df.attrs["subject_pass_marks"] = {"Applied Mathematics III": 40}
        df.attrs["subject_max_marks"] = {"Applied Mathematics III": 100}
        df.attrs["component_pass_marks"] = {
            "Applied Mathematics III": {"ESE": 24, "ISE": 8, "MSE": 8, "TOTAL": 40},
        }
        df.attrs["component_max_marks"] = {
            "Applied Mathematics III": {"ESE": 60, "ISE": 20, "MSE": 20, "TOTAL": 100},
        }
        df.attrs["component_scores"] = {
            "1": {"Applied Mathematics III": {"ESE": 34, "ISE": 6, "MSE": 10, "TOTAL": 50}},
        }

        analysis = analyze_dataset(df, self.config)
        student = analysis["students"][0]

        self.assertEqual(student["result"], "Pass")
        self.assertEqual(student["academicStatus"], "Pass")
        self.assertEqual(student["failedSubjects"], [])
        self.assertEqual(student["subjectResults"]["Applied Mathematics III"]["failedComponents"], [])

    def test_below_combined_internal_threshold_fails_even_if_total_reaches_fifty_percent(self):
        df = pd.DataFrame(
            [
                {
                    "Roll No": "1",
                    "Name": "Alice",
                    "Applied Mathematics III": 50,
                    "Total": 50,
                    "Out Of": 100,
                    "Result": "PASS",
                }
            ]
        )
        df.attrs["subject_pass_marks"] = {"Applied Mathematics III": 40}
        df.attrs["subject_max_marks"] = {"Applied Mathematics III": 100}
        df.attrs["component_pass_marks"] = {
            "Applied Mathematics III": {"ESE": 24, "ISE": 8, "MSE": 8, "TOTAL": 40},
        }
        df.attrs["component_max_marks"] = {
            "Applied Mathematics III": {"ESE": 60, "ISE": 20, "MSE": 20, "TOTAL": 100},
        }
        df.attrs["component_scores"] = {
            "1": {"Applied Mathematics III": {"ESE": 36, "ISE": 6, "MSE": 8, "TOTAL": 50}},
        }

        analysis = analyze_dataset(df, self.config)
        student = analysis["students"][0]

        self.assertEqual(student["result"], "Pass")
        self.assertEqual(student["academicStatus"], "Fail")
        self.assertEqual(student["failedSubjects"], ["Applied Mathematics III"])
        self.assertEqual(student["subjectResults"]["Applied Mathematics III"]["failedComponents"], ["ISE", "MSE"])

    def test_below_combined_internal_threshold_and_below_fifty_percent_total_also_fails(self):
        df = pd.DataFrame(
            [
                {
                    "Roll No": "1",
                    "Name": "Alice",
                    "Applied Mathematics III": 49,
                    "Total": 49,
                    "Out Of": 100,
                    "Result": "PASS",
                }
            ]
        )
        df.attrs["subject_pass_marks"] = {"Applied Mathematics III": 40}
        df.attrs["subject_max_marks"] = {"Applied Mathematics III": 100}
        df.attrs["component_pass_marks"] = {
            "Applied Mathematics III": {"ESE": 24, "ISE": 8, "MSE": 8, "TOTAL": 40},
        }
        df.attrs["component_max_marks"] = {
            "Applied Mathematics III": {"ESE": 60, "ISE": 20, "MSE": 20, "TOTAL": 100},
        }
        df.attrs["component_scores"] = {
            "1": {"Applied Mathematics III": {"ESE": 35, "ISE": 6, "MSE": 8, "TOTAL": 49}},
        }

        analysis = analyze_dataset(df, self.config)
        student = analysis["students"][0]

        self.assertEqual(student["result"], "Pass")
        self.assertEqual(student["academicStatus"], "Fail")
        self.assertEqual(student["failedSubjects"], ["Applied Mathematics III"])
        self.assertEqual(student["subjectResults"]["Applied Mathematics III"]["failedComponents"], ["ISE", "MSE"])

    def test_mse_and_ese_analysis_use_only_their_own_components(self):
        df = pd.DataFrame(
            [
                {
                    "Roll No": "1",
                    "Name": "Alice",
                    "Applied Mathematics III": 44,
                    "Data Structure Lab": 35,
                    "Total": 79,
                    "Out Of": 150,
                    "Result": "FAIL",
                },
                {
                    "Roll No": "2",
                    "Name": "Bob",
                    "Applied Mathematics III": 80,
                    "Data Structure Lab": 42,
                    "Total": 122,
                    "Out Of": 150,
                    "Result": "PASS",
                },
            ]
        )
        df.attrs["subject_pass_marks"] = {"Applied Mathematics III": 40, "Data Structure Lab": 20}
        df.attrs["subject_max_marks"] = {"Applied Mathematics III": 100, "Data Structure Lab": 50}
        df.attrs["component_pass_marks"] = {
            "Applied Mathematics III": {"ESE": 24, "ISE": 8, "MSE": 8, "TOTAL": 40},
            "Data Structure Lab": {"CIAP": 10, "ESEP": 10, "TOTAL": 20},
        }
        df.attrs["component_max_marks"] = {
            "Applied Mathematics III": {"ESE": 60, "ISE": 20, "MSE": 20, "TOTAL": 100},
            "Data Structure Lab": {"CIAP": 25, "ESEP": 25, "TOTAL": 50},
        }
        df.attrs["component_scores"] = {
            "1": {
                "Applied Mathematics III": {"ESE": 30, "ISE": 6, "MSE": 8, "TOTAL": 44},
                "Data Structure Lab": {"CIAP": 25, "ESEP": 10, "TOTAL": 35},
            },
            "2": {
                "Applied Mathematics III": {"ESE": 50, "ISE": 12, "MSE": 18, "TOTAL": 80},
                "Data Structure Lab": {"CIAP": 17, "ESEP": 25, "TOTAL": 42},
            },
        }

        analysis = analyze_dataset(df, self.config)

        mse_row = next(row for row in analysis["mseAnalysis"] if row["subject"] == "Applied Mathematics III")
        self.assertEqual(mse_row["present"], 2)
        self.assertEqual(mse_row["passed"], 1)
        self.assertEqual(mse_row["failed"], 1)
        self.assertEqual(mse_row["average"], 55.0)

        self.assertFalse(any(row["subject"] == "Applied Mathematics III" for row in analysis["eseAnalysis"]))

        self.assertFalse(any(row["subject"] == "Data Structure Lab" for row in analysis["eseAnalysis"]))

        self.assertFalse(any(row["subject"] == "Data Structure Lab" for row in analysis["mseAnalysis"]))

    def test_cgpa_is_not_generated_when_excel_has_no_cgpa_column(self):
        df = pd.DataFrame(
            [
                {
                    "Roll No": "1",
                    "Name": "Alice",
                    "Applied Mathematics III": 70,
                    "Total": 70,
                    "Out Of": 100,
                    "Result": "PASS",
                }
            ]
        )
        df.attrs["subject_pass_marks"] = {"Applied Mathematics III": 40}
        df.attrs["subject_max_marks"] = {"Applied Mathematics III": 100}
        df.attrs["component_pass_marks"] = {
            "Applied Mathematics III": {"ESE": 24, "ISE": 8, "MSE": 8, "TOTAL": 40},
        }
        df.attrs["component_max_marks"] = {
            "Applied Mathematics III": {"ESE": 60, "ISE": 20, "MSE": 20, "TOTAL": 100},
        }
        df.attrs["component_scores"] = {
            "1": {"Applied Mathematics III": {"ESE": 40, "ISE": 12, "MSE": 18, "TOTAL": 70}},
        }

        analysis = analyze_dataset(df, self.config)

        self.assertIsNone(analysis["students"][0]["cgpa"])

    def test_students_with_cgpa_are_treated_as_pass_and_removed_from_fail_and_kt_tables(self):
        df = pd.DataFrame(
            [
                {
                    "Roll No": "1",
                    "Name": "Alice",
                    "CGPA": 8.1,
                    "Applied Mathematics III": 75,
                    "Data Structure": 72,
                    "Total": 147,
                    "Out Of": 200,
                    "Result": "PASS",
                },
                {
                    "Roll No": "2",
                    "Name": "Bob",
                    "Applied Mathematics III": 65,
                    "Data Structure": 68,
                    "Total": 133,
                    "Out Of": 200,
                    "Result": "PASS",
                },
                {
                    "Roll No": "3",
                    "Name": "Cara",
                    "Applied Mathematics III": 25,
                    "Data Structure": 61,
                    "Total": 86,
                    "Out Of": 200,
                    "Result": "FAIL",
                },
            ]
        )
        df.attrs["subject_pass_marks"] = {"Applied Mathematics III": 40, "Data Structure": 40}
        df.attrs["subject_max_marks"] = {"Applied Mathematics III": 100, "Data Structure": 100}
        df.attrs["component_pass_marks"] = {
            "Applied Mathematics III": {"ESE": 24, "ISE": 8, "MSE": 8, "TOTAL": 40},
            "Data Structure": {"ESE": 24, "ISE": 8, "MSE": 8, "TOTAL": 40},
        }
        df.attrs["component_max_marks"] = {
            "Applied Mathematics III": {"ESE": 60, "ISE": 20, "MSE": 20, "TOTAL": 100},
            "Data Structure": {"ESE": 60, "ISE": 20, "MSE": 20, "TOTAL": 100},
        }
        df.attrs["component_scores"] = {
            "1": {
                "Applied Mathematics III": {"ESE": 45, "ISE": 15, "MSE": 15, "TOTAL": 75},
                "Data Structure": {"ESE": 42, "ISE": 15, "MSE": 15, "TOTAL": 72},
            },
            "2": {
                "Applied Mathematics III": {"ESE": 40, "ISE": 12, "MSE": 13, "TOTAL": 65},
                "Data Structure": {"ESE": 42, "ISE": 12, "MSE": 14, "TOTAL": 68},
            },
            "3": {
                "Applied Mathematics III": {"ESE": 15, "ISE": 5, "MSE": 5, "TOTAL": 25},
                "Data Structure": {"ESE": 37, "ISE": 12, "MSE": 12, "TOTAL": 61},
            },
        }

        analysis = analyze_dataset(df, self.config)

        alice = next(student for student in analysis["students"] if student["rollNo"] == "1")
        self.assertEqual(alice["officialResult"], "Pass")
        self.assertEqual(alice["academicStatus"], "Pass")
        self.assertEqual(alice["failedSubjects"], [])
        self.assertFalse(alice["hasKt"])
        self.assertTrue(alice["clearedAllSubjects"])

        self.assertEqual(analysis["overview"]["totalStudents"], 3)
        self.assertEqual(analysis["overview"]["passCount"], 2)
        self.assertEqual(analysis["overview"]["failCount"], 1)
        self.assertAlmostEqual(analysis["overview"]["passPercentage"], 66.67, places=2)
        self.assertAlmostEqual(analysis["overview"]["failPercentage"], 33.33, places=2)

        applied_math_row = next(row for row in analysis["resultAnalysis"] if row["subject"] == "Applied Mathematics III")
        self.assertEqual(applied_math_row["pass"], 2)
        self.assertEqual(applied_math_row["fail"], 1)

        self.assertEqual(analysis["ktAnalysis"]["summary"]["appeared"], 3)
        self.assertEqual(analysis["ktAnalysis"]["summary"]["failed"], 1)
        self.assertEqual(analysis["batchKtTable"][0]["appeared"], 3)
        self.assertEqual(analysis["batchKtTable"][0]["passed"], 2)
        self.assertEqual(analysis["batchKtTable"][0]["failed"], 1)

        self.assertEqual(len(analysis["failedStudentsMaster"]), 1)
        self.assertEqual(analysis["failedStudentsMaster"][0]["rollNo"], "3")
