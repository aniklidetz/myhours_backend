"""
Real data service for AI Assistant.

This module fetches actual salary data from the database
for AI explanations.
"""

import logging
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, Optional

from django.db.models import Sum

from payroll.models import DailyPayrollCalculation, Salary
from users.models import Employee
from worktime.models import WorkLog

logger = logging.getLogger(__name__)


def get_real_salary_data(employee_id: int, period: str) -> Dict[str, Any]:
    """
    Get real salary data from database for AI explanation.

    Args:
        employee_id: ID of the employee
        period: Period string (e.g., "October 2025")

    Returns:
        Dictionary with salary breakdown from actual database
    """
    try:
        # Parse period
        year, month, day = _parse_period(period)

        # Get employee
        employee = Employee.objects.select_related("user").get(id=employee_id)

        # Get active salary configuration
        salary_config = Salary.objects.filter(employee=employee, is_active=True).first()

        # Get daily calculations for the period
        if day:
            # Specific day
            daily_calcs = DailyPayrollCalculation.objects.filter(
                employee=employee,
                work_date=date(year, month, day),
            ).order_by("work_date")
        else:
            # Full month
            daily_calcs = DailyPayrollCalculation.objects.filter(
                employee=employee,
                work_date__year=year,
                work_date__month=month,
            ).order_by("work_date")

        # Get work logs for the period with detailed timing
        if day:
            # Specific day
            work_logs = WorkLog.objects.filter(
                employee=employee,
                check_in__year=year,
                check_in__month=month,
                check_in__day=day,
            ).order_by("check_in")
        else:
            # Full month
            work_logs = WorkLog.objects.filter(
                employee=employee,
                check_in__year=year,
                check_in__month=month,
            ).order_by("check_in")

        # Aggregate data (using actual field names from DailyPayrollCalculation)
        aggregated = daily_calcs.aggregate(
            total_regular=Sum("regular_hours"),
            total_ot_125=Sum("overtime_hours_1"),  # First 2 hours OT (125%)
            total_ot_150=Sum("overtime_hours_2"),  # Beyond 2 hours OT (150%)
            total_premium_regular=Sum(
                "premium_day_regular_hours"
            ),  # Premium day hours at 150%
            total_premium_ot_175=Sum(
                "premium_day_overtime_hours_1"
            ),  # Premium day OT 175%
            total_premium_ot_200=Sum(
                "premium_day_overtime_hours_2"
            ),  # Premium day OT 200%
            total_night=Sum("night_hours"),
            total_base_pay=Sum("base_pay"),
            total_bonus_pay=Sum("bonus_pay"),
            total_gross=Sum("total_gross_pay"),
        )

        # Build response
        base_rate = Decimal("0")
        monthly_salary = Decimal("0")
        calculation_type = "hourly"

        if salary_config:
            calculation_type = salary_config.calculation_type
            if calculation_type == "hourly":
                base_rate = salary_config.hourly_rate or Decimal("0")
            else:
                # Monthly employee - calculate effective hourly rate
                monthly_salary = salary_config.base_salary or Decimal("0")
                # Standard work month in Israel: 182 hours
                base_rate = (
                    monthly_salary / Decimal("182") if monthly_salary else Decimal("0")
                )

        # Get Shabbat work details
        shabbat_details = _get_shabbat_details(daily_calcs)

        # Get overtime details
        overtime_details = _get_overtime_details(daily_calcs, base_rate)

        # Get raw work logs data for AI analysis
        raw_work_logs = _format_work_logs_raw(work_logs)

        # Get Shabbat timing information
        shabbat_info = _get_shabbat_info(year, month, day)

        # Get holiday information
        holiday_info = _get_holiday_info(year, month, day)

        return {
            "employee_info": {
                "id": employee.id,
                "name": f"{employee.first_name} {employee.last_name}",
                "employment_type": employee.employment_type,
                "calculation_type": calculation_type,
            },
            "period": period,
            "raw_work_logs": raw_work_logs,
            "shabbat_info": shabbat_info,
            "holiday_info": holiday_info,
            "summary": {
                "total_hours_worked": _sum_hours(aggregated),
                "regular_hours": aggregated.get("total_regular") or Decimal("0"),
                "overtime_125_hours": aggregated.get("total_ot_125") or Decimal("0"),
                "overtime_150_hours": aggregated.get("total_ot_150") or Decimal("0"),
                "premium_day_regular_hours": aggregated.get("total_premium_regular")
                or Decimal("0"),
                "premium_day_overtime_175_hours": aggregated.get("total_premium_ot_175")
                or Decimal("0"),
                "premium_day_overtime_200_hours": aggregated.get("total_premium_ot_200")
                or Decimal("0"),
                "night_hours": aggregated.get("total_night") or Decimal("0"),
            },
            "rates": {
                "calculation_type": calculation_type,
                "monthly_salary": (
                    monthly_salary if calculation_type == "monthly" else Decimal("0")
                ),
                "base_hourly_rate": base_rate,
                "overtime_125_rate": base_rate * Decimal("1.25"),
                "overtime_150_rate": base_rate * Decimal("1.50"),
                "shabbat_rate": base_rate * Decimal("1.50"),
                "holiday_rate": base_rate * Decimal("1.50"),
            },
            "earnings": {
                "base_pay": aggregated.get("total_base_pay") or Decimal("0"),
                "bonus_pay": aggregated.get("total_bonus_pay") or Decimal("0"),
                "total_gross": aggregated.get("total_gross") or Decimal("0"),
            },
            "work_days": {
                "total_work_days": _get_work_days_in_month(year, month),
                "actual_worked_days": daily_calcs.count(),
            },
            "components_detail": {
                "shabbat_work": shabbat_details,
                "overtime": overtime_details,
            },
            "daily_breakdown": _get_daily_breakdown(daily_calcs),
            "legal_references": [
                {
                    "law": "Hours of Work and Rest Law, 5711-1951",
                    "section": "Section 16",
                    "description": "Overtime pay: 125% for first 2 hours, 150% beyond",
                },
                {
                    "law": "Hours of Work and Rest Law, 5711-1951",
                    "section": "Section 17",
                    "description": "Shabbat and holiday work: 150% premium",
                },
            ],
        }

    except Employee.DoesNotExist:
        logger.error(f"Employee {employee_id} not found")
        return _get_error_response(employee_id, period, "Employee not found")

    except Exception as e:
        logger.error(f"Error fetching salary data: {e}", exc_info=True)
        return _get_error_response(employee_id, period, str(e))


