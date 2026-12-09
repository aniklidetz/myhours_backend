"""
Comprehensive tests for biometrics/views/attendance_views.py (T7)
and end-to-end integration test against real MongoDB with Fernet encryption (T5 + T7).
"""

import base64
import os
from datetime import timedelta
from io import BytesIO
from unittest.mock import MagicMock, patch

import numpy as np
from cryptography.fernet import Fernet
from PIL import Image
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from rest_framework import status
from rest_framework.test import APIRequestFactory, APITestCase, force_authenticate

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from biometrics.models import (
    BiometricAttempt,
    BiometricLog,
    BiometricProfile,
    FaceQualityCheck,
)
from biometrics.services.enhanced_biometric_service import (
    CriticalBiometricError,
    EnhancedBiometricService,
)
from biometrics.services.mongodb_repository import MongoBiometricRepository
from biometrics.views.attendance_views import check_work_status
from users.models import Employee
from worktime.models import WorkLog


def build_png_data_uri(size: int = 64) -> str:
    """Create a valid PNG data URI (>100 bytes) accepted by FaceRecognitionSerializer."""
    rng = np.random.default_rng(42)
    pixels = rng.integers(0, 255, (size, size, 3), dtype=np.uint8)
    buf = BytesIO()
    Image.fromarray(pixels, mode="RGB").save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


