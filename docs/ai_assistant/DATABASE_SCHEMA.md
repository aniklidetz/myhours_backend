# Database Schema for AI Assistant

This document describes the database models used by the AI Assistant module for salary explanation functionality.

## Overview

The AI Assistant retrieves data from four main Django apps:
- `users` - Employee information
- `worktime` - Work log records (shifts)
- `payroll` - Salary configurations and calculations
- `integrations` - Holiday calendar

## Core Models

### 1. Employee (users.models.Employee)

Stores employee personal and employment information.

**Key Fields:**
- `id` - Primary key
- `first_name` - Employee's first name (CharField, max 50)
- `last_name` - Employee's last name (CharField, max 50)
- `email` - Unique email address (EmailField)
- `phone` - Phone number in international format (CharField, max 20, nullable)
- `employment_type` - Type of employment (CharField)
  - Choices: `full_time`, `part_time`, `hourly`, `contract`
- `role` - Employee role (CharField)
  - Choices: `employee`, `manager`, `accountant`, `admin`, `hr`, `project_manager`
- `is_active` - Whether employee is currently active (BooleanField)
- `user` - Link to Django User account (ForeignKey, nullable)
- `created_at` - Record creation timestamp (DateTimeField)
- `updated_at` - Record update timestamp (DateTimeField)

**Deprecated Fields (for backward compatibility):**
- `hourly_rate` - Old hourly rate field (DecimalField, 8,2)
- `monthly_salary` - Old monthly salary field (DecimalField, 10,2)

Note: Current salary information is stored in the `Salary` model, not in Employee.

**Related Models:**
- `salaries` - Reverse relation to Salary model
- `work_logs` - Reverse relation to WorkLog model
- `daily_payroll_calculations` - Reverse relation to DailyPayrollCalculation
- `monthly_payroll_summaries` - Reverse relation to MonthlyPayrollSummary

**Indexes:**
- `email` - Unique index
- `is_active` - Filter index
- `role` - Filter index
- `employment_type` - Filter index
- `user` - Foreign key index
- `created_at` - Ordering index (descending)

**Constraints:**
- UNIQUE(email)
- UNIQUE(user, employment_type)

---

### 2. Salary (payroll.models.Salary)

Stores salary configuration for employees. Only one active salary per employee is allowed.

**Key Fields:**
- `id` - Primary key
- `employee` - Foreign key to Employee (CASCADE)
- `calculation_type` - Method of salary calculation (CharField)
  - Choices: `hourly`, `monthly`, `project`
- `hourly_rate` - Hourly pay rate (DecimalField, 6,2, nullable)
  - Required for `calculation_type='hourly'`
- `base_salary` - Monthly base salary (DecimalField, 10,2, nullable)
  - Required for `calculation_type='monthly'`
- `currency` - Currency code (CharField, max 3)
  - Choices: `ILS` (Israeli Shekel), `USD`, `EUR`
  - Default: `ILS`
- `is_active` - Whether this salary config is active (BooleanField)
  - Constraint: Only one active salary per employee
- `created_at` - Creation timestamp (DateTimeField)
- `updated_at` - Update timestamp (DateTimeField)

**Project-based fields:**
- `project_start_date` - Project start date (DateField, nullable)
- `project_end_date` - Project end date (DateField, nullable)
- `project_completed` - Project completion flag (BooleanField)

**Validation Rules:**
- `hourly` type: Must have `hourly_rate > 0`, must not have `base_salary`
- `monthly` type: Must have `base_salary > 0`, must not have `hourly_rate`
- `project` type: Must have start/end dates and either `base_salary` or `hourly_rate`

**Indexes:**
- `(employee, is_active)` - Composite index
- `employee` - Foreign key index
- `is_active` - Filter index
- `created_at` - Ordering index (descending)

**Constraints:**
- UNIQUE(employee) WHERE is_active=True

---

### 3. WorkLog (worktime.models.WorkLog)

Records individual work shifts with check-in/check-out times.

**Key Fields:**
- `id` - Primary key
- `employee` - Foreign key to Employee (CASCADE)
- `check_in` - Shift start time (DateTimeField)
- `check_out` - Shift end time (DateTimeField, nullable)
  - NULL indicates ongoing shift
