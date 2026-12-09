# AI Assistant Documentation

This directory contains comprehensive documentation for the MyHours AI Assistant module, which provides natural language explanations of salary calculations.

## Overview

The AI Assistant is an intelligent system that analyzes employee work logs and explains salary calculations in natural language. It retrieves data from the Django backend, processes it using Israeli labor law rules, and generates detailed explanations using AWS Bedrock.

## Architecture

```
Employee/Manager
      |
      v
  Frontend UI
      |
      v
AWS Lambda Function (AI Assistant)
      |
      v
Django Backend (MyHours)
      |
      v
PostgreSQL Database
```

**Components:**

1. **Django Backend** (`ai_assistant/services/real_data.py`)
   - Retrieves employee data
   - Fetches work logs
   - Enriches data with payroll calculations
   - Provides holiday/Sabbath context

2. **Lambda Function** (AWS)
   - Receives salary explanation requests
   - Calls Django backend API
   - Processes data with AI (AWS Bedrock)
   - Returns natural language explanation

3. **Frontend UI**
   - Displays salary breakdown
   - Shows AI explanations
   - Allows users to ask questions

## Documentation Files

### 1. DATABASE_SCHEMA.md

Complete database schema documentation including:
- Employee model
- Salary model
- WorkLog model
- DailyPayrollCalculation model (most important for AI)
- Holiday model
- Relationships and indexes
- Business rules and constraints

**Use this when:**
- Understanding database structure
- Writing queries
- Planning new features
- Debugging data issues

### 2. API_CONTRACT.md

API contract between Django and Lambda function:
- Request/response format
- Field descriptions
- Example requests and responses
- Error handling
- Timezone information

**Use this when:**
- Integrating with the API
- Understanding data flow
- Implementing the Lambda function
- Testing API responses

### 3. ISRAELI_LABOR_LAW.md

Israeli labor law rules and calculation examples:
- Overtime calculation (125%, 150%)
- Premium day calculation (Sabbath/Holiday at 150%, 175%, 200%)
- Night shift rules (7-hour daily norm)
- Monthly employee special logic
- Detailed calculation examples

**Use this when:**
- Understanding payment multipliers
- Implementing calculation logic
- Explaining calculations to users
- Verifying calculation accuracy

### 4. README.md (this file)

Overview and guide to using the documentation.

## Quick Start

### For Backend Developers

1. Read DATABASE_SCHEMA.md to understand the data model
2. Review API_CONTRACT.md for API integration
3. Check ISRAELI_LABOR_LAW.md for business rules

### For Frontend Developers

1. Review API_CONTRACT.md for response format
2. Check ISRAELI_LABOR_LAW.md for terminology
3. Use example responses for testing

### For AI/Lambda Developers

1. Study API_CONTRACT.md for input data
2. Review ISRAELI_LABOR_LAW.md for calculation rules
3. Use DATABASE_SCHEMA.md for context

## Key Concepts

### Premium Days

"Premium days" is a unified term for Sabbath and holidays:
- Both use the same payment multipliers
- Stored with `premium_day_*` fields in database
- Distinguished by `is_sabbath` and `is_holiday` flags

### Overtime Tiers

Weekday overtime has two tiers:
- Tier 1: First 2 hours at 125%
- Tier 2: Additional hours at 150%

Premium day overtime has two tiers:
- Tier 1: First 2 hours at 175%
- Tier 2: Additional hours at 200%

### Monthly vs Hourly Employees

**Hourly employees:**
- Paid per hour worked
- Base rate × hours = payment

**Monthly employees:**
- Fixed base salary divided by 182 hours
- Proportional base: (hours / 182) × base_salary
- Overtime and premium work paid as bonuses

### Night Shifts

Shifts with 2+ hours between 22:00-06:00:
- Daily norm reduced from 8 to 7 hours
- Overtime calculated from 7 hours instead of 8

## Data Flow

### Step 1: Request
User requests salary explanation for a period

### Step 2: Data Retrieval (Django)
```python
from ai_assistant.services.real_data import get_real_salary_data

data = get_real_salary_data(employee_id=13, period="2025-10-06")
```