def _parse_period(period: str) -> tuple[int, int, Optional[int]]:
    """
    Parse period string to year, month, and optional day.

    Returns:
        tuple: (year, month, day) where day is None for month-only periods
    """
    import calendar

    # Try to parse "2025-11-15" format (specific day)
    if "-" in period and len(period) == 10:
        try:
            parts = period.split("-")
            if len(parts) == 3:
                year = int(parts[0])
                month = int(parts[1])
                day = int(parts[2])
                return year, month, day
        except (ValueError, IndexError):
            pass

    # Try to parse "October 2025" format (month)
    parts = period.split()
    if len(parts) == 2:
        month_name, year_str = parts
        try:
            month_names = {
                name: num for num, name in enumerate(calendar.month_name) if num
            }
            month = month_names.get(month_name, 1)
            year = int(year_str)
            return year, month, None
        except (ValueError, KeyError):
            pass

    # Default to current month
    today = date.today()
    return today.year, today.month, None


def _sum_hours(aggregated: dict) -> Decimal:
    """Sum all hour types."""
    total = Decimal("0")
    hour_keys = [
        "total_regular",
        "total_ot_125",
        "total_ot_150",
        "total_premium_regular",
        "total_premium_ot_175",
        "total_premium_ot_200",
    ]
    for key in hour_keys:
        if aggregated.get(key):
            total += aggregated[key]
    return total