- `break_minutes` - Break time in minutes (PositiveIntegerField)
  - Default: 0
- `notes` - Optional notes about the shift (TextField)
- `is_approved` - Manager approval flag (BooleanField)
  - Default: False
- `created_at` - Record creation timestamp (DateTimeField)
- `updated_at` - Record update timestamp (DateTimeField)

**Geolocation Fields:**
- `location_check_in` - Check-in location name (CharField, max 255, nullable)
- `location_check_out` - Check-out location name (CharField, max 255, nullable)
- `latitude_check_in` - Check-in GPS latitude (DecimalField, 9,6, nullable)
- `longitude_check_in` - Check-in GPS longitude (DecimalField, 9,6, nullable)
- `latitude_check_out` - Check-out GPS latitude (DecimalField, 9,6, nullable)
- `longitude_check_out` - Check-out GPS longitude (DecimalField, 9,6, nullable)

**Soft Delete Fields:**
- `is_deleted` - Soft delete flag (BooleanField)
  - Default: False
- `deleted_at` - Deletion timestamp (DateTimeField, nullable)
- `deleted_by` - Who deleted the record (ForeignKey to Employee, nullable)

**Business Logic:**
- Duration calculation: `check_out - check_in - break_minutes`
- Maximum shift duration: 16 hours
- No overlapping shifts for the same employee
- Only one active (unchecked-out) shift per employee

**Indexes:**
- `(employee, check_in)` - Composite index WHERE is_deleted=False
- `check_in` - Ordering index WHERE is_deleted=False
- `check_out` - Filter index WHERE is_deleted=False
- `(employee, check_in, check_out)` - Composite index WHERE is_deleted=False
- `is_approved` - Filter index WHERE is_deleted=False

**Constraints:**
- UNIQUE(employee) WHERE check_out IS NULL AND is_deleted=False

**Methods:**
- `get_total_hours()` - Calculate net work hours (duration - breaks)
- `get_overtime_hours()` - Calculate overtime using Israeli labor law
- `get_night_hours()` - Calculate hours worked 22:00-06:00

---

### 4. DailyPayrollCalculation (payroll.models.DailyPayrollCalculation)

**MOST IMPORTANT MODEL FOR AI ASSISTANT**

Stores calculated payroll data for individual shifts or daily summaries. This model contains the categorized hours and payment breakdowns used by the AI assistant.

**Key Fields:**
- `id` - Primary key
- `employee` - Foreign key to Employee (CASCADE)
- `work_date` - Date of work (DateField, indexed)
- `worklog` - Link to specific WorkLog (ForeignKey, nullable)
  - NULL for daily summary records
  - Non-NULL for shift-specific records

**Hours Breakdown:**

Regular hours:
- `regular_hours` - Standard work hours (DecimalField, 5,2)
  - Paid at 1.0x base rate

Overtime hours (weekday):
- `overtime_hours_1` - First 2 overtime hours (DecimalField, 5,2)
  - Paid at 1.25x base rate (125%)
- `overtime_hours_2` - Additional overtime hours (DecimalField, 5,2)
  - Paid at 1.50x base rate (150%)

Premium day hours (Sabbath OR Holiday - same payment logic):
- `premium_day_regular_hours` - Regular hours on premium days (DecimalField, 5,2)
  - Paid at 1.50x base rate (150%)
- `premium_day_overtime_hours_1` - First 2 OT hours on premium days (DecimalField, 5,2)
  - Paid at 1.75x base rate (175%)
- `premium_day_overtime_hours_2` - Additional OT hours on premium days (DecimalField, 5,2)
  - Paid at 2.00x base rate (200%)

Night shift hours:
- `night_hours` - Hours worked 22:00-06:00 (DecimalField, 5,2)
  - Diagnostic field, may have additional premium

**Payment Breakdown:**

Base pay components:
- `base_regular_pay` - Payment for regular hours (DecimalField, 10,2)
- `base_pay` - Total base payment (DecimalField, 12,2)
  - For hourly: `regular_pay + premium_day_regular_pay`
  - For monthly: proportional monthly salary (`(hours / 182) * base_salary`)