@override_settings(ENABLE_BIOMETRIC_MOCK=False)
class BiometricCheckInViewsTest(APITestCase):
    """Unit/API tests for POST /api/v1/biometrics/check-in/"""

    @classmethod
    def setUpTestData(cls):
        cls.valid_image = build_png_data_uri()

    def setUp(self):
        self.user = User.objects.create_user(
            username="emp_in", email="emp_in@test.com", password="password123"
        )
        self.employee = Employee.objects.create(
            user=self.user,
            first_name="Dana",
            last_name="Levi",
            email="emp_in@test.com",
            employment_type="full_time",
            role="employee",
            is_active=True,
        )
        self.other_user = User.objects.create_user(
            username="other_in", email="other_in@test.com", password="password123"
        )
        self.other_employee = Employee.objects.create(
            user=self.other_user,
            first_name="Avi",
            last_name="Cohen",
            email="other_in@test.com",
            employment_type="full_time",
            role="employee",
            is_active=True,
        )
        self.client.force_authenticate(user=self.user)
        self.url = reverse("biometrics:face-check-in")

    @patch("biometrics.views.face_processor")
    @patch("biometrics.views.mongo_biometric_repository")
    def test_check_in_success_creates_worklog_quality_and_resets_attempts(
        self, mock_repo, mock_processor
    ):
        attempt = BiometricAttempt.objects.create(
            ip_address="127.0.0.1", attempts_count=3, blocked_until=None
        )
        mock_repo.get_all_active_embeddings.return_value = [
            (self.employee.id, [{"vector": [0.1] * 128}])
        ]
        mock_processor.find_matching_employee.return_value = {
            "success": True,
            "employee_id": self.employee.id,
            "confidence": 0.94,
            "processing_time_ms": 48,
            "quality_check": {"brightness": 0.72, "blur_score": 0.88},
            "face_size_ratio": 0.31,
            "has_eyes": True,
        }

        resp = self.client.post(
            self.url,
            {"image": self.valid_image, "location": "Tel Aviv Office"},
            format="json",
        )

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["employee_id"], self.employee.id)
        self.assertEqual(resp.data["location"], "Tel Aviv Office")

        wl = WorkLog.objects.get(id=resp.data["worklog_id"])
        self.assertIsNone(wl.check_out)
        self.assertEqual(wl.location_check_in, "Tel Aviv Office")

        log = BiometricLog.objects.get(employee=self.employee, action="check_in")
        self.assertTrue(log.success)
        qc = FaceQualityCheck.objects.get(biometric_log=log)
        self.assertTrue(qc.eye_visibility)
        self.assertAlmostEqual(qc.brightness_score, 0.72)

        attempt.refresh_from_db()
        self.assertEqual(attempt.attempts_count, 0)

    @patch("biometrics.views.face_processor")
    @patch("biometrics.views.mongo_biometric_repository")
    def test_check_in_already_checked_in_returns_400(self, mock_repo, mock_processor):
        WorkLog.objects.create(
            employee=self.employee,
            check_in=timezone.now() - timedelta(hours=1),
            location_check_in="HQ",
        )
        mock_repo.get_all_active_embeddings.return_value = [
            (self.employee.id, [{"vector": [0.1] * 128}])
        ]
        mock_processor.find_matching_employee.return_value = {
            "success": True,
            "employee_id": self.employee.id,
            "confidence": 0.91,
            "processing_time_ms": 30,
        }

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertEqual(resp.data["error"], "Already checked in")
        self.assertEqual(WorkLog.objects.filter(employee=self.employee).count(), 1)

    @patch("biometrics.views.mongo_biometric_repository")
    def test_check_in_no_registered_faces_returns_400(self, mock_repo):
        mock_repo.get_all_active_embeddings.return_value = []

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.data["error"], "No registered faces in the system")

    @patch("biometrics.views.face_processor")
    @patch("biometrics.views.mongo_biometric_repository")
    def test_check_in_face_not_recognized_returns_400_and_logs_attempt(
        self, mock_repo, mock_processor
    ):
        mock_repo.get_all_active_embeddings.return_value = [
            (self.employee.id, [{"vector": [0.1] * 128}])
        ]
        mock_processor.find_matching_employee.return_value = {
            "success": False,
            "processing_time_ms": 55,
        }

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("no matching employee", resp.data["error"])
        self.assertTrue(
            BiometricLog.objects.filter(action="check_in", success=False).exists()
        )

    @patch("biometrics.views.face_processor")
    @patch("biometrics.views.mongo_biometric_repository")
    def test_check_in_recognized_different_employee_returns_403(
        self, mock_repo, mock_processor
    ):
        mock_repo.get_all_active_embeddings.return_value = [
            (self.other_employee.id, [{"vector": [0.2] * 128}])
        ]
        mock_processor.find_matching_employee.return_value = {
            "success": True,
            "employee_id": self.other_employee.id,
            "confidence": 0.96,
            "processing_time_ms": 40,
        }

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.data["error"], "Face does not match authenticated user")

    def test_check_in_rate_limited_returns_429(self):
        BiometricAttempt.objects.create(
            ip_address="127.0.0.1",
            attempts_count=6,
            blocked_until=timezone.now() + timedelta(minutes=5),
        )

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Too many failed attempts", resp.data["error"])

    def test_check_in_invalid_file_uploads_return_400(self):
        empty_file = SimpleUploadedFile("empty.png", b"", content_type="image/png")
        resp_empty = self.client.post(
            self.url, {"image": empty_file}, format="multipart"
        )
        self.assertEqual(resp_empty.status_code, status.HTTP_400_BAD_REQUEST)

        bad_type = SimpleUploadedFile(
            "notes.txt", b"not-an-image", content_type="text/plain"
        )
        resp_bad = self.client.post(self.url, {"image": bad_type}, format="multipart")
        self.assertEqual(resp_bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Invalid image format", resp_bad.data["image"][0])

    @patch("biometrics.views.face_processor")
    @patch("biometrics.views.mongo_biometric_repository")
    def test_check_in_stale_employee_returns_404(self, mock_repo, mock_processor):
        mock_repo.get_all_active_embeddings.return_value = [
            (999999, [{"vector": [0.1] * 128}])
        ]
        mock_processor.find_matching_employee.return_value = {
            "success": True,
            "employee_id": 999999,
            "confidence": 0.9,
            "processing_time_ms": 20,
        }

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(resp.data["error"], "Employee record not found")

    @patch("biometrics.views.attendance_views.WorkLog.objects.create")
    @patch("biometrics.views.face_processor")
    @patch("biometrics.views.mongo_biometric_repository")
    def test_check_in_worklog_failure_returns_500(
        self, mock_repo, mock_processor, mock_wl_create
    ):
        mock_repo.get_all_active_embeddings.return_value = [
            (self.employee.id, [{"vector": [0.1] * 128}])
        ]
        mock_processor.find_matching_employee.return_value = {
            "success": True,
            "employee_id": self.employee.id,
            "confidence": 0.9,
            "processing_time_ms": 20,
        }
        mock_wl_create.side_effect = RuntimeError("DB write failed")

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(resp.data["error"], "Failed to create work log")


@override_settings(ENABLE_BIOMETRIC_MOCK=False)
class BiometricCheckOutViewsTest(APITestCase):
    """Unit/API tests for POST /api/v1/biometrics/check-out/ (real verification path)"""

    @classmethod
    def setUpTestData(cls):
        cls.valid_image = build_png_data_uri()

    def setUp(self):
        self.user = User.objects.create_user(
            username="emp_out", email="emp_out@test.com", password="password123"
        )
        self.employee = Employee.objects.create(
            user=self.user,
            first_name="Noa",
            last_name="Shapiro",
            email="emp_out@test.com",
            employment_type="full_time",
            role="employee",
            is_active=True,
        )
        self.other_user = User.objects.create_user(
            username="other_out", email="other_out@test.com", password="password123"
        )
        self.other_employee = Employee.objects.create(
            user=self.other_user,
            first_name="Eli",
            last_name="Mizrachi",
            email="other_out@test.com",
            employment_type="full_time",
            role="employee",
            is_active=True,
        )
        self.client.force_authenticate(user=self.user)
        self.url = reverse("biometrics:face-check-out")

    @patch("biometrics.views.enhanced_biometric_service")
    @patch("biometrics.views.face_processor")
    def test_check_out_success_closes_worklog_and_records_quality(
        self, mock_processor, mock_enhanced
    ):
        worklog = WorkLog.objects.create(
            employee=self.employee,
            check_in=timezone.now() - timedelta(hours=3),
            location_check_in="Office",
        )
        attempt = BiometricAttempt.objects.create(
            ip_address="127.0.0.1", attempts_count=2
        )
        mock_processor.process_registration_image.return_value = {
            "success": True,
            "encoding": [0.15] * 128,
            "processing_time_ms": 52,
            "quality_check": {"brightness": 0.8, "blur_score": 0.91},
            "face_size_ratio": 0.28,
            "has_eyes": True,
        }
        mock_enhanced.verify_biometric.return_value = (self.employee.id, 0.93)

        resp = self.client.post(
            self.url,
            {"image": self.valid_image, "location": "Main Exit"},
            format="json",
        )

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["worklog_id"], worklog.id)
        self.assertGreaterEqual(resp.data["hours_worked"], 2.9)

        worklog.refresh_from_db()
        self.assertIsNotNone(worklog.check_out)
        self.assertEqual(worklog.location_check_out, "Main Exit")

        log = BiometricLog.objects.get(employee=self.employee, action="check_out")
        self.assertTrue(log.success)
        self.assertTrue(FaceQualityCheck.objects.filter(biometric_log=log).exists())

        attempt.refresh_from_db()
        self.assertEqual(attempt.attempts_count, 0)

    @patch("biometrics.views.enhanced_biometric_service")
    @patch("biometrics.views.face_processor")
    def test_check_out_without_active_check_in_returns_400(
        self, mock_processor, mock_enhanced
    ):
        mock_processor.process_registration_image.return_value = {
            "success": True,
            "encoding": [0.15] * 128,
            "processing_time_ms": 30,
        }
        mock_enhanced.verify_biometric.return_value = (self.employee.id, 0.9)

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertEqual(resp.data["error"], "No active check-in found")

    @patch("biometrics.views.enhanced_biometric_service")
    @patch("biometrics.views.face_processor")
    def test_check_out_face_not_recognized_returns_400_and_logs(
        self, mock_processor, mock_enhanced
    ):
        mock_processor.process_registration_image.return_value = {
            "success": True,
            "encoding": [0.15] * 128,
            "processing_time_ms": 40,
        }
        mock_enhanced.verify_biometric.return_value = None

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("no matching employee", resp.data["error"])
        self.assertTrue(
            BiometricLog.objects.filter(action="check_out", success=False).exists()
        )

    @patch("biometrics.views.face_processor")
    def test_check_out_image_processing_failed_returns_400(self, mock_processor):
        mock_processor.process_registration_image.return_value = {
            "success": False,
            "error": "No face detected in frame",
        }

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.data["error"], "No face detected in frame")

    @patch("biometrics.views.face_processor", None)
    def test_check_out_face_processor_unavailable_returns_503(self):
        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

    @patch("biometrics.views.enhanced_biometric_service")
    @patch("biometrics.views.face_processor")
    def test_check_out_critical_biometric_error_returns_503(
        self, mock_processor, mock_enhanced
    ):
        mock_processor.process_registration_image.return_value = {
            "success": True,
            "encoding": [0.15] * 128,
        }
        mock_enhanced.verify_biometric.side_effect = CriticalBiometricError("Mongo down")

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn("temporarily unavailable", resp.data["error"])

    @patch("biometrics.views.enhanced_biometric_service")
    @patch("biometrics.views.face_processor")
    def test_check_out_recognized_different_employee_returns_403(
        self, mock_processor, mock_enhanced
    ):
        mock_processor.process_registration_image.return_value = {
            "success": True,
            "encoding": [0.15] * 128,
            "processing_time_ms": 30,
        }
        mock_enhanced.verify_biometric.return_value = (self.other_employee.id, 0.95)

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.data["error"], "Face does not match authenticated user")

    @patch("biometrics.views.enhanced_biometric_service")
    @patch("biometrics.views.face_processor")
    def test_check_out_stale_employee_returns_404(self, mock_processor, mock_enhanced):
        mock_processor.process_registration_image.return_value = {
            "success": True,
            "encoding": [0.15] * 128,
            "processing_time_ms": 30,
        }
        mock_enhanced.verify_biometric.return_value = (888888, 0.95)

        resp = self.client.post(self.url, {"image": self.valid_image}, format="json")

        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(resp.data["error"], "Employee record not found")

    def test_check_out_rate_limited_and_invalid_payload(self):
        resp_invalid = self.client.post(self.url, {"image": "short"}, format="json")
        self.assertEqual(resp_invalid.status_code, status.HTTP_400_BAD_REQUEST)

        BiometricAttempt.objects.create(
            ip_address="127.0.0.1",
            attempts_count=5,
            blocked_until=timezone.now() + timedelta(minutes=5),
        )
        resp_limited = self.client.post(
            self.url, {"image": self.valid_image}, format="json"
        )
        self.assertEqual(resp_limited.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class BiometricWorkStatusViewsTest(APITestCase):
    """Tests for GET /api/v1/biometrics/work-status/"""

    def setUp(self):
        self.user = User.objects.create_user(
            username="status_user", email="status@test.com", password="password123"
        )
        self.employee = Employee.objects.create(
            user=self.user,
            first_name="Yael",
            last_name="Katz",
            email="status@test.com",
            employment_type="full_time",
            role="employee",
            is_active=True,
        )
        self.url = reverse("biometrics:biometric-work-status")
        self.client.force_authenticate(user=self.user)

    def test_work_status_when_checked_in_and_when_idle(self):
        # Idle first
        resp_idle = self.client.get(self.url)
        self.assertEqual(resp_idle.status_code, status.HTTP_200_OK)
        self.assertFalse(resp_idle.data["is_checked_in"])
        self.assertIsNone(resp_idle.data["current_session"])

        # Open session
        wl = WorkLog.objects.create(
            employee=self.employee,
            check_in=timezone.now() - timedelta(minutes=45),
            location_check_in="Haifa Branch",
        )
        resp_active = self.client.get(self.url)
        self.assertEqual(resp_active.status_code, status.HTTP_200_OK)
        self.assertTrue(resp_active.data["is_checked_in"])
        self.assertEqual(resp_active.data["current_session"]["worklog_id"], wl.id)
        self.assertGreaterEqual(
            resp_active.data["current_session"]["duration_minutes"], 44
        )

    def test_work_status_user_without_employee_profile(self):
        orphan = User.objects.create_user(
            username="orphan", email="orphan@test.com", password="password123"
        )
        # Via permission class -> 403
        self.client.force_authenticate(user=orphan)
        resp_perm = self.client.get(self.url)
        self.assertEqual(resp_perm.status_code, status.HTTP_403_FORBIDDEN)

        # Inner view guard when permission allows -> 404 NO_EMPLOYEE_PROFILE
        factory = APIRequestFactory()
        req = factory.get(self.url)
        force_authenticate(req, user=orphan)
        with patch(
            "users.permissions.IsEmployeeOrAbove.has_permission", return_value=True
        ):
            resp_inner = check_work_status(req)
        self.assertEqual(resp_inner.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(resp_inner.data["code"], "NO_EMPLOYEE_PROFILE")


class BiometricRealMongoRoundtripIntegrationTest(APITestCase):
    """
    End-to-end integration test with real MongoDB and real Fernet encryption:
    register -> verify ciphertext in MongoDB -> check-in -> work-status -> check-out.
    """

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        uri = os.environ.get(
            "MONGO_CONNECTION_STRING",
            getattr(settings, "MONGO_CONNECTION_STRING", "mongodb://localhost:27017/"),
        )
        try:
            self.mongo_client = MongoClient(uri, serverSelectionTimeoutMS=2000)
            self.mongo_client.admin.command("ping")
            self.mongo_db = self.mongo_client["myhours_ci_test"]
            self.test_col = self.mongo_db["test_face_embeddings_e2e"]
            self.test_col.delete_many({})
        except PyMongoError as exc:
            self.skipTest(f"Real MongoDB is not reachable for integration test: {exc}")

        self.addCleanup(self._cleanup_mongo)

        self.fernet_key = Fernet.generate_key().decode("utf-8")
        self.user = User.objects.create_user(
            username="e2e_bio", email="e2e_bio@test.com", password="password123"
        )
        self.employee = Employee.objects.create(
            user=self.user,
            first_name="Omer",
            last_name="Barak",
            email="e2e_bio@test.com",
            employment_type="full_time",
            role="employee",
            is_active=True,
        )
        self.client.force_authenticate(user=self.user)
        self.valid_image = build_png_data_uri()
        self.face_vector = [round(0.01 * i, 4) for i in range(128)]

    def _cleanup_mongo(self):
        try:
            self.test_col.drop()
        finally:
            self.mongo_client.close()

    def test_register_checkin_checkout_with_encrypted_mongodb(self):
        real_repo = MongoBiometricRepository()
        real_repo.client = self.mongo_client
        real_repo.db = self.mongo_db
        real_repo.collection = self.test_col
        real_repo._create_indexes()

        real_enhanced_service = EnhancedBiometricService()
        real_enhanced_service.mongo_repo = real_repo

        fake_processor = MagicMock()
        fake_processor.process_images.return_value = {
            "success": True,
            "encodings": [
                {
                    "vector": self.face_vector,
                    "quality_score": 0.96,
                    "angle": "frontal",
                }
            ],
            "results": [{"success": True, "processing_time_ms": 40}],
        }
        fake_processor.process_registration_image.return_value = {
            "success": True,
            "encoding": self.face_vector,
            "processing_time_ms": 35,
            "quality_check": {"brightness": 0.75, "blur_score": 0.9},
            "face_size_ratio": 0.3,
            "has_eyes": True,
        }

        def real_vector_matcher(image, active_embeddings):
            query = np.array(self.face_vector)
            for emp_id, emb_list in active_embeddings:
                for emb in emb_list:
                    dist = float(np.linalg.norm(query - np.array(emb["vector"])))
                    if dist < 0.6:
                        return {
                            "success": True,
                            "employee_id": emp_id,
                            "confidence": 1.0 - dist,
                            "processing_time_ms": 25,
                        }
            return {"success": False, "processing_time_ms": 25}

        fake_processor.find_matching_employee.side_effect = real_vector_matcher

        with (
            override_settings(
                ENABLE_BIOMETRIC_MOCK=False,
                BIOMETRIC_ENCRYPTION_KEY=self.fernet_key,
            ),
            patch("biometrics.views.mongo_biometric_repository", real_repo),
            patch(
                "biometrics.views.enhanced_biometric_service", real_enhanced_service
            ),
            patch("biometrics.views.face_processor", fake_processor),
        ):
            # 1) Register face -> writes encrypted embeddings to real MongoDB + PostgreSQL profile
            reg_resp = self.client.post(
                reverse("biometrics:register"),
                {"employee_id": self.employee.id, "image": self.valid_image},
                format="json",
            )
            self.assertEqual(reg_resp.status_code, status.HTTP_201_CREATED)
            self.assertTrue(
                BiometricProfile.objects.filter(
                    employee=self.employee, is_active=True
                ).exists()
            )

            # Verify raw MongoDB document holds Fernet ciphertext, not plaintext floats
            raw_doc = self.test_col.find_one({"employee_id": self.employee.id})
            self.assertIsNotNone(raw_doc)
            self.assertIsInstance(raw_doc["embeddings"], str)
            self.assertTrue(raw_doc["embeddings"].startswith("v1:"))
            self.assertTrue(raw_doc["is_encrypted"])
            self.assertEqual(raw_doc["embeddings_count"], 1)

            # Verify get_statistics aggregation pipeline works on real MongoDB with string ciphertext
            stats = real_repo.get_statistics()
            self.assertEqual(stats["status"], "connected")
            self.assertEqual(stats["active_documents"], 1)
            self.assertEqual(stats["total_embeddings"], 1)

            # 2) Check-in -> reads & decrypts from real MongoDB
            in_resp = self.client.post(
                reverse("biometrics:face-check-in"),
                {"image": self.valid_image, "location": "Jerusalem Office"},
                format="json",
            )
            self.assertEqual(in_resp.status_code, status.HTTP_201_CREATED)
            worklog_id = in_resp.data["worklog_id"]

            # 3) Work status -> active session
            status_resp = self.client.get(reverse("biometrics:biometric-work-status"))
            self.assertEqual(status_resp.status_code, status.HTTP_200_OK)
            self.assertTrue(status_resp.data["is_checked_in"])

            # 4) Check-out -> EnhancedBiometricService.verify_biometric -> real_repo.find_matching_employee
            out_resp = self.client.post(
                reverse("biometrics:face-check-out"),
                {"image": self.valid_image, "location": "Jerusalem Exit"},
                format="json",
            )
            self.assertEqual(out_resp.status_code, status.HTTP_200_OK)
            self.assertTrue(out_resp.data["success"])

            wl = WorkLog.objects.get(id=worklog_id)
            self.assertIsNotNone(wl.check_out)
