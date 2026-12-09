# Django Model Files for AI Assistant

This document lists all Django model files used by the AI Assistant module.

## Required Model Files

The AI Assistant depends on models from four Django apps. Below are the paths to each model file.

### 1. users/models.py

**Location:** `/backend/myhours-backend/users/models.py`

**Models:**
- `Employee` - Core employee information
- `EmployeeInvitation` - Employee invitation system

**Key Dependencies:**
- Django User model
- Token models (BiometricSession, DeviceToken, TokenRefreshLog)

**Used For:**
- Employee personal information (name, email, role)
- Employment type (hourly, full_time, part_time, contract)
- Active status

**Critical Fields for AI Assistant:**
- `id` - Employee identifier
- `first_name`, `last_name` - Name
- `email` - Contact information
- `employment_type` - How salary is calculated
- `role` - Access permissions
- `is_active` - Current employment status

---

### 2. worktime/models.py

**Location:** `/backend/myhours-backend/worktime/models.py`

**Models:**
- `WorkLog` - Work shift records

**Key Dependencies:**
- Employee model (Foreign Key)
- WorkLogQuerySet (custom queryset)

**Used For:**
- Shift start/end times (check_in, check_out)
- Break time tracking
- Geolocation data
- Shift notes

**Critical Fields for AI Assistant:**
- `id` - WorkLog identifier
- `employee` - Link to Employee
- `check_in` - Shift start time
- `check_out` - Shift end time
- `break_minutes` - Break duration
- `notes` - Shift description

**Special Features:**
- Soft delete (is_deleted flag)
- Overlap validation
- Night hours calculation
- Overtime calculation

---

### 3. payroll/models.py

**Location:** `/backend/myhours-backend/payroll/models.py`

**Models:**
- `Salary` - Salary configuration
- `DailyPayrollCalculation` - Shift-level payroll data (MOST IMPORTANT)
- `MonthlyPayrollSummary` - Monthly aggregates
- `CompensatoryDay` - Compensatory days tracking

**Key Dependencies:**
- Employee model (Foreign Key)
- WorkLog model (Foreign Key)
- Holiday model (for date lookups)

**Used For:**
- Salary rates (hourly or monthly)
- Calculated payroll data
- Hours breakdown by category
- Payment breakdown by category

**Critical Fields for AI Assistant (Salary):**
- `calculation_type` - hourly, monthly, or project
- `hourly_rate` - For hourly employees
- `base_salary` - For monthly employees
- `currency` - ILS, USD, EUR
- `is_active` - Current salary config

**Critical Fields for AI Assistant (DailyPayrollCalculation):**
- `work_date` - Date of work
- `worklog` - Link to specific shift
- Hours: `regular_hours`, `overtime_hours_1`, `overtime_hours_2`
- Premium hours: `premium_day_regular_hours`, `premium_day_overtime_hours_1/2`
- Payments: `base_pay`, `bonus_pay`, `total_gross_pay`
- Flags: `is_holiday`, `is_sabbath`, `holiday_name`

**Why DailyPayrollCalculation is Most Important:**
This model contains the pre-calculated breakdown of hours and payments that the AI uses to explain salary. It saves the AI from having to recalculate complex overtime and premium day logic.

---

### 4. integrations/models.py

**Location:** `/backend/myhours-backend/integrations/models.py`

**Models:**
- `Holiday` - Jewish holiday and Sabbath calendar

**Key Dependencies:**
- None (standalone calendar)

**Used For:**
- Holiday dates and names
- Sabbath timing
- Premium day identification

**Critical Fields for AI Assistant:**
- `date` - Holiday/Sabbath date
- `name` - Holiday name (e.g., "Yom Kippur", "Sukkot I")
- `is_holiday` - True for actual holidays
- `is_shabbat` - True for weekly Sabbaths
- `start_time` - When holiday/Sabbath begins
- `end_time` - When holiday/Sabbath ends

**Special Notes:**
- Weekly Sabbaths are stored with `is_shabbat=True`
- Major holidays stored with `is_holiday=True`
- Times are precise (18 min before sunset, 42 min after sunset)
- All times in Israeli timezone (Asia/Jerusalem)