Computed property:
- `total_hours` - `regular_hours + overtime_hours_1 + overtime_hours_2 + premium_day_regular_hours + premium_day_overtime_hours_1 + premium_day_overtime_hours_2`

Bonus pay components:
- `bonus_overtime_pay_1` - Payment for first 2 OT hours at 125% (DecimalField, 10,2)
- `bonus_overtime_pay_2` - Payment for additional OT at 150% (DecimalField, 10,2)
- `bonus_premium_day_overtime_pay_1` - Payment for first 2 premium day OT at 175% (DecimalField, 10,2)
- `bonus_premium_day_overtime_pay_2` - Payment for additional premium day OT at 200% (DecimalField, 10,2)
- `bonus_pay` - Total bonus payment (DecimalField, 12,2)
  - Sum of all overtime and premium bonuses

Total payment:
- `total_gross_pay` - Total payment for this record (DecimalField, 12,2)
  - Formula: `base_pay + bonus_pay`
- `total_salary` - Total salary amount (DecimalField, 12,2)
  - Alias for total_gross_pay
- `total_pay` - DEPRECATED legacy field (DecimalField, 10,2)

**Special Circumstances:**
- `is_holiday` - Whether shift falls on a holiday (BooleanField)
- `is_sabbath` - Whether shift falls on Sabbath (BooleanField)
- `is_night_shift` - Whether shift includes night hours (BooleanField)
- `holiday_name` - Name of holiday if applicable (CharField, max 100, nullable)

**Metadata:**
- `calculation_details` - JSON field with detailed breakdown (JSONField)
- `calculated_by_service` - Service that performed calculation (CharField, max 50)
  - Default: "PayrollService"
- `proportional_monthly` - Proportional monthly salary portion (DecimalField, 12,2)
  - For monthly employees only
- `created_at` - Calculation timestamp (DateTimeField)
- `updated_at` - Last update timestamp (DateTimeField)

**Indexes:**
- `(employee, work_date)` - Composite index
- `work_date` - Filter index
- `worklog` - Foreign key index
- `created_at` - Ordering index

**Important Notes:**
1. Multiple records can exist for the same employee+date (one per shift)
2. Premium day logic is unified: Sabbath and Holiday use the same multipliers
3. Use `is_sabbath` and `is_holiday` flags to distinguish the type
4. The AI assistant primarily uses this model to explain salary calculations

---

### 5. Holiday (integrations.models.Holiday)

Calendar of Jewish holidays and Sabbaths (Saturdays) in Israel.

**Key Fields:**
- `id` - Primary key
- `date` - Holiday/Sabbath date (DateField, unique)
- `name` - Holiday name (CharField, max 100)
  - Examples: "Yom Kippur", "Sukkot I", "Shabbat"
- `is_holiday` - Flag for actual holidays (BooleanField)
  - True for major holidays (Sukkot, Passover, etc.)
- `is_shabbat` - Flag for weekly Sabbath (BooleanField)
  - True for regular Saturday Sabbaths
- `is_special_shabbat` - Flag for special Sabbaths (BooleanField)
- `start_time` - Holiday/Sabbath start time (DateTimeField, nullable)
  - Sabbath starts 18 minutes before sunset on Friday
  - Holidays start at specific times
- `end_time` - Holiday/Sabbath end time (DateTimeField, nullable)
  - Sabbath ends 42 minutes after sunset on Saturday

**Business Logic:**
- Sabbath occurs every Friday evening to Saturday evening
- Major holidays have specific start/end times
- Both holidays and Sabbaths use the same premium pay multipliers
- Timezone: All times are in Israeli timezone (Asia/Jerusalem)

**Indexes:**
- `date` - Unique index (descending order)

**Constraints:**
- UNIQUE(date)

**Usage in AI Assistant:**
- Provides context for why premium pay was applied
- Used to enrich WorkLog data with holiday information
- Helps AI explain salary calculations involving premium days

---

## Model Relationships

```
Employee (1) ----< (N) Salary
    |
    |----< WorkLog
    |         |
    |         |----< DailyPayrollCalculation
    |                     |
    |<--------------------+
    |
    |----< MonthlyPayrollSummary


Holiday (standalone calendar)
    |
    | (referenced by date in payroll calculations)
    |
    +----> DailyPayrollCalculation (via is_holiday flag)
```