### Step 3: Data Structure
```python
{
    "employee_info": {...},     # Who
    "period": "2025-10-06",     # When
    "raw_work_logs": [...],     # What (shifts)
    "holiday_info": {...},      # Context (holidays)
    "shabbat_info": {...},      # Context (Sabbaths)
    "summary": {...},           # Totals
    "earnings": {...}           # Breakdown
}
```

### Step 4: AI Processing (Lambda)
- Analyzes work logs
- Identifies premium days
- Applies correct multipliers
- Generates explanation

### Step 5: Response
Natural language explanation with:
- Shift details (times, hours)
- Holiday/Sabbath context
- Calculation breakdown
- Final total

## Common Scenarios

### Scenario 1: Regular Weekday Shift

```
Date: Monday, 8 hours
Calculation:
- 8 hours × 120 ILS × 1.0 = 960 ILS
```

### Scenario 2: Weekday with Overtime

```
Date: Tuesday, 10 hours
Calculation:
- 8 hours × 120 ILS × 1.0 = 960 ILS (regular)
- 2 hours × 120 ILS × 1.25 = 300 ILS (OT tier 1)
- Total: 1,260 ILS
```

### Scenario 3: Sabbath Work

```
Date: Saturday, 8 hours
Calculation:
- 8 hours × 120 ILS × 1.5 = 1,440 ILS (premium regular)
- Total: 1,440 ILS
```

### Scenario 4: Holiday with Overtime

```
Date: Yom Kippur, 10 hours
Calculation:
- 8 hours × 120 ILS × 1.5 = 1,440 ILS (premium regular)
- 2 hours × 120 ILS × 1.75 = 420 ILS (premium OT tier 1)
- Total: 1,860 ILS
```

### Scenario 5: Night Shift

```
Date: Wednesday, 22:00-06:00 (8 hours)
Calculation:
- Daily norm: 7 hours (night shift)
- 7 hours × 120 ILS × 1.0 = 840 ILS (regular)
- 1 hour × 120 ILS × 1.25 = 150 ILS (OT tier 1)
- Total: 990 ILS
```

### Scenario 6: Holiday Night Shift with Overtime

```
Date: Sukkot, 22:00-06:00 (8 hours)
Calculation:
- Daily norm: 7 hours (night shift)
- 7 hours × 120 ILS × 1.5 = 1,260 ILS (premium regular)
- 1 hour × 120 ILS × 1.75 = 210 ILS (premium OT tier 1)
- Total: 1,470 ILS
```

## Important Database Fields

### DailyPayrollCalculation (Key Model)

**Hour Categories:**
- `regular_hours` - Standard hours at 1.0x
- `overtime_hours_1` - First 2 OT at 1.25x
- `overtime_hours_2` - Additional OT at 1.50x
- `premium_day_regular_hours` - Premium regular at 1.50x
- `premium_day_overtime_hours_1` - Premium OT tier 1 at 1.75x
- `premium_day_overtime_hours_2` - Premium OT tier 2 at 2.00x
- `night_hours` - Hours during 22:00-06:00

**Payment Fields:**
- `base_pay` - Base payment (regular hours × rate)
- `bonus_pay` - All overtime and premium bonuses
- `total_gross_pay` - Total payment (base + bonus)

**Context Flags:**
- `is_holiday` - True if work date is a holiday
- `is_sabbath` - True if work date is Sabbath
- `is_night_shift` - True if shift has 2+ hours during 22:00-06:00
- `holiday_name` - Name of holiday (e.g., "Yom Kippur")

## Migration History

### Migration 0021 (Premium Day Unification)

**What changed:**
- Unified `sabbath_*` and `holiday_*` fields into `premium_day_*`
- Both Sabbath and holidays now use the same field names
- Added `is_sabbath` and `is_holiday` flags to distinguish

**Why:**
- Sabbath and holidays use identical payment multipliers
- Reduced code duplication
- Simplified calculations

**Old fields (deprecated):**
```
sabbath_regular_hours → premium_day_regular_hours
sabbath_overtime_hours_1 → premium_day_overtime_hours_1
sabbath_overtime_hours_2 → premium_day_overtime_hours_2
holiday_regular_hours → premium_day_regular_hours
holiday_overtime_hours_1 → premium_day_overtime_hours_1
holiday_overtime_hours_2 → premium_day_overtime_hours_2
```