def _get_work_days_in_month(year: int, month: int) -> int:
    """Get number of Israeli working days (Sun-Thu, excluding holidays/Shabbat) in a month."""
    try:
        from payroll.services.payroll_utils import PayrollUtils

        return PayrollUtils.get_working_days_in_month(year, month)
    except Exception:
        import calendar

        cal = calendar.Calendar()
        # Israeli workweek: Sunday (6) through Thursday (3)
        return sum(
            1
            for day_num, weekday in cal.itermonthdays2(year, month)
            if day_num != 0 and weekday in (6, 0, 1, 2, 3)
        )


def _get_shabbat_details(daily_calcs) -> Dict[str, Any]:
    """Get premium day work details (Sabbath OR Holiday)."""
    premium_days = daily_calcs.filter(premium_day_regular_hours__gt=0)

    if not premium_days.exists():
        return {"worked": False, "message": "No premium day work in this period"}

    total_hours = sum(d.premium_day_regular_hours or 0 for d in premium_days)
    total_pay = sum(d.bonus_pay or 0 for d in premium_days)

    dates = [d.work_date.strftime("%Y-%m-%d") for d in premium_days]

    return {
        "worked": True,
        "dates": dates,
        "total_hours": float(total_hours),
        "total_pay": float(total_pay),
        "multiplier": "x1.50",
        "reason": "Premium day (Sabbath/Holiday) premium per Israeli labor law",
    }


def _get_overtime_details(daily_calcs, base_rate: Decimal) -> Dict[str, Any]:
    """Get overtime work details."""
    ot_125_total = sum(d.overtime_hours_1 or 0 for d in daily_calcs)
    ot_150_total = sum(d.overtime_hours_2 or 0 for d in daily_calcs)

    return {
        "first_2_hours": {
            "hours": float(ot_125_total),
            "multiplier": "x1.25",
            "rate": float(base_rate * Decimal("1.25")),
        },
        "beyond_2_hours": {
            "hours": float(ot_150_total),
            "multiplier": "x1.50",
            "rate": float(base_rate * Decimal("1.50")),
        },
    }


def _get_daily_breakdown(daily_calcs) -> list:
    """Get daily breakdown for detailed view."""
    breakdown = []
    for calc in daily_calcs[:10]:  # Limit to 10 days for API response size
        breakdown.append(
            {
                "date": calc.work_date.strftime("%Y-%m-%d"),
                "regular_hours": float(calc.regular_hours or 0),
                "overtime_125": float(calc.overtime_hours_1 or 0),
                "overtime_150": float(calc.overtime_hours_2 or 0),
                "premium_day_regular_hours": float(calc.premium_day_regular_hours or 0),
                "premium_day_overtime_175": float(
                    calc.premium_day_overtime_hours_1 or 0
                ),
                "premium_day_overtime_200": float(
                    calc.premium_day_overtime_hours_2 or 0
                ),
                "is_holiday": calc.is_holiday,
                "is_sabbath": calc.is_sabbath,
                "base_pay": float(calc.base_pay or 0),
                "bonus_pay": float(calc.bonus_pay or 0),
                "total": float(calc.total_gross_pay or 0),
            }
        )
    return breakdown