---

## Model Relationships

### Primary Relationships

```
Employee (1) ----< (N) Salary
    |
    |----< (N) WorkLog
    |              |
    |              |----< (N) DailyPayrollCalculation
    |                           |
    |<--------------------------+
    |
    |----< (N) MonthlyPayrollSummary
    |
    |----< (N) CompensatoryDay


Holiday (standalone)
    |
    | (referenced by date)
    |
    +----> DailyPayrollCalculation (via work_date)
```

### Foreign Key Details

**Employee Foreign Keys:**
- `Salary.employee` - Salary configuration for employee
- `WorkLog.employee` - Work shifts for employee
- `DailyPayrollCalculation.employee` - Payroll calculations for employee
- `MonthlyPayrollSummary.employee` - Monthly summaries for employee
- `CompensatoryDay.employee` - Earned compensatory days

**WorkLog Foreign Keys:**
- `DailyPayrollCalculation.worklog` - Links calculation to specific shift

**Reverse Relations:**
- `employee.salaries` - All salary configs (active + historical)
- `employee.work_logs` - All work shifts
- `employee.daily_payroll_calculations` - All daily calculations
- `employee.monthly_payroll_summaries` - All monthly summaries
- `worklog.payroll_calculations` - Calculations for this shift

---

## How to Use These Files

### For Backend Integration

1. **Copy the model files** to understand structure
2. **Import models** in your code:
   ```python
   from users.models import Employee
   from worktime.models import WorkLog
   from payroll.models import Salary, DailyPayrollCalculation
   from integrations.models import Holiday
   ```

3. **Query data** using Django ORM:
   ```python
   # Get employee with active salary
   employee = Employee.objects.select_related('user').get(id=13)
   active_salary = employee.salaries.filter(is_active=True).first()

   # Get work logs for period
   work_logs = WorkLog.objects.filter(
       employee=employee,
       check_in__gte=start_date,
       check_in__lte=end_date
   )

   # Get daily calculations
   daily_calcs = DailyPayrollCalculation.objects.filter(
       employee=employee,
       work_date__gte=start_date,
       work_date__lte=end_date
   )

   # Get holidays in period
   holidays = Holiday.objects.filter(
       date__gte=start_date,
       date__lte=end_date,
       is_holiday=True  # Exclude weekly Sabbaths
   )
   ```

### For External Systems (Non-Django)

If you're building a non-Django system:

1. **Database Connection:**
   - Connect directly to PostgreSQL
   - Table names follow Django convention: `appname_modelname`
     - `users_employee`
     - `worktime_worklog`
     - `payroll_salary`
     - `payroll_dailypayrollcalculation`
     - `integrations_holiday`

2. **Important Notes:**
   - Django auto-creates an `id` primary key (integer, auto-increment)
   - Many-to-One relations use `fieldname_id` column
   - DateTimeField stores timezone-aware timestamps
   - DecimalField stores exact decimal values
   - JSONField stores JSON as text (PostgreSQL JSONB)

3. **Example SQL Query:**
   ```sql
   -- Get employee with active salary
   SELECT e.*, s.*
   FROM users_employee e
   LEFT JOIN payroll_salary s ON s.employee_id = e.id AND s.is_active = true
   WHERE e.id = 13;

   -- Get work logs for date
   SELECT *
   FROM worktime_worklog
   WHERE employee_id = 13
     AND check_in::date = '2025-10-06'
     AND is_deleted = false;

   -- Get daily payroll calculation
   SELECT *
   FROM payroll_dailypayrollcalculation
   WHERE employee_id = 13
     AND work_date = '2025-10-06';

   -- Get holidays in October 2025
   SELECT *
   FROM integrations_holiday
   WHERE date >= '2025-10-01'
     AND date <= '2025-10-31'
     AND is_holiday = true
   ORDER BY date;
   ```

### For API Integration

If you're accessing via the Django API:

1. **Use the provided function:**
   ```python
   from ai_assistant.services.real_data import get_real_salary_data

   result = get_real_salary_data(employee_id=13, period="2025-10-06")
   ```

