"""Regression tests for premium_day_* unification (Sabbath vs Holiday)."""

from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from integrations.models import Holiday
from payroll.models import CompensatoryDay, DailyPayrollCalculation, Salary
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
            username="monthly_pd",
            email="monthly_pd@example.com",
            password="password123",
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


class HolidayTimeWindowCalculationTest(TestCase):
    """
    Regression tests for T6 (P2): holiday detection by [start_time, end_time)
    instead of whole calendar date.
    """

    def setUp(self):
        import pytz

        self.tz = pytz.timezone("Asia/Jerusalem")
        self.service = PayrollService(enable_caching=False)

        self.hourly_user = User.objects.create_user(
            username="yosef_t6", email="yosef_t6@example.com", password="password123"
        )
        self.hourly_emp = Employee.objects.create(
            user=self.hourly_user,
            first_name="Yosef",
            last_name="Abramov",
            email="yosef_t6@example.com",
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
            username="leah_t6", email="leah_t6@example.com", password="password123"
        )
        self.monthly_emp = Employee.objects.create(
            user=self.monthly_user,
            first_name="Leah",
            last_name="Ben-Ami",
            email="leah_t6@example.com",
            employment_type="full_time",
            role="employee",
        )
        Salary.objects.create(
            employee=self.monthly_emp,
            calculation_type="monthly",
            base_salary=Decimal("18200.00"),
            is_active=True,
        )

    def _loc(self, year, month, day, hour, minute=0, second=0):
        return self.tz.localize(datetime(year, month, day, hour, minute, second))

    def _create_sukkot_2025_records(self):
        """Real astronomical DB records for Sukkot I (Oct 6-7, 2025 in Jerusalem)."""
        Holiday.objects.create(
            date=date(2025, 10, 6),
            name="Start of Sukkot I",
            is_holiday=True,
            is_shabbat=False,
            start_time=self._loc(2025, 10, 6, 18, 1, 16),
            end_time=self._loc(2025, 10, 7, 0, 0, 0),
        )
        Holiday.objects.create(
            date=date(2025, 10, 7),
            name="Sukkot I",
            is_holiday=True,
            is_shabbat=False,
            start_time=self._loc(2025, 10, 7, 0, 0, 0),
            end_time=self._loc(2025, 10, 7, 19, 0, 1),
        )

    @patch("integrations.services.unified_shabbat_service.get_shabbat_times")
    def test_hourly_day_shift_on_holiday_eve_paid_100_percent(self, mock_shabbat):
        """Day shift 09:00-17:00 on Oct 6 ends before 18:01:16 candle lighting -> 100% regular."""
        mock_shabbat.return_value = {
            "shabbat_start": "2025-10-10T17:56:21+03:00",
            "shabbat_end": "2025-10-11T18:55:09+03:00",
        }
        self._create_sukkot_2025_records()

        WorkLog.objects.create(
            employee=self.hourly_emp,
            check_in=self._loc(2025, 10, 6, 9, 0),
            check_out=self._loc(2025, 10, 6, 17, 0),
        )

        ctx = CalculationContext(
            employee_id=self.hourly_emp.id,
            year=2025,
            month=10,
            user_id=self.hourly_user.id,
            fast_mode=False,
        )
        result = self.service.calculate(ctx, CalculationStrategy.ENHANCED)

        self.assertEqual(result["regular_hours"], Decimal("8.0"))
        self.assertEqual(result["holiday_hours"], Decimal("0"))
        self.assertEqual(result["total_salary"], Decimal("960.00"))

        calc = DailyPayrollCalculation.objects.get(
            employee=self.hourly_emp, work_date=date(2025, 10, 6)
        )
        self.assertFalse(calc.is_holiday)
        self.assertFalse(calc.is_sabbath)
        self.assertEqual(calc.regular_hours, Decimal("8.00"))
        self.assertEqual(calc.premium_day_regular_hours, Decimal("0.00"))
        self.assertEqual(calc.total_gross_pay, Decimal("960.00"))
        self.assertEqual(
            CompensatoryDay.objects.filter(employee=self.hourly_emp).count(), 0
        )

    @patch("integrations.services.unified_shabbat_service.get_shabbat_times")
    def test_monthly_day_shift_on_holiday_eve_has_no_holiday_bonus(self, mock_shabbat):
        """Monthly employee working 09:00-17:00 on holiday eve gets no holiday bonus or flag."""
        mock_shabbat.return_value = {
            "shabbat_start": "2025-10-10T17:56:21+03:00",
            "shabbat_end": "2025-10-11T18:55:09+03:00",
        }
        self._create_sukkot_2025_records()

        WorkLog.objects.create(
            employee=self.monthly_emp,
            check_in=self._loc(2025, 10, 6, 9, 0),
            check_out=self._loc(2025, 10, 6, 17, 0),
        )

        ctx = CalculationContext(
            employee_id=self.monthly_emp.id,
            year=2025,
            month=10,
            user_id=self.monthly_user.id,
            fast_mode=False,
        )
        result = self.service.calculate(ctx, CalculationStrategy.ENHANCED)

        self.assertEqual(result["holiday_hours"], Decimal("0"))
        calc = DailyPayrollCalculation.objects.get(
            employee=self.monthly_emp, work_date=date(2025, 10, 6)
        )
        self.assertFalse(calc.is_holiday)
        self.assertEqual(calc.premium_day_regular_hours, Decimal("0.00"))
        self.assertEqual(calc.bonus_pay, Decimal("0.00"))

    @patch("integrations.services.unified_shabbat_service.get_shabbat_times")
    def test_evening_shift_crossing_holiday_start_splits_at_exact_second(
        self, mock_shabbat
    ):
        """Shift 16:01:16 -> 22:01:16 splits at 18:01:16 into 2h@100% + 4h@150%."""
        mock_shabbat.return_value = {
            "shabbat_start": "2025-10-10T17:56:21+03:00",
            "shabbat_end": "2025-10-11T18:55:09+03:00",
        }
        self._create_sukkot_2025_records()

        WorkLog.objects.create(
            employee=self.hourly_emp,
            check_in=self._loc(2025, 10, 6, 16, 1, 16),
            check_out=self._loc(2025, 10, 6, 22, 1, 16),
        )

        ctx = CalculationContext(
            employee_id=self.hourly_emp.id,
            year=2025,
            month=10,
            user_id=self.hourly_user.id,
            fast_mode=False,
        )
        result = self.service.calculate(ctx, CalculationStrategy.ENHANCED)

        self.assertAlmostEqual(float(result["regular_hours"]), 2.0, places=4)
        self.assertAlmostEqual(float(result["holiday_hours"]), 4.0, places=4)
        # 2 * 120 + 4 * 120 * 1.5 = 240 + 720 = 960
        self.assertAlmostEqual(float(result["total_salary"]), 960.0, places=2)

        calc = DailyPayrollCalculation.objects.get(employee=self.hourly_emp)
        self.assertTrue(calc.is_holiday)
        self.assertEqual(
            CompensatoryDay.objects.filter(
                employee=self.hourly_emp, reason="holiday"
            ).count(),
            1,
        )

    @patch("integrations.services.unified_shabbat_service.get_shabbat_times")
    def test_evening_shift_crossing_holiday_exit_splits_150_and_100(self, mock_shabbat):
        """Shift 17:00:01 -> 21:00:01 on Oct 7 splits at 19:00:01 into 2h@150% + 2h@100%."""
        mock_shabbat.return_value = {
            "shabbat_start": "2025-10-10T17:56:21+03:00",
            "shabbat_end": "2025-10-11T18:55:09+03:00",
        }
        self._create_sukkot_2025_records()

        WorkLog.objects.create(
            employee=self.hourly_emp,
            check_in=self._loc(2025, 10, 7, 17, 0, 1),
            check_out=self._loc(2025, 10, 7, 21, 0, 1),
        )

        ctx = CalculationContext(
            employee_id=self.hourly_emp.id,
            year=2025,
            month=10,
            user_id=self.hourly_user.id,
            fast_mode=False,
        )
        result = self.service.calculate(ctx, CalculationStrategy.ENHANCED)

        self.assertAlmostEqual(float(result["holiday_hours"]), 2.0, places=4)
        self.assertAlmostEqual(float(result["regular_hours"]), 2.0, places=4)
        # 2 * 120 * 1.5 + 2 * 120 = 360 + 240 = 600
        self.assertAlmostEqual(float(result["total_salary"]), 600.0, places=2)

    @patch("integrations.services.unified_shabbat_service.get_shabbat_times")
    def test_yosef_october_6_night_shift_stays_1470(self, mock_shabbat):
        """Yosef's Oct 6 22:00 -> Oct 7 06:00 shift across midnight stays 7h*150% + 1h*175% = 1470 ILS."""
        mock_shabbat.return_value = {
            "shabbat_start": "2025-10-10T17:56:21+03:00",
            "shabbat_end": "2025-10-11T18:55:09+03:00",
        }
        self._create_sukkot_2025_records()

        WorkLog.objects.create(
            employee=self.hourly_emp,
            check_in=self._loc(2025, 10, 6, 22, 0),
            check_out=self._loc(2025, 10, 7, 6, 0),
        )

        ctx = CalculationContext(
            employee_id=self.hourly_emp.id,
            year=2025,
            month=10,
            user_id=self.hourly_user.id,
            fast_mode=False,
        )
        result = self.service.calculate(ctx, CalculationStrategy.ENHANCED)

        self.assertEqual(result["total_salary"], Decimal("1470.00"))
        calc = DailyPayrollCalculation.objects.get(employee=self.hourly_emp)
        self.assertTrue(calc.is_holiday)
        self.assertFalse(calc.is_sabbath)
        self.assertEqual(calc.premium_day_regular_hours, Decimal("7.00"))
        self.assertEqual(calc.premium_day_overtime_hours_1, Decimal("1.00"))
        self.assertEqual(calc.total_gross_pay, Decimal("1470.00"))

    @patch("integrations.services.unified_shabbat_service.get_shabbat_times")
    def test_month_boundary_holiday_eve_april_30_yom_haatzmaut(self, mock_shabbat):
        """Holiday dated May 1 starting Apr 30 20:00 is applied when calculating April payroll."""
        mock_shabbat.return_value = {
            "shabbat_start": "2025-05-02T18:58:00+03:00",
            "shabbat_end": "2025-05-03T19:58:00+03:00",
        }
        Holiday.objects.create(
            date=date(2025, 5, 1),
            name="Yom HaAtzmaut (Independence Day)",
            is_holiday=True,
            is_shabbat=False,
            start_time=self._loc(2025, 4, 30, 20, 0),
            end_time=self._loc(2025, 5, 1, 20, 0),
        )

        WorkLog.objects.create(
            employee=self.hourly_emp,
            check_in=self._loc(2025, 4, 30, 18, 0),
            check_out=self._loc(2025, 4, 30, 22, 0),
        )

        ctx = CalculationContext(
            employee_id=self.hourly_emp.id,
            year=2025,
            month=4,
            user_id=self.hourly_user.id,
            fast_mode=False,
        )
        result = self.service.calculate(ctx, CalculationStrategy.ENHANCED)

        self.assertEqual(result["regular_hours"], Decimal("2.0"))
        self.assertEqual(result["holiday_hours"], Decimal("2.0"))
        # 2 * 120 + 2 * 120 * 1.5 = 240 + 360 = 600
        self.assertEqual(result["total_salary"], Decimal("600.00"))
