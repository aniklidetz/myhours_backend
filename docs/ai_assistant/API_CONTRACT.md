# AI Assistant API Contract

This document describes the data contract between the Django backend and the AI Assistant Lambda function.

## Overview

The AI Assistant retrieves salary data from the Django backend via the `get_real_salary_data()` function in `ai_assistant/services/real_data.py`. This function returns a comprehensive dictionary containing all information needed to explain salary calculations.

## API Function

### get_real_salary_data(employee_id: int, period: str) -> Dict[str, Any]

Retrieves complete salary data for an employee for a given period.

**Parameters:**
- `employee_id` (int): The ID of the employee
- `period` (str): The period to retrieve data for
  - Format 1: "YYYY-MM-DD" (specific date, e.g., "2025-10-06")
  - Format 2: "Month YYYY" (entire month, e.g., "October 2025")

**Returns:** Dictionary with the following structure

---

## Response Structure

### Top-Level Keys

```python
{
    "employee_info": {...},      # Employee details
    "period": str,               # Parsed period string
    "raw_work_logs": [...],      # List of work shifts
    "shabbat_info": {...},       # Sabbath timing information
    "holiday_info": {...},       # Holiday timing information
    "summary": {...},            # Aggregated calculations
    "earnings": {...}            # Earnings breakdown
}
```

---

### employee_info

Employee personal and employment details.

```python
{
    "id": 13,
    "name": "Yosef Abramov",
    "email": "yosef.abramov@test.com",
    "role": "employee",
    "employment_type": "hourly",
    "is_active": true,
    "salary_info": {
        "calculation_type": "hourly",
        "hourly_rate": 120.00,
        "base_salary": null,
        "currency": "ILS"
    }
}
```

**Fields:**
- `id` - Employee database ID
- `name` - Full name (first + last)
- `email` - Email address
- `role` - Employee role (employee, manager, accountant, admin, hr, project_manager)
- `employment_type` - Employment type (hourly, full_time, part_time, contract)
- `is_active` - Whether employee is currently active
- `salary_info` - Active salary configuration
  - `calculation_type` - How salary is calculated (hourly, monthly, project)
  - `hourly_rate` - Hourly pay rate (for hourly employees)
  - `base_salary` - Monthly base salary (for monthly employees)
  - `currency` - Currency code (ILS, USD, EUR)

---

### period

The parsed period string.

```python
"period": "2025-10-06"
# or
"period": "October 2025"
```

---

### raw_work_logs

List of work shifts with enriched data from DailyPayrollCalculation.

```python
[
    {
        "id": 188,
        "date": "2025-10-06",
        "check_in": "2025-10-06T22:00:00+03:00",
        "check_out": "2025-10-07T06:00:00+03:00",
        "break_minutes": 0,
        "hours_worked": 8.0,
        "notes": "Night shift - regular weekday",
        "is_holiday": true,
        "is_sabbath": false,
        "holiday_name": "Start of Sukkot I",
        "premium_day_regular_hours": 7.0,
        "premium_day_overtime_hours_1": 1.0
    }
]
```

**Fields:**
- `id` - WorkLog database ID
- `date` - Work date in ISO format (YYYY-MM-DD)
- `check_in` - Shift start time in ISO 8601 format with timezone
- `check_out` - Shift end time in ISO 8601 format with timezone (null if ongoing)
- `break_minutes` - Break time in minutes
- `hours_worked` - Net hours worked (duration minus breaks)
- `notes` - Optional notes about the shift
- `is_holiday` - Whether shift falls on a holiday (boolean)
- `is_sabbath` - Whether shift falls on Sabbath (boolean)
- `holiday_name` - Name of holiday if applicable (string or null)
- `premium_day_regular_hours` - Regular hours on premium day at 150% (float)
- `premium_day_overtime_hours_1` - First 2 OT hours on premium day at 175% (float)

**Important Notes:**
1. All times are in Israeli timezone (Asia/Jerusalem, UTC+2 or UTC+3)
2. Premium day hours are only present when `is_holiday=true` or `is_sabbath=true`
3. Multiple shifts can exist for the same date
4. `is_holiday` and `is_sabbath` are mutually exclusive in most cases, but both use the same payment multipliers

---

### shabbat_info

Sabbath (Saturday) timing information for the period.

```python
{
    "2025-10-03": {
        "date": "2025-10-03",
        "name": "Shabbat",
        "start_time": "2025-10-03T18:15:00+03:00",
        "end_time": "2025-10-04T19:20:00+03:00"
    },
    "2025-10-10": {
        "date": "2025-10-10",
        "name": "Shabbat",
        "start_time": "2025-10-10T18:05:00+03:00",
        "end_time": "2025-10-11T19:10:00+03:00"
    }
}
```