## Data Flow for AI Assistant

1. **Input:** Employee ID, Period (date or month)

2. **Data Retrieval:**
   - Get Employee record
   - Get active Salary configuration
   - Get WorkLog records for period
   - Get DailyPayrollCalculation records (contains calculated hours + payments)
   - Get Holiday records for period

3. **Data Enrichment:**
   - Match WorkLog with DailyPayrollCalculation by date
   - Add holiday information (is_holiday, holiday_name) to each shift
   - Add premium day hours breakdown (regular, OT tier 1, OT tier 2)

4. **Output to AI:**
   - Employee info (name, role, employment type)
   - Salary config (hourly_rate or base_salary, currency)
   - Enriched work logs (shift times + holiday flags + hours breakdown)
   - Holiday calendar (names, times)
   - Sabbath calendar (times)

5. **AI Processing:**
   - Analyzes hours worked
   - Identifies premium days (Sabbath/Holiday)
   - Applies Israeli labor law multipliers
   - Explains salary calculation in natural language

## Important Business Rules

### Overtime Calculation (Israeli Labor Law)

**Daily Norm:**
- Regular day: 8.6 hours
- Night shift (2+ hours between 22:00-06:00): 7 hours

**Overtime Tiers:**
- First 2 hours: 1.25x multiplier (125%)
- Additional hours: 1.50x multiplier (150%)

### Premium Day Calculation (Sabbath/Holiday)

**All hours on premium days:**
- Regular hours (up to daily norm): 1.50x multiplier (150%)
- First 2 OT hours: 1.75x multiplier (175%)
- Additional OT hours: 2.00x multiplier (200%)

### Monthly Employee Special Logic

**Base Salary:**
- Calculated proportionally: `(hours_worked / 182) * monthly_base_salary`
- 182 = average monthly work hours in Israel

**Bonuses:**
- All overtime and premium day work paid as bonuses
- Bonuses added on top of proportional base

### Currency

- Default: ILS (Israeli Shekel)
- Symbol: ₪
- All calculations in the database use ILS

## Migration Notes

### Field Renames (Migration 0021)

The following fields were renamed to unify Sabbath and Holiday payment logic:

**Old names (deprecated):**
- `sabbath_regular_hours` → `premium_day_regular_hours`
- `sabbath_overtime_hours_1` → `premium_day_overtime_hours_1`
- `sabbath_overtime_hours_2` → `premium_day_overtime_hours_2`
- `holiday_regular_hours` → `premium_day_regular_hours`
- `holiday_overtime_hours_1` → `premium_day_overtime_hours_1`
- `holiday_overtime_hours_2` → `premium_day_overtime_hours_2`
- `bonus_sabbath_overtime_pay_1` → `bonus_premium_day_overtime_pay_1`
- `bonus_sabbath_overtime_pay_2` → `bonus_premium_day_overtime_pay_2`
- `bonus_holiday_overtime_pay_1` → `bonus_premium_day_overtime_pay_1`
- `bonus_holiday_overtime_pay_2` → `bonus_premium_day_overtime_pay_2`

**Reason for unification:**
Both Sabbath and Holiday work use identical payment multipliers according to Israeli labor law, so they were merged into a single "premium day" category. The `is_sabbath` and `is_holiday` boolean flags distinguish the type.

## Database Performance Considerations

### Indexes

Critical indexes for AI Assistant queries:
- `DailyPayrollCalculation(employee, work_date)` - Primary lookup
- `WorkLog(employee, check_in)` - Shift retrieval
- `Holiday(date)` - Holiday lookup
- `Salary(employee, is_active)` - Active salary config

### Query Optimization

The AI Assistant uses `select_related()` and `prefetch_related()` to minimize database queries:
- Employee with active Salary
- WorkLog with related DailyPayrollCalculation
- Bulk Holiday lookups for period

### Soft Deletes

WorkLog uses soft delete (is_deleted flag). Default manager filters deleted records automatically. Use `WorkLog.all_objects` to include deleted records if needed.