2. **Response contains all needed data:**
   - No need to query database directly
   - Data is pre-joined and enriched
   - See API_CONTRACT.md for format

---

## Field Type Reference

### Common Django Field Types in These Models

**String Fields:**
- `CharField` - Short text (max_length specified)
- `TextField` - Long text (unlimited length)
- `EmailField` - Email address with validation

**Numeric Fields:**
- `IntegerField` - Integer number
- `PositiveIntegerField` - Positive integer only
- `DecimalField` - Exact decimal (max_digits, decimal_places)

**Date/Time Fields:**
- `DateField` - Date only (YYYY-MM-DD)
- `DateTimeField` - Date and time with timezone
- `auto_now_add=True` - Set on creation
- `auto_now=True` - Update on every save

**Boolean Fields:**
- `BooleanField` - True/False

**Relation Fields:**
- `ForeignKey` - Many-to-One relationship
- `OneToOneField` - One-to-One relationship

**Special Fields:**
- `JSONField` - JSON data
- `ChoiceField` - Limited set of choices

### Decimal Precision

**Hours:**
- `max_digits=5, decimal_places=2`
- Range: 0.00 to 999.99 hours
- Precision: 0.01 hours (36 seconds)

**Currency:**
- `max_digits=10, decimal_places=2`
- Range: 0.00 to 99,999,999.99 ILS
- Precision: 0.01 ILS (1 Agora)

**Larger Currency (monthly totals):**
- `max_digits=12, decimal_places=2`
- Range: 0.00 to 9,999,999,999.99 ILS

---

## Migration Compatibility

### Recent Changes (Migration 0021)

If you have existing code that references old field names:

**Field Renames:**
```python
# OLD (deprecated)
sabbath_regular_hours
sabbath_overtime_hours_1
sabbath_overtime_hours_2
holiday_regular_hours
holiday_overtime_hours_1
holiday_overtime_hours_2

# NEW (current)
premium_day_regular_hours
premium_day_overtime_hours_1
premium_day_overtime_hours_2
is_sabbath  # flag to distinguish
is_holiday  # flag to distinguish
```

**Backward Compatibility:**
The system maintains backward compatibility in the API response, but database queries should use the new field names.

---

## Performance Tips

### Efficient Queries

**Good:**
```python
# Use select_related for foreign keys
employee = Employee.objects.select_related('user').get(id=13)

# Use prefetch_related for reverse relations
employees = Employee.objects.prefetch_related('salaries', 'work_logs').all()

# Filter on indexed fields
work_logs = WorkLog.objects.filter(employee_id=13, work_date='2025-10-06')
```

**Bad:**
```python
# N+1 query problem
for employee in Employee.objects.all():
    print(employee.salaries.all())  # Separate query for each employee

# Querying without indexes
work_logs = WorkLog.objects.filter(notes__contains='night')  # Slow
```

### Index Usage

All models have indexes on commonly queried fields:
- Foreign keys (automatic)
- Date fields (for range queries)
- Status flags (is_active, is_deleted)
- Composite indexes for common query patterns

---

## Summary Checklist

When working with AI Assistant data:

- [ ] Read DATABASE_SCHEMA.md for detailed model descriptions
- [ ] Review API_CONTRACT.md for data format
- [ ] Check ISRAELI_LABOR_LAW.md for business rules
- [ ] Copy relevant model files for reference
- [ ] Use select_related/prefetch_related for performance
- [ ] Filter on indexed fields when possible
- [ ] Handle timezone-aware datetimes correctly
- [ ] Use Decimal type for currency calculations
- [ ] Check both is_sabbath and is_holiday flags
- [ ] Use premium_day_* fields, not deprecated sabbath_*/holiday_* fields

---

## File Locations Summary

```
users/models.py             → Employee, EmployeeInvitation
worktime/models.py          → WorkLog
payroll/models.py           → Salary, DailyPayrollCalculation,
                               MonthlyPayrollSummary, CompensatoryDay
integrations/models.py      → Holiday
```

All files are located in:
`/backend/myhours-backend/[app_name]/models.py`

---

Last updated: January 2025