**Structure:**
- Dictionary keyed by date (YYYY-MM-DD)
- Each entry contains:
  - `date` - Sabbath date (Friday)
  - `name` - Always "Shabbat"
  - `start_time` - Sabbath start (18 minutes before Friday sunset)
  - `end_time` - Sabbath end (42 minutes after Saturday sunset)

**Important Notes:**
1. Sabbath runs from Friday evening to Saturday evening
2. Times are calculated based on sunset in Jerusalem
3. All times are in Israeli timezone

---

### holiday_info

Holiday timing information for the period.

```python
{
    "2025-10-06": {
        "date": "2025-10-06",
        "name": "Start of Sukkot I",
        "start_time": "2025-10-06T18:01:16+03:00",
        "end_time": "2025-10-07T00:00:00+03:00",
        "is_major_holiday": true
    },
    "2025-10-07": {
        "date": "2025-10-07",
        "name": "Sukkot I",
        "start_time": "2025-10-07T00:00:00+03:00",
        "end_time": "2025-10-07T19:00:01+03:00",
        "is_major_holiday": true
    },
    "2025-10-02": {
        "date": "2025-10-02",
        "name": "Yom Kippur",
        "start_time": "2025-10-02T00:00:00+03:00",
        "end_time": "2025-10-02T19:16:19+03:00",
        "is_major_holiday": true
    }
}
```

**Structure:**
- Dictionary keyed by date (YYYY-MM-DD)
- Each entry contains:
  - `date` - Holiday date
  - `name` - Holiday name (English)
  - `start_time` - Holiday start time (ISO 8601 with timezone)
  - `end_time` - Holiday end time (ISO 8601 with timezone)
  - `is_major_holiday` - Always true (major holidays only)

**Common Holidays:**
- Rosh Hashanah (Jewish New Year)
- Yom Kippur (Day of Atonement)
- Sukkot (Feast of Tabernacles)
- Passover (Pesach)
- Shavuot (Feast of Weeks)

**Important Notes:**
1. This contains only actual holidays, NOT weekly Sabbaths
2. Holidays can span multiple days (e.g., "Start of Sukkot I" + "Sukkot I")
3. Times are precise based on religious calculations
4. All times are in Israeli timezone

---

### summary

Aggregated calculations for the period. This section is only populated for month-long queries.

```python
{
    "total_hours": 168.5,
    "total_pay": 25340.50,
    "regular_hours": 140.0,
    "overtime_hours": 20.0,
    "premium_day_hours": 8.5,
    "worked_days": 21,
    "base_pay": 20000.00,
    "bonus_pay": 5340.50
}
```

**Fields:**
- `total_hours` - Total hours worked in period (float)
- `total_pay` - Total gross payment (float, in ILS)
- `regular_hours` - Regular hours at 1.0x (float)
- `overtime_hours` - Overtime hours (125% + 150%) (float)
- `premium_day_hours` - Premium day hours (Sabbath + Holiday) (float)
- `worked_days` - Number of days worked (int)
- `base_pay` - Base payment component (float, in ILS)
- `bonus_pay` - Bonus payment component (float, in ILS)

**Notes:**
- Only present for monthly period queries
- Empty for single-date queries
- All monetary values in Israeli Shekels (ILS)

---

### earnings

Detailed earnings breakdown. Only present for monthly period queries.

```python
{
    "base": {
        "hours": 140.0,
        "rate": 120.00,
        "amount": 16800.00
    },
    "overtime": {
        "tier_1": {
            "hours": 15.0,
            "multiplier": 1.25,
            "amount": 2250.00
        },
        "tier_2": {
            "hours": 5.0,
            "multiplier": 1.50,
            "amount": 900.00
        }
    },
    "premium_days": {
        "regular": {
            "hours": 7.0,
            "multiplier": 1.50,
            "amount": 1260.00
        },
        "overtime_tier_1": {
            "hours": 1.5,
            "multiplier": 1.75,
            "amount": 315.00
        },
        "overtime_tier_2": {
            "hours": 0.0,
            "multiplier": 2.00,
            "amount": 0.00
        }
    }
}
```

**Structure:**
- `base` - Regular hours earnings
  - `hours` - Regular hours count
  - `rate` - Hourly rate
  - `amount` - Total base earnings
