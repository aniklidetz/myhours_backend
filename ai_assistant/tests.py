"""Tests for AI Assistant views, real_data aggregation, and premium_day integration."""

import json
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

from rest_framework.test import APIClient

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone

from ai_assistant.services.bedrock_api_service import _transform_for_lambda
from ai_assistant.services.real_data import get_real_salary_data
from integrations.models import Holiday
from payroll.models import DailyPayrollCalculation, Salary
from users.models import Employee
from worktime.models import WorkLog


class AIAssistantSecurityAndViewsTest(TestCase):
    """Test security boundaries and view behavior for ai_assistant."""

    def setUp(self):
        self.client = APIClient()
        self.user_with_emp = User.objects.create_user(
            username="emp_user", email="emp@example.com", password="password123"
        )
        self.employee = Employee.objects.create(
            user=self.user_with_emp,
            first_name="Yosef",
            last_name="Abramov",
            email="emp@example.com",
            employment_type="hourly",
            role="employee",
        )
        self.salary = Salary.objects.create(
            employee=self.employee,
            calculation_type="hourly",
            hourly_rate=Decimal("120.00"),
            is_active=True,
        )

    @override_settings(DEBUG=False)
    def test_test_page_disabled_when_debug_false(self):
        """test_page must return 404 when DEBUG=False so tokens are never leaked."""
        response = self.client.get("/api/v1/ai-assistant/test/")
        self.assertEqual(response.status_code, 404)

    @override_settings(DEBUG=True)
    def test_test_page_skips_employees_without_user_when_debug_true(self):
        """test_page should work in DEBUG=True and ignore invited employees with user=None."""
        Employee.objects.create(
            user=None,
            first_name="Pending",
            last_name="Invite",
            email="pending@example.com",
            employment_type="hourly",
            role="employee",
        )
        response = self.client.get("/api/v1/ai-assistant/test/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Yosef Abramov")
        self.assertNotContains(response, "Pending Invite")

    def test_explain_returns_404_when_user_has_no_employee_profile(self):
        """User without an Employee profile must get 404, never another employee's ID."""
        orphan_user = User.objects.create_user(
            username="orphan", email="orphan@example.com", password="password123"
        )
        self.client.force_authenticate(user=orphan_user)
        response = self.client.post(
            "/api/v1/ai-assistant/explain/",
            {"query": "Explain my salary", "period": "October 2025"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data.get("error_code"), "EMPLOYEE_NOT_FOUND")

    @patch("ai_assistant.views.invoke_ai_explainer_lambda")
    def test_explain_calls_service_with_authenticated_employee(self, mock_invoke):
        mock_invoke.return_value = {
            "status": "success",
            "explanation_text": "Your Sukkot shift earned 1470 ILS.",
            "citations": [],
        }
        self.client.force_authenticate(user=self.user_with_emp)
        response = self.client.post(
            "/api/v1/ai-assistant/explain/",
            {"query": "Explain Oct 6", "period": "2025-10-06", "language": "en"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        mock_invoke.assert_called_once_with(
            employee_id=self.employee.id,
            query_text="Explain Oct 6",
            period="2025-10-06",
            language="en",
        )


class AIAssistantRealDataTest(TestCase):
    """Test real_data aggregation with premium_day fields and raw work logs."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="yosef_ai", email="yosef_ai@example.com", password="password123"
        )
        self.employee = Employee.objects.create(
            user=self.user,
            first_name="Yosef",
            last_name="Abramov",
            email="yosef_ai@example.com",
            employment_type="hourly",
            role="employee",
        )
        self.salary = Salary.objects.create(
            employee=self.employee,
            calculation_type="hourly",
            hourly_rate=Decimal("120.00"),
            is_active=True,
        )

    def test_real_data_aggregates_premium_day_fields_and_transforms_to_json(self):
        """Holiday night shift is exposed via premium_day_* and serializes cleanly to JSON."""
        check_in = timezone.make_aware(datetime(2025, 10, 6, 22, 0))
        check_out = timezone.make_aware(datetime(2025, 10, 7, 6, 0))
        worklog = WorkLog.objects.create(
            employee=self.employee, check_in=check_in, check_out=check_out
        )
        # Replace any signal-generated calculation for deterministic test assertions
        DailyPayrollCalculation.objects.filter(employee=self.employee).delete()
        calc = DailyPayrollCalculation.objects.create(
            employee=self.employee,
            work_date=date(2025, 10, 6),
            worklog=worklog,
            premium_day_regular_hours=Decimal("7.00"),
            premium_day_overtime_hours_1=Decimal("1.00"),
            premium_day_overtime_hours_2=Decimal("0.00"),
            night_hours=Decimal("8.00"),
            base_pay=Decimal("1260.00"),
            bonus_pay=Decimal("210.00"),
            total_gross_pay=Decimal("1470.00"),
            is_holiday=True,
            is_sabbath=False,
            is_night_shift=True,
            holiday_name="Sukkot I",
        )
        # Verify DailyPayrollCalculation.total_hours property uses premium_day_* fields
        self.assertEqual(calc.total_hours, Decimal("8.00"))

        data = get_real_salary_data(self.employee.id, "2025-10-06")
        self.assertEqual(data["summary"]["premium_day_regular_hours"], Decimal("7.00"))
        self.assertEqual(
            data["summary"]["premium_day_overtime_175_hours"], Decimal("1.00")
        )
        self.assertEqual(data["summary"]["total_hours_worked"], Decimal("8.00"))
        self.assertEqual(len(data["raw_work_logs"]), 1)
        raw_log = data["raw_work_logs"][0]
        self.assertTrue(raw_log["is_holiday"])
        self.assertFalse(raw_log["is_sabbath"])
        self.assertEqual(raw_log["holiday_name"], "Sukkot I")
        self.assertEqual(raw_log["premium_day_regular_hours"], 7.0)
        self.assertEqual(raw_log["premium_day_overtime_hours_1"], 1.0)
        self.assertEqual(raw_log["premium_day_overtime_hours_2"], 0.0)

        lambda_payload = _transform_for_lambda(data, "2025-10-06")
        # Must be cleanly JSON-serializable for requests.post(json=...)
        serialized = json.dumps(lambda_payload)
        self.assertIn("Sukkot I", serialized)
        self.assertEqual(lambda_payload["expected_total_numeric"], 1470.0)

    def test_shabbat_info_window_finds_saturday_for_friday_query(self):
        """Querying a Friday date should include Saturday's Shabbat entry (±1 day)."""
        Holiday.objects.create(
            date=date(2025, 11, 8),
            name="Shabbat",
            is_holiday=False,
            is_shabbat=True,
            start_time=timezone.make_aware(datetime(2025, 11, 7, 16, 30)),
            end_time=timezone.make_aware(datetime(2025, 11, 8, 17, 45)),
        )
        data = get_real_salary_data(self.employee.id, "2025-11-07")
        self.assertIn("2025-11-08", data["shabbat_info"])
