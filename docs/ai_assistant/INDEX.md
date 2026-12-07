# AI Assistant Documentation Index

Complete documentation package for external developers working with the MyHours AI Assistant module.

## Document Overview

This documentation package contains 5 comprehensive documents (70+ pages total) covering database schema, API contracts, business rules, and integration guides.

## Quick Start

**For new developers:**
1. Start with README.md (overview and quick examples)
2. Read DATABASE_SCHEMA.md (understand the data model)
3. Review API_CONTRACT.md (learn the API format)
4. Study ISRAELI_LABOR_LAW.md (understand calculation rules)

**For specific tasks:**
- Database queries → DATABASE_SCHEMA.md + MODEL_FILES.md
- API integration → API_CONTRACT.md
- Calculation logic → ISRAELI_LABOR_LAW.md
- Quick reference → README.md

## Files in This Package

### 1. README.md (11 KB)

**Overview and Quick Start Guide**

Contents:
- System architecture
- Data flow explanation
- Common scenarios with examples
- Quick reference for multipliers
- Troubleshooting guide
- Important database fields summary

Use this file for:
- Understanding the overall system
- Finding quick examples
- Getting oriented before diving deeper
- Troubleshooting common issues

Key sections:
- Common Scenarios (6 detailed examples)
- Important Database Fields
- Migration History
- Quick Reference

### 2. DATABASE_SCHEMA.md (15 KB)

**Complete Database Schema Documentation**

Contents:
- Detailed model descriptions
- Field-by-field documentation
- Relationships and constraints
- Indexes and performance notes
- Business rules
- Migration notes

Use this file for:
- Understanding database structure
- Writing database queries
- Planning schema changes
- Understanding field constraints

Models documented:
- Employee (users app)
- Salary (payroll app)
- WorkLog (worktime app)
- DailyPayrollCalculation (payroll app) - MOST IMPORTANT
- Holiday (integrations app)
- MonthlyPayrollSummary (payroll app)
- CompensatoryDay (payroll app)

Key sections:
- Field types and constraints
- Index strategies
- Relationship diagrams
- Data flow for AI Assistant

### 3. API_CONTRACT.md (17 KB)

**API Interface Specification**

Contents:
- Function signature
- Request/response format
- Field descriptions
- Example requests and responses
- Error handling
- Timezone information

Use this file for:
- Integrating with the API
- Understanding response structure
- Testing API calls
- Handling edge cases

Key sections:
- Response Structure (detailed breakdown)
- Example Responses (2 complete examples)
- Payment Multipliers Reference
- Error Handling

Response sections documented:
- employee_info
- period
- raw_work_logs
- shabbat_info
- holiday_info
- summary
- earnings

### 4. ISRAELI_LABOR_LAW.md (15 KB)

**Business Rules and Calculation Logic**

Contents:
- Israeli labor law overview
- Overtime calculation rules
- Premium day (Sabbath/Holiday) rules
- Night shift rules
- Monthly employee special logic
- Detailed calculation examples

Use this file for:
- Understanding payment multipliers
- Implementing calculation logic
- Verifying calculation accuracy
- Explaining calculations to users

Key sections:
- Regular Work Hours (8-hour daily norm)
- Overtime Calculation (125%, 150%)
- Premium Days (150%, 175%, 200%)
- Monthly Employees (proportional salary)
- Night Shift Rules (7-hour daily norm)

Examples provided:
- 12+ detailed calculation examples
- Weekday vs premium day comparisons
- Hourly vs monthly employee examples
- Simple to complex scenarios

### 5. MODEL_FILES.md (11 KB)

**Guide to Django Model Files**

Contents:
- List of required model files
- Model relationships
- Usage examples (Django ORM and SQL)
- Field type reference
- Performance tips

Use this file for:
- Locating model files
- Understanding model relationships
- Writing efficient queries
- Non-Django integration

Key sections:
- Model file locations
- Relationship diagrams
- Query examples (ORM and SQL)
- Field type reference
- Performance tips

Files documented:
- users/models.py
- worktime/models.py
- payroll/models.py
- integrations/models.py

## File Locations

All documentation files are located in:
```
/backend/myhours-backend/docs/ai_assistant/
```

Files:
```
README.md                - Overview and quick start
DATABASE_SCHEMA.md       - Complete database schema
API_CONTRACT.md          - API interface specification
ISRAELI_LABOR_LAW.md     - Business rules and calculations
MODEL_FILES.md           - Django model file guide
INDEX.md                 - This file
```

## Related Source Code Files

### Model Files (copy these to external developer)

```
users/models.py              - Employee, EmployeeInvitation
worktime/models.py           - WorkLog
payroll/models.py            - Salary, DailyPayrollCalculation,
                                MonthlyPayrollSummary, CompensatoryDay
integrations/models.py       - Holiday
```

### Service Files (for reference)

```
ai_assistant/services/real_data.py  - Main API function
payroll/services/payroll_service.py - Calculation engine
payroll/services/strategies/enhanced.py - Enhanced calculation strategy
```

## Key Concepts Reference

### Premium Days
Unified term for Sabbath and holidays. Both use the same payment multipliers:
- Regular hours: 150%
- Overtime tier 1: 175%
- Overtime tier 2: 200%

### Daily Norm
Standard work hours before overtime:
- Regular shift: 8.6 hours
- Night shift (2+ hours during 22:00-06:00): 7 hours

### Overtime Tiers
Weekday overtime:
- Tier 1: First 2 hours at 125%
- Tier 2: Additional hours at 150%

