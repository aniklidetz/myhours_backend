"""Regression tests for premium_day_* unification (Sabbath vs Holiday)."""

from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from integrations.models import Holiday
from payroll.models import DailyPayrollCalculation, Salary
from payroll.services.contracts import CalculationContext
from payroll.services.enums import CalculationStrategy
from payroll.services.payroll_service import PayrollService
from users.models import Employee
from worktime.models import WorkLog


class PremiumDayRefactorTest(TestCase):
    """Verify premium_day_* persistence and exact is_sabbath / is_holiday flags."""

    def setUp(self):
        self.service = PayrollService(enable_caching=False)

        self.hourly_user = User.objects.create_user(
            username="hourly_pd", email="hourly_pd@example.com", password="password123"
        )
        self.hourly_emp = Employee.objects.create(
            user=self.hourly_user,
            first_name="Yosef",
            last_name="Hourly",
            email="hourly_pd@example.com",
            employment_type="hourly",
            role="employee",
        )
        Salary.objects.create(
            employee=self.hourly_emp,
            calculation_type="hourly",
            hourly_rate=Decimal("120.00"),
            is_active=True,
        )

        self.monthly_user = User.objects.create_user(
            username="monthly_pd", email="monthly_pd@example.com", password="password123"
        )
        self.monthly_emp = Employee.objects.create(
            user=self.monthly_user,
            first_name="Leah",
            last_name="Monthly",
            email="monthly_pd@example.com",
            employment_type="full_time",
            role="employee",
        )
        Salary.objects.create(
            employee=self.monthly_emp,
            calculation_type="monthly",
            base_salary=Decimal("18200.00"),
            is_active=True,
        )

    @patch("integrations.services.unified_shabbat_service.get_shabbat_times")
    def test_hourly_weekday_holiday_night_shift_sets_holiday_not_sabbath(
        self, mock_shabbat
    ):
        """Monday night Sukkot shift (8h): 7h@150% + 1h@175%, is_holiday=True, is_sabbath=False."""
        mock_shabbat.return_value = {
            "shabbat_start": "2025-10-10T17:50:00+03:00",
            "shabbat_end": "2025-10-11T18:45:00+03:00",
        }
        Holiday.objects.create(
            date=date(2025, 10, 6),
            name="Sukkot I",
            is_holiday=True,
            is_shabbat=False,
        )
        WorkLog.objects.create(
            employee=self.hourly_emp,
            check_in=timezone.make_aware(datetime(2025, 10, 6, 22, 0)),
            check_out=timezone.make_aware(datetime(2025, 10, 7, 6, 0)),
        )

        ctx = CalculationContext(
            employee_id=self.hourly_emp.id,
            year=2025,
            month=10,
            user_id=self.hourly_user.id,
            fast_mode=False,
        )
        result = self.service.calculate(ctx, CalculationStrategy.ENHANCED)

        self.assertEqual(result["shabbat_hours"], Decimal("0"))
        self.assertGreater(result["holiday_hours"], Decimal("0"))

        calc = DailyPayrollCalculation.objects.filter(
            employee=self.hourly_emp, work_date=date(2025, 10, 6)
        ).first()
        self.assertIsNotNone(calc)
        self.assertTrue(calc.is_holiday)
        self.assertFalse(calc.is_sabbath)
        self.assertGreater(calc.premium_day_regular_hours, Decimal("0"))
        self.assertEqual(calc.total_hours, Decimal("8.00"))

    @patch("integrations.services.unified_shabbat_service.get_shabbat_times")
    def test_hourly_friday_evening_shift_sets_sabbath_not_holiday(self, mock_shabbat):
        """Friday evening shift entering Shabbat sets is_sabbath=True, is_holiday=False."""
        mock_shabbat.return_value = {
            "shabbat_start": "2025-07-04T19:20:00+03:00",
            "shabbat_end": "2025-07-05T20:20:00+03:00",
        }
        WorkLog.objects.create(
            employee=self.hourly_emp,
            check_in=timezone.make_aware(datetime(2025, 7, 4, 20, 0)),
            check_out=timezone.make_aware(datetime(2025, 7, 5, 4, 0)),
        )

        ctx = CalculationContext(
            employee_id=self.hourly_emp.id,
            year=2025,
            month=7,
            user_id=self.hourly_user.id,
            fast_mode=False,
        )
        result = self.service.calculate(ctx, CalculationStrategy.ENHANCED)

        self.assertEqual(result["holiday_hours"], Decimal("0"))
        self.assertEqual(result["shabbat_hours"], Decimal("8.0"))

        calc = DailyPayrollCalculation.objects.filter(
            employee=self.hourly_emp, work_date=date(2025, 7, 4)
        ).first()
        self.assertIsNotNone(calc)
        self.assertTrue(calc.is_sabbath)
        self.assertFalse(calc.is_holiday)
        self.assertEqual(calc.total_hours, Decimal("8.00"))

    @patch("integrations.services.unified_shabbat_service.get_shabbat_times")
    def test_monthly_weekday_holiday_sets_holiday_not_sabbath(self, mock_shabbat):
        """Monthly employee working on a weekday holiday gets is_holiday=True, is_sabbath=False."""
        mock_shabbat.return_value = {
            "shabbat_start": "2025-10-10T17:50:00+03:00",
            "shabbat_end": "2025-10-11T18:45:00+03:00",
        }
        Holiday.objects.create(
            date=date(2025, 10, 6),
            name="Sukkot I",
            is_holiday=True,
            is_shabbat=False,
        )
        WorkLog.objects.create(
            employee=self.monthly_emp,
            check_in=timezone.make_aware(datetime(2025, 10, 6, 9, 0)),
            check_out=timezone.make_aware(datetime(2025, 10, 6, 17, 0)),
        )

        ctx = CalculationContext(
            employee_id=self.monthly_emp.id,
            year=2025,
            month=10,
            user_id=self.monthly_user.id,
            fast_mode=False,
        )
        result = self.service.calculate(ctx, CalculationStrategy.ENHANCED)

        self.assertEqual(result["shabbat_hours"], Decimal("0"))
        self.assertEqual(result["holiday_hours"], Decimal("8.0"))

        calc = DailyPayrollCalculation.objects.filter(
            employee=self.monthly_emp, work_date=date(2025, 10, 6)
        ).first()
        self.assertIsNotNone(calc)
        self.assertTrue(calc.is_holiday)
        self.assertFalse(calc.is_sabbath)
        self.assertEqual(calc.premium_day_regular_hours, Decimal("8.00"))
        self.assertEqual(calc.total_hours, Decimal("8.00"))