def _get_shabbat_info(
    year: int, month: int, day: Optional[int] = None
) -> Dict[str, Any]:
    """
    Get Shabbat timing information for the period.

    Returns dict with Shabbat dates and their start/end times in Israel timezone.
    """
    import zoneinfo

    from django.utils import timezone

    from integrations.models import Holiday

    # Israel timezone
    israel_tz = zoneinfo.ZoneInfo("Asia/Jerusalem")

    # Get all Shabbat dates in the period
    if day:
        # Use a ±1 day window so Friday evening shifts see Saturday's Shabbat entry
        target_date = date(year, month, day)
        shabbat_dates = Holiday.objects.filter(
            date__range=(
                target_date - timedelta(days=1),
                target_date + timedelta(days=1),
            ),
            is_shabbat=True,
        )
    else:
        # Full month
        shabbat_dates = Holiday.objects.filter(
            date__year=year,
            date__month=month,
            is_shabbat=True,
        )

    shabbat_info = {}
    for shabbat in shabbat_dates:
        date_str = shabbat.date.strftime("%Y-%m-%d")

        # Convert times to Israel timezone
        start_time_str = None
        end_time_str = None

        if shabbat.start_time:
            # Convert to Israel timezone if it has timezone info
            if timezone.is_aware(shabbat.start_time):
                start_time_israel = shabbat.start_time.astimezone(israel_tz)
            else:
                # Assume it's already in Israel timezone
                start_time_israel = shabbat.start_time.replace(tzinfo=israel_tz)
            start_time_str = start_time_israel.isoformat()

        if shabbat.end_time:
            # Convert to Israel timezone if it has timezone info
            if timezone.is_aware(shabbat.end_time):
                end_time_israel = shabbat.end_time.astimezone(israel_tz)
            else:
                # Assume it's already in Israel timezone
                end_time_israel = shabbat.end_time.replace(tzinfo=israel_tz)
            end_time_str = end_time_israel.isoformat()

        shabbat_info[date_str] = {
            "date": date_str,
            "name": shabbat.name,
            "start_time": start_time_str,
            "end_time": end_time_str,
        }

    return shabbat_info


def _get_holiday_info(
    year: int, month: int, day: Optional[int] = None
) -> Dict[str, Any]:
    """
    Get holiday information for the period.

    Returns dict with holiday dates and their start/end times in Israel timezone.
    Excludes Shabbat (weekly sabbath) and returns only actual holidays.
    """
    import zoneinfo

    from django.utils import timezone

    from integrations.models import Holiday

    # Israel timezone
    israel_tz = zoneinfo.ZoneInfo("Asia/Jerusalem")

    # Get all holidays in the period (excluding weekly Shabbat)
    if day:
        # Specific day
        holiday_dates = Holiday.objects.filter(
            date__year=year,
            date__month=month,
            date__day=day,
            is_shabbat=False,  # Exclude weekly Shabbat, get only holidays
        )
    else:
        # Full month
        holiday_dates = Holiday.objects.filter(
            date__year=year,
            date__month=month,
            is_shabbat=False,  # Exclude weekly Shabbat, get only holidays
        )

    holiday_info = {}
    for holiday in holiday_dates:
        date_str = holiday.date.strftime("%Y-%m-%d")

        # Convert times to Israel timezone
        start_time_str = None
        end_time_str = None

        if holiday.start_time:
            # Convert to Israel timezone if it has timezone info
            if timezone.is_aware(holiday.start_time):
                start_time_israel = holiday.start_time.astimezone(israel_tz)
            else:
                # Assume it's already in Israel timezone
                start_time_israel = holiday.start_time.replace(tzinfo=israel_tz)
            start_time_str = start_time_israel.isoformat()

        if holiday.end_time:
            # Convert to Israel timezone if it has timezone info
            if timezone.is_aware(holiday.end_time):
                end_time_israel = holiday.end_time.astimezone(israel_tz)
            else:
                # Assume it's already in Israel timezone
                end_time_israel = holiday.end_time.replace(tzinfo=israel_tz)
            end_time_str = end_time_israel.isoformat()

        holiday_info[date_str] = {
            "date": date_str,
            "name": holiday.name,
            "start_time": start_time_str,
            "end_time": end_time_str,
            "is_major_holiday": True,  # All non-Shabbat entries are major holidays
        }

    return holiday_info