- `overtime` - Weekday overtime earnings
  - `tier_1` - First 2 hours at 125%
  - `tier_2` - Additional hours at 150%
- `premium_days` - Sabbath/Holiday earnings
  - `regular` - Regular hours at 150%
  - `overtime_tier_1` - First 2 OT hours at 175%
  - `overtime_tier_2` - Additional OT hours at 200%

**Notes:**
- Only present for monthly period queries
- All amounts in Israeli Shekels (ILS)
- Multipliers follow Israeli labor law

---

## Example Responses

### Example 1: Single Date Query (Holiday)

**Request:**
```python
get_real_salary_data(employee_id=13, period="2025-10-06")
```

**Response:**
```python
{
    "employee_info": {
        "id": 13,
        "name": "Yosef Abramov",
        "email": "yosef.abramov@test.com",
        "role": "employee",
        "employment_type": "hourly",
        "is_active": true,
        "salary_info": {
            "calculation_type": "hourly",
            "hourly_rate": 120.00,
            "base_salary": null,
            "currency": "ILS"
        }
    },
    "period": "2025-10-06",
    "raw_work_logs": [
        {
            "id": 188,
            "date": "2025-10-06",
            "check_in": "2025-10-06T22:00:00+03:00",
            "check_out": "2025-10-07T06:00:00+03:00",
            "break_minutes": 0,
            "hours_worked": 8.0,
            "notes": "Night shift - regular weekday",
            "is_holiday": true,
            "is_sabbath": false,
            "holiday_name": "Start of Sukkot I",
            "premium_day_regular_hours": 7.0,
            "premium_day_overtime_hours_1": 1.0
        }
    ],
    "shabbat_info": {},
    "holiday_info": {
        "2025-10-06": {
            "date": "2025-10-06",
            "name": "Start of Sukkot I",
            "start_time": "2025-10-06T18:01:16+03:00",
            "end_time": "2025-10-07T00:00:00+03:00",
            "is_major_holiday": true
        }
    },
    "summary": {},
    "earnings": {}
}
```

**Expected Calculation:**
- Night shift daily norm: 7 hours (because shift has 2+ hours between 22:00-06:00)
- Total hours: 8.0
- Overtime: 8.0 - 7.0 = 1.0 hour
- Since work_date is a holiday:
  - 7.0 hours at 1.50x (premium day regular) = 7.0 × 120 × 1.50 = 1,260 ILS
  - 1.0 hour at 1.75x (premium day OT tier 1) = 1.0 × 120 × 1.75 = 210 ILS
  - Total: 1,470 ILS

---

### Example 2: Monthly Query

**Request:**
```python
get_real_salary_data(employee_id=14, period="October 2025")
```

**Response:**
```python
{
    "employee_info": {
        "id": 14,
        "name": "Dana Azulay",
        "email": "dana.azulay@test.com",
        "role": "employee",
        "employment_type": "full_time",
        "is_active": true,
        "salary_info": {
            "calculation_type": "monthly",
            "hourly_rate": null,
            "base_salary": 15000.00,
            "currency": "ILS"
        }
    },
    "period": "October 2025",
    "raw_work_logs": [
        {
            "id": 201,
            "date": "2025-10-01",
            "check_in": "2025-10-01T09:00:00+03:00",
            "check_out": "2025-10-01T17:00:00+03:00",
            "break_minutes": 60,
            "hours_worked": 7.0,
            "notes": null,
            "is_holiday": false,
            "is_sabbath": false,
            "holiday_name": null,
            "premium_day_regular_hours": 0.0,
            "premium_day_overtime_hours_1": 0.0
        },
        // ... more work logs
    ],
    "shabbat_info": {
        "2025-10-03": {
            "date": "2025-10-03",
            "name": "Shabbat",
            "start_time": "2025-10-03T18:15:00+03:00",
            "end_time": "2025-10-04T19:20:00+03:00"
        },
        // ... more Sabbaths
    },
    "holiday_info": {
        "2025-10-02": {
            "date": "2025-10-02",
            "name": "Yom Kippur",
            "start_time": "2025-10-02T00:00:00+03:00",
            "end_time": "2025-10-02T19:16:19+03:00",
            "is_major_holiday": true
        },
        // ... more holidays
    },
    "summary": {
        "total_hours": 168.5,
        "total_pay": 16420.00,
        "regular_hours": 155.0,
        "overtime_hours": 10.0,
        "premium_day_hours": 3.5,
        "worked_days": 21,
        "base_pay": 13900.00,
        "bonus_pay": 2520.00
    },
    "earnings": {
        "base": {
            "hours": 168.5,
            "rate": 82.42,
            "amount": 13900.00
        },
        "overtime": {
            "tier_1": {
                "hours": 8.0,
                "multiplier": 1.25,
                "amount": 1650.00
            },
            "tier_2": {
                "hours": 2.0,
                "multiplier": 1.50,
                "amount": 495.00
            }
        },
        "premium_days": {
            "regular": {
                "hours": 3.0,
                "multiplier": 1.50,
                "amount": 370.00
            },
            "overtime_tier_1": {
                "hours": 0.5,
                "multiplier": 1.75,
                "amount": 5.00
            },
            "overtime_tier_2": {
                "hours": 0.0,
                "multiplier": 2.00,
                "amount": 0.00
            }
        }
    }
}
```