**New fields:**
```
premium_day_regular_hours (for both Sabbath and Holiday)
premium_day_overtime_hours_1 (for both Sabbath and Holiday)
premium_day_overtime_hours_2 (for both Sabbath and Holiday)
is_sabbath (flag to indicate Sabbath)
is_holiday (flag to indicate Holiday)
```

## Testing

### Test Data

The system includes test data for:
- Multiple employees (hourly and monthly)
- Various shift types (regular, night, overtime)
- Sabbath work
- Holiday work (Sukkot, Yom Kippur, etc.)

### Example Test Employee

```python
Employee: Yosef Abramov (ID: 13)
Employment: Hourly
Hourly rate: 120 ILS
Test shift: 2025-10-06 (Sukkot holiday)
  - 22:00-06:00 (8 hours, night shift)
  - Expected: 1,470 ILS
```

### Verification

To verify calculations:
1. Identify shift type (regular/night)
2. Determine daily norm (8 or 7 hours)
3. Check for premium day (Sabbath/Holiday)
4. Apply correct multipliers
5. Sum all components

## Troubleshooting

### Issue: Wrong payment amount

**Check:**
1. Is the date a Sabbath or holiday?
2. Is it a night shift (2+ hours during 22:00-06:00)?
3. Are overtime tiers calculated correctly?
4. Is the employee hourly or monthly?

### Issue: Missing holiday information

**Check:**
1. Is holiday data in the Holiday table?
2. Is `is_holiday` flag set correctly?
3. Is `holiday_name` populated?

### Issue: Night shift not detected

**Check:**
1. Does shift have 2+ hours between 22:00-06:00?
2. Is `is_night_shift` flag set?
3. Is daily norm reduced to 7 hours?

## API Endpoints

The AI Assistant exposes REST endpoints under `/api/v1/ai-assistant/` and internal data helpers:

1. **HTTP Endpoints (`ai_assistant/urls.py`):**
   - `POST /api/v1/ai-assistant/explain/` — Authenticated endpoint returning a natural language salary explanation for the logged-in employee. Returns `404` if the user has no linked `Employee` profile.
   - `GET /api/v1/ai-assistant/health/` — Public health check endpoint.
   - `GET /api/v1/ai-assistant/test/` — Interactive local demo page (**DEBUG mode only**; returns `404` when `DEBUG=False` so auth tokens are never exposed in production).

2. **Internal Django function:**
   ```python
   from ai_assistant.services.real_data import get_real_salary_data
   data = get_real_salary_data(employee_id, period)
   ```

## Performance Considerations

### Caching

DailyPayrollCalculation records are cached to improve performance:
- Calculations are expensive (critical points algorithm)
- Cache is invalidated when work logs change
- Redis cache for fast access

### Query Optimization

The system uses:
- `select_related()` for foreign keys
- `prefetch_related()` for reverse relations
- Indexed queries for date ranges
- Partial indexes for active records

### Scalability

Current implementation handles:
- Thousands of employees
- Millions of work log records
- Real-time calculations
- Concurrent requests

## Security Considerations

### Authentication

- API requires authenticated user
- Employee can only see own data
- Managers/accountants can see all data

### Data Privacy

- Sensitive salary information
- GDPR/privacy compliance
- Audit logging for access

## Future Enhancements

Potential improvements:
1. Real-time explanations as shifts are logged
2. Predictive salary estimates
3. Comparative analysis (month-to-month)
4. Multi-language support (Hebrew, Arabic, English)
5. Voice-based explanations
6. Mobile app integration

## Support and Contact

For questions or issues:
- Backend: Check DATABASE_SCHEMA.md
- API: Check API_CONTRACT.md
- Calculations: Check ISRAELI_LABOR_LAW.md
- Bug reports: Internal issue tracker

## Version Information

- Documentation version: 1.1
- Last updated: December 2026
- MyHours version: 2.0
- Django version: 5.1.12
- Python version: 3.11+ / 3.13

## License

Internal documentation for MyHours system.
All rights reserved.

---

**Quick Reference:**

- Database: See DATABASE_SCHEMA.md
- API: See API_CONTRACT.md
- Business Rules: See ISRAELI_LABOR_LAW.md
- Examples: This file (README.md)