def _format_work_logs_raw(work_logs) -> list:
    """
    Format WorkLog records as raw data for AI to analyze.

    Returns list of work logs with check_in, check_out in Israel timezone,
    enriched with holiday/sabbath information from DailyPayrollCalculation.
    """
    import zoneinfo

    from django.utils import timezone

    from payroll.models import DailyPayrollCalculation

    # Israel timezone
    israel_tz = zoneinfo.ZoneInfo("Asia/Jerusalem")

    work_logs_list = list(work_logs)
    if not work_logs_list:
        return []

    # Batch-fetch DailyPayrollCalculation records to avoid N+1 queries
    worklog_ids = [log.id for log in work_logs_list]
    employee_id = work_logs_list[0].employee_id
    work_dates = set()
    for log in work_logs_list:
        ci = (
            log.check_in.astimezone(israel_tz)
            if timezone.is_aware(log.check_in)
            else log.check_in.replace(tzinfo=israel_tz)
        )
        work_dates.add(ci.date())

    calcs_by_worklog = {
        calc.worklog_id: calc
        for calc in DailyPayrollCalculation.objects.filter(worklog_id__in=worklog_ids)
        if calc.worklog_id is not None
    }
    calcs_by_date = {}
    for calc in DailyPayrollCalculation.objects.filter(
        employee_id=employee_id, work_date__in=work_dates
    ):
        calcs_by_date.setdefault(calc.work_date, calc)

    raw_logs = []
    for log in work_logs_list:
        # Convert to Israel timezone
        check_in_israel = log.check_in
        if timezone.is_aware(log.check_in):
            check_in_israel = log.check_in.astimezone(israel_tz)
        else:
            check_in_israel = log.check_in.replace(tzinfo=israel_tz)

        check_out_israel = None
        if log.check_out:
            if timezone.is_aware(log.check_out):
                check_out_israel = log.check_out.astimezone(israel_tz)
            else:
                check_out_israel = log.check_out.replace(tzinfo=israel_tz)

        # Calculate hours worked (excluding breaks)
        if log.check_out:
            total_seconds = (log.check_out - log.check_in).total_seconds()
            hours_worked = (total_seconds / 3600) - (log.break_minutes / 60)
        else:
            hours_worked = None

        # Prefer exact worklog match, fall back to work_date summary record
        work_date = check_in_israel.date()
        daily_calc = calcs_by_worklog.get(log.id) or calcs_by_date.get(work_date)

        is_holiday = False
        is_sabbath = False
        holiday_name = None
        premium_day_regular_hours = 0.0
        premium_day_overtime_hours_1 = 0.0
        premium_day_overtime_hours_2 = 0.0

        if daily_calc:
            is_holiday = daily_calc.is_holiday
            is_sabbath = daily_calc.is_sabbath
            holiday_name = daily_calc.holiday_name
            premium_day_regular_hours = float(daily_calc.premium_day_regular_hours or 0)
            premium_day_overtime_hours_1 = float(
                daily_calc.premium_day_overtime_hours_1 or 0
            )
            premium_day_overtime_hours_2 = float(
                daily_calc.premium_day_overtime_hours_2 or 0
            )

        raw_logs.append(
            {
                "id": log.id,
                "date": work_date.strftime("%Y-%m-%d"),
                "check_in": check_in_israel.isoformat(),
                "check_out": check_out_israel.isoformat() if check_out_israel else None,
                "break_minutes": log.break_minutes,
                "hours_worked": (
                    float(hours_worked) if hours_worked is not None else None
                ),
                "notes": log.notes if log.notes else None,
                # Holiday/Sabbath information from DailyPayrollCalculation
                "is_holiday": is_holiday,
                "is_sabbath": is_sabbath,
                "holiday_name": holiday_name,
                "premium_day_regular_hours": premium_day_regular_hours,
                "premium_day_overtime_hours_1": premium_day_overtime_hours_1,
                "premium_day_overtime_hours_2": premium_day_overtime_hours_2,
            }
        )

    return raw_logs


def _get_error_response(employee_id: int, period: str, error: str) -> Dict[str, Any]:
    """Return error response structure."""
    return {
        "employee_info": {
            "id": employee_id,
            "name": "Unknown",
            "error": error,
        },
        "period": period,
        "summary": {},
        "earnings": {},
        "error": error,
    }