**Expected Calculation (Monthly Employee):**
- Base salary: 15,000 ILS
- Effective hourly rate: 15,000 / 182 = 82.42 ILS/hour
- Proportional base: (168.5 / 182) × 15,000 = 13,900 ILS
- Overtime bonuses: 1,650 + 495 = 2,145 ILS
- Premium day bonuses: 370 + 5 = 375 ILS
- Total: 13,900 + 2,145 + 375 = 16,420 ILS

---

## Payment Multipliers Reference

### Regular Weekday Work
- Regular hours (up to 8.6 hours for day shifts): 1.0x
- Overtime tier 1 (first 2 hours): 1.25x
- Overtime tier 2 (additional hours): 1.50x

### Night Shift (2+ hours between 22:00-06:00)
- Daily norm reduced to 7 hours
- Overtime calculated from 7 hours instead of 8.6

### Premium Days (Sabbath/Holiday)
- Regular hours (up to daily norm): 1.50x
- Overtime tier 1 (first 2 hours): 1.75x
- Overtime tier 2 (additional hours): 2.00x

### Monthly Employee Special Rules
- Effective hourly rate: base_salary / 182
- Proportional base: (hours_worked / 182) × base_salary
- All overtime and premium work paid as bonuses on top of proportional base

---

## Error Handling

### Employee Not Found
```python
{
    "employee_info": {
        "id": 999,
        "name": "Unknown",
        "error": "Employee not found"
    },
    "period": "October 2025",
    "summary": {},
    "earnings": {},
    "error": "Employee not found"
}
```

### No Work Logs
```python
{
    "employee_info": { ... },
    "period": "October 2025",
    "raw_work_logs": [],
    "shabbat_info": { ... },
    "holiday_info": { ... },
    "summary": {
        "total_hours": 0,
        "total_pay": 0,
        "worked_days": 0
    },
    "earnings": {}
}
```

---

## Timezone Information

All timestamps in the API response use Israeli timezone:
- Timezone: Asia/Jerusalem
- UTC Offset: +02:00 (winter) or +03:00 (summer)
- Format: ISO 8601 with timezone offset (e.g., "2025-10-06T22:00:00+03:00")

When processing times:
1. Parse ISO 8601 timestamps with timezone
2. Convert to local timezone if needed
3. Respect daylight saving time transitions

---

## Data Freshness

The data returned by `get_real_salary_data()` is:
- Real-time for employee info and salary config
- Real-time for work logs
- Calculated on-demand for DailyPayrollCalculation (may use cache)
- Static for holiday calendar (pre-populated)

If payroll calculations are cached, the `calculation_details` field in DailyPayrollCalculation will indicate the cache status.

---

## Usage Example (Lambda Function)

```python
from ai_assistant.services.real_data import get_real_salary_data

# Get data for specific date
data = get_real_salary_data(employee_id=13, period="2025-10-06")

# Extract key information
employee = data["employee_info"]
work_logs = data["raw_work_logs"]
holidays = data["holiday_info"]

# Process first shift
shift = work_logs[0]
if shift["is_holiday"]:
    holiday_name = shift["holiday_name"]
    premium_hours = shift["premium_day_regular_hours"]
    premium_ot = shift["premium_day_overtime_hours_1"]

    # Calculate payment
    hourly_rate = employee["salary_info"]["hourly_rate"]
    regular_pay = premium_hours * hourly_rate * 1.50
    ot_pay = premium_ot * hourly_rate * 1.75
    total = regular_pay + ot_pay

    print(f"Holiday work on {holiday_name}")
    print(f"Payment: {total} ILS")
```

---

## Version History

- v1.0 (2025-01-27) - Initial version with unified premium_day fields
- Migration 0021 - Unified sabbath_* and holiday_* fields into premium_day_*