Premium day overtime:
- Tier 1: First 2 hours at 175%
- Tier 2: Additional hours at 200%

### Employee Types
Hourly employees:
- Paid per hour worked
- Base rate × hours = payment

Monthly employees:
- Fixed base salary ÷ 182 hours = effective rate
- Proportional base: (hours / 182) × base_salary
- Overtime and premium work paid as bonuses

### Night Shifts
Shifts with 2+ hours between 22:00-06:00:
- Daily norm reduced to 7 hours
- Overtime calculated from 7 hours

## Integration Paths

### Option 1: Use Django API (Recommended)

```python
from ai_assistant.services.real_data import get_real_salary_data

result = get_real_salary_data(employee_id=13, period="2025-10-06")
# Returns complete enriched data
# See API_CONTRACT.md for format
```

Benefits:
- Pre-enriched data
- Handles all calculations
- Timezone handling
- Error handling

### Option 2: Direct Database Access

```sql
-- Example: Get work log with calculations
SELECT
    w.id,
    w.check_in,
    w.check_out,
    d.regular_hours,
    d.premium_day_regular_hours,
    d.total_gross_pay,
    d.is_holiday,
    d.holiday_name
FROM worktime_worklog w
LEFT JOIN payroll_dailypayrollcalculation d
    ON d.worklog_id = w.id
WHERE w.employee_id = 13
    AND w.check_in::date = '2025-10-06'
    AND w.is_deleted = false;
```

Benefits:
- No Django dependency
- Direct SQL queries
- Custom aggregations

Requirements:
- PostgreSQL connection
- Understanding of Django conventions
- Manual timezone handling

### Option 3: REST API (if available)

Check with MyHours team for REST API endpoints.

## Common Use Cases

### Use Case 1: Explain Single Shift Salary

Files needed:
- API_CONTRACT.md (response format)
- ISRAELI_LABOR_LAW.md (calculation rules)

Steps:
1. Call API with employee_id and date
2. Check raw_work_logs for shift details
3. Check is_holiday or is_sabbath flags
4. Apply correct multipliers
5. Generate explanation

### Use Case 2: Monthly Salary Breakdown

Files needed:
- API_CONTRACT.md (summary and earnings)
- ISRAELI_LABOR_LAW.md (monthly employee logic)

Steps:
1. Call API with employee_id and month
2. Use summary section for totals
3. Use earnings section for breakdown
4. Explain proportional base calculation
5. Explain bonus calculations

### Use Case 3: Verify Calculation Accuracy

Files needed:
- DATABASE_SCHEMA.md (field definitions)
- ISRAELI_LABOR_LAW.md (calculation formulas)

Steps:
1. Get DailyPayrollCalculation record
2. Check hours breakdown
3. Apply multipliers manually
4. Compare with stored amounts
5. Investigate discrepancies

### Use Case 4: Build Custom Reports

Files needed:
- DATABASE_SCHEMA.md (schema and indexes)
- MODEL_FILES.md (query examples)

Steps:
1. Identify required data
2. Plan efficient queries using indexes
3. Use select_related/prefetch_related
4. Aggregate as needed
5. Format for presentation

## Validation Checklist

When implementing salary calculations:

Data retrieval:
- [ ] Employee exists and is active
- [ ] Active salary configuration found
- [ ] Work logs retrieved for correct period
- [ ] DailyPayrollCalculation records available
- [ ] Holiday/Sabbath data loaded

Calculation verification:
- [ ] Identified premium days (Sabbath/Holiday)
- [ ] Applied correct daily norm (8 or 7 hours)
- [ ] Calculated overtime tiers correctly
- [ ] Used correct multipliers
- [ ] Handled monthly employees properly

Output validation:
- [ ] All monetary values in ILS
- [ ] Decimal precision (2 places)
- [ ] Timezone handled correctly (Asia/Jerusalem)
- [ ] Premium day context explained
- [ ] Total matches expected amount

## Support Information

### Documentation Issues

If documentation is unclear or incomplete:
1. Check related documents (cross-references)
2. Review source code (model files)
3. Contact MyHours development team

### Technical Issues

For bugs or unexpected behavior:
1. Verify against DATABASE_SCHEMA.md
2. Check calculation against ISRAELI_LABOR_LAW.md
3. Review API response format in API_CONTRACT.md
4. Contact MyHours development team

### Feature Requests

For new features or enhancements:
1. Document current behavior
2. Describe desired behavior
3. Provide use cases
4. Contact MyHours product team

## Version History

- v1.0 (January 2025) - Initial documentation package
- Migration 0021 - Premium day unification (Sabbath/Holiday)

## Document Statistics

Total documentation size: ~70 KB (70,000+ words)
- README.md: 11 KB
- DATABASE_SCHEMA.md: 15 KB
- API_CONTRACT.md: 17 KB
- ISRAELI_LABOR_LAW.md: 15 KB
- MODEL_FILES.md: 11 KB

Total pages (printed): ~100 pages

## License and Confidentiality

This documentation is proprietary to MyHours system.
Internal use only.
All rights reserved.

---

**Quick Navigation:**

- [Overview](README.md)
- [Database Schema](DATABASE_SCHEMA.md)
- [API Contract](API_CONTRACT.md)
- [Business Rules](ISRAELI_LABOR_LAW.md)
- [Model Files](MODEL_FILES.md)
- [Index](INDEX.md) (this file)

Last updated: January 27, 2025
