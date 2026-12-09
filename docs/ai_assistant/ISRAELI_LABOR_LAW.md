# Israeli Labor Law - Payroll Calculation Rules

This document explains the Israeli labor law rules implemented in the MyHours payroll system.

## Overview

The Israeli labor law (Hours of Work and Rest Law, 1951) defines how employees should be compensated for different types of work. The MyHours system implements these rules with precise calculation algorithms.

---

## 1. Regular Work Hours

### Daily Work Norm

**Standard Day:**
- Regular work day: 8.6 hours
- Payment: Base hourly rate (1.0x multiplier)

**Night Shift:**
- Definition: A shift with 2 or more hours between 22:00 and 06:00
- Daily norm: 7 hours (reduced by 1 hour)
- Payment: Base hourly rate (1.0x multiplier)
- Rationale: Night work is more demanding, so the threshold for overtime is lower

**Weekly Work Norm:**
- Standard work week: 42 hours (6 days)
- 5-day work week: Typically 40-43 hours

---

## 2. Overtime Calculation

### Weekday Overtime

Overtime is calculated based on hours worked beyond the daily norm.

**Formula:**
```
overtime_hours = max(0, total_hours - daily_norm)
```

**Daily Norm:**
- Regular shift: 8.6 hours
- Night shift (2+ hours during 22:00-06:00): 7 hours

**Overtime Tiers:**

Tier 1 (First 2 hours):
- Multiplier: 1.25x (125% of base rate)
- Example: If base rate is 100 ILS/hour, overtime tier 1 is 125 ILS/hour

Tier 2 (Additional hours):
- Multiplier: 1.50x (150% of base rate)
- Example: If base rate is 100 ILS/hour, overtime tier 2 is 150 ILS/hour

**Example 1: Regular Shift, 10 Hours**
```
Daily norm: 8.6 hours
Total hours: 10 hours
Overtime: 10 - 8.6 = 1.4 hours

Payment:
- Regular: 8.6 hours × 100 ILS × 1.0 = 860 ILS
- OT Tier 1: 1.4 hours × 100 ILS × 1.25 = 175 ILS
- Total: 1,035 ILS
```

**Example 2: Night Shift, 10 Hours**
```
Daily norm: 7 hours (night shift)
Total hours: 10 hours
Overtime: 10 - 7 = 3 hours

Payment:
- Regular: 7 hours × 100 ILS × 1.0 = 700 ILS
- OT Tier 1: 2 hours × 100 ILS × 1.25 = 250 ILS
- OT Tier 2: 1 hour × 100 ILS × 1.50 = 150 ILS
- Total: 1,100 ILS
```

**Example 3: Regular Shift, 12 Hours**
```
Daily norm: 8.6 hours
Total hours: 12 hours
Overtime: 12 - 8.6 = 3.4 hours

Payment:
- Regular: 8.6 hours × 100 ILS × 1.0 = 860 ILS
- OT Tier 1: 2 hours × 100 ILS × 1.25 = 250 ILS
- OT Tier 2: 1.4 hours × 100 ILS × 1.50 = 210 ILS
- Total: 1,320 ILS
```

---

## 3. Premium Days (Sabbath and Holidays)

### What are Premium Days?

Premium days include:
1. Weekly Sabbath (Shabbat) - Friday evening to Saturday evening
2. Jewish holidays (Rosh Hashanah, Yom Kippur, Sukkot, Passover, etc.)

**Important:** Both Sabbath and holidays use the same payment multipliers. In the database, they are stored with a unified "premium_day" designation, but flagged separately with `is_sabbath` and `is_holiday` for context.

### Sabbath (Shabbat) Timing

**Start:**
- 18 minutes before sunset on Friday
- Example: If sunset is 18:15, Sabbath starts at 17:57

**End:**
- 42 minutes after sunset on Saturday
- Example: If sunset is 19:10, Sabbath ends at 19:52

**Why these specific times?**
- 18 minutes before sunset: Traditional Jewish custom to ensure Sabbath begins before actual sunset
- 42 minutes after sunset: Ensuring Sabbath has ended and stars are visible (Havdalah)

### Premium Day Payment Multipliers

All work on Sabbath or holidays uses enhanced multipliers:

**Regular Hours (up to daily norm):**
- Multiplier: 1.50x (150% of base rate)
- Example: If base rate is 100 ILS/hour, premium day regular is 150 ILS/hour

**Overtime Tier 1 (first 2 hours beyond daily norm):**
- Multiplier: 1.75x (175% of base rate)
- Example: If base rate is 100 ILS/hour, premium day OT tier 1 is 175 ILS/hour

**Overtime Tier 2 (additional hours):**
- Multiplier: 2.00x (200% of base rate)
- Example: If base rate is 100 ILS/hour, premium day OT tier 2 is 200 ILS/hour

### Premium Day Calculation Examples

**Example 1: Sabbath Work, 8 Hours**
```
Daily norm: 8.6 hours
Total hours worked: 8 hours
Overtime: 0 hours (under daily norm)

Payment:
- Premium regular: 8 hours × 100 ILS × 1.50 = 1,200 ILS
- Total: 1,200 ILS

Comparison to weekday:
- Weekday: 8 hours × 100 ILS × 1.0 = 800 ILS
- Premium bonus: 400 ILS extra
```

**Example 2: Holiday Work, 10 Hours**
```
Daily norm: 8.6 hours
Total hours worked: 10 hours
Overtime: 10 - 8.6 = 1.4 hours

Payment:
- Premium regular: 8.6 hours × 100 ILS × 1.50 = 1,290 ILS
- Premium OT Tier 1: 1.4 hours × 100 ILS × 1.75 = 245 ILS
- Total: 1,535 ILS

Comparison to weekday:
- Weekday regular: 8.6 hours × 100 ILS × 1.0 = 860 ILS
- Weekday OT: 1.4 hours × 100 ILS × 1.25 = 175 ILS
- Weekday total: 1,035 ILS
- Premium bonus: 500 ILS extra
```

**Example 3: Sabbath Night Shift, 10 Hours**
```
Daily norm: 7 hours (night shift)
Total hours worked: 10 hours
Overtime: 10 - 7 = 3 hours

Payment:
- Premium regular: 7 hours × 100 ILS × 1.50 = 1,050 ILS
- Premium OT Tier 1: 2 hours × 100 ILS × 1.75 = 350 ILS
- Premium OT Tier 2: 1 hour × 100 ILS × 2.00 = 200 ILS
- Total: 1,600 ILS

Comparison to weekday:
- Weekday regular: 7 hours × 100 ILS × 1.0 = 700 ILS
- Weekday OT Tier 1: 2 hours × 100 ILS × 1.25 = 250 ILS
- Weekday OT Tier 2: 1 hour × 100 ILS × 1.50 = 150 ILS
- Weekday total: 1,100 ILS
- Premium bonus: 500 ILS extra
```

**Example 4: Holiday Work, 12 Hours**
```
Daily norm: 8.6 hours
Total hours worked: 12 hours
Overtime: 12 - 8.6 = 3.4 hours

Payment:
- Premium regular: 8.6 hours × 100 ILS × 1.50 = 1,290 ILS
- Premium OT Tier 1: 2 hours × 100 ILS × 1.75 = 350 ILS
- Premium OT Tier 2: 1.4 hours × 100 ILS × 2.00 = 280 ILS
- Total: 1,920 ILS

Comparison to weekday:
- Weekday regular: 8.6 hours × 100 ILS × 1.0 = 860 ILS
- Weekday OT Tier 1: 2 hours × 100 ILS × 1.25 = 250 ILS
- Weekday OT Tier 2: 1.4 hours × 100 ILS × 1.50 = 210 ILS
- Weekday total: 1,320 ILS
- Premium bonus: 600 ILS extra
```

---

## 4. Monthly Employees

Monthly employees have a fixed base salary but receive overtime and premium day bonuses.

### Base Salary Calculation

**Standard Monthly Hours:**
- 182 hours per month (Israeli standard)
- Calculation: (365 days / 12 months × 5 work days / 7 days) × 8.6 hours ≈ 187 hours (182 is standard)

**Effective Hourly Rate:**
```
effective_hourly_rate = base_salary / 182
```

**Example:**
```
Base salary: 15,000 ILS
Effective hourly rate: 15,000 / 182 = 82.42 ILS/hour
```

### Proportional Base Calculation

Monthly employees receive proportional base pay based on hours worked:

```
proportional_base = (hours_worked / 182) × base_salary
```

**Example 1: Full Month (182 hours)**
```
Hours worked: 182 hours
Base salary: 15,000 ILS
Proportional base: (182 / 182) × 15,000 = 15,000 ILS
```

**Example 2: Partial Month (150 hours)**
```
Hours worked: 150 hours
Base salary: 15,000 ILS
Proportional base: (150 / 182) × 15,000 = 12,362.64 ILS
```

**Example 3: Overtime Month (200 hours)**
```
Hours worked: 200 hours
Base salary: 15,000 ILS
Proportional base: (200 / 182) × 15,000 = 16,483.52 ILS
```

### Overtime and Premium Day Bonuses

Monthly employees receive additional bonuses for:
1. Overtime work (weekday)
2. Premium day work (Sabbath/Holiday)

Bonuses are calculated using the effective hourly rate:

**Weekday Overtime Bonuses:**
- OT Tier 1 bonus: `overtime_tier_1_hours × effective_hourly_rate × 0.25`
- OT Tier 2 bonus: `overtime_tier_2_hours × effective_hourly_rate × 0.50`

**Premium Day Bonuses:**
- Premium regular bonus: `premium_regular_hours × effective_hourly_rate × 0.50`
- Premium OT Tier 1 bonus: `premium_ot_1_hours × effective_hourly_rate × 0.75`
- Premium OT Tier 2 bonus: `premium_ot_2_hours × effective_hourly_rate × 1.00`

### Monthly Employee Calculation Examples

**Example 1: Full Month, No Overtime**
```
Base salary: 15,000 ILS
Effective hourly rate: 82.42 ILS/hour
Hours worked: 182 hours (all regular)

Calculation:
- Proportional base: (182 / 182) × 15,000 = 15,000 ILS
- Bonuses: 0 ILS
- Total: 15,000 ILS
```

**Example 2: Full Month, 10 Hours Weekday Overtime**
```
Base salary: 15,000 ILS
Effective hourly rate: 82.42 ILS/hour
Hours worked: 192 hours
  - Regular: 182 hours
  - OT Tier 1: 2 hours
  - OT Tier 2: 8 hours

Calculation:
- Proportional base: (192 / 182) × 15,000 = 15,824.18 ILS
- OT Tier 1 bonus: 2 × 82.42 × 0.25 = 41.21 ILS
- OT Tier 2 bonus: 8 × 82.42 × 0.50 = 329.68 ILS
- Total bonuses: 370.89 ILS
- Total: 15,824.18 + 370.89 = 16,195.07 ILS
```

**Example 3: Full Month, 8 Hours Sabbath Work**
```
Base salary: 15,000 ILS
Effective hourly rate: 82.42 ILS/hour
Hours worked: 190 hours
  - Regular weekday: 182 hours
  - Premium regular (Sabbath): 8 hours

Calculation:
- Proportional base: (190 / 182) × 15,000 = 15,659.34 ILS
- Premium regular bonus: 8 × 82.42 × 0.50 = 329.68 ILS
- Total: 15,659.34 + 329.68 = 15,989.02 ILS
```

**Example 4: Complex Month**
```
Base salary: 15,000 ILS
Effective hourly rate: 82.42 ILS/hour
Hours worked: 200 hours
  - Regular weekday: 180 hours
  - Weekday OT Tier 1: 2 hours
  - Weekday OT Tier 2: 8 hours
  - Premium regular (Holiday): 7 hours
  - Premium OT Tier 1 (Holiday): 2 hours
  - Premium OT Tier 2 (Holiday): 1 hour

Calculation:
- Proportional base: (200 / 182) × 15,000 = 16,483.52 ILS
- Weekday OT Tier 1 bonus: 2 × 82.42 × 0.25 = 41.21 ILS
- Weekday OT Tier 2 bonus: 8 × 82.42 × 0.50 = 329.68 ILS
- Premium regular bonus: 7 × 82.42 × 0.50 = 288.47 ILS
- Premium OT Tier 1 bonus: 2 × 82.42 × 0.75 = 123.63 ILS
- Premium OT Tier 2 bonus: 1 × 82.42 × 1.00 = 82.42 ILS
- Total bonuses: 865.41 ILS
- Total: 16,483.52 + 865.41 = 17,348.93 ILS
```

---

## 5. Night Shift Rules

### Night Shift Definition

A night shift is defined as a shift with 2 or more hours between 22:00 and 06:00.

**Time Range:**
- Start: 22:00 (10:00 PM)
- End: 06:00 (6:00 AM)

**Threshold:**
- Minimum 2 hours within the night range to qualify

### Night Hours Calculation

The system calculates how many hours fall within the night period:

```python
def calculate_night_hours(check_in, check_out):
    """
    Calculate hours worked between 22:00 and 06:00
    """
    # Complex algorithm handles:
    # - Shifts crossing midnight
    # - Shifts crossing multiple nights
    # - Partial overlap with night period
```

**Example 1: Full Night Shift**
```
Check-in: 22:00 (Oct 6)
Check-out: 06:00 (Oct 7)
Night hours: 8.0 hours
Qualifies as night shift: Yes
Daily norm: 7 hours
```

**Example 2: Partial Night Shift**
```
Check-in: 20:00 (Oct 6)
Check-out: 02:00 (Oct 7)
Night hours: 4.0 hours (22:00-02:00)
Qualifies as night shift: Yes
Daily norm: 7 hours
```

**Example 3: Not a Night Shift**
```
Check-in: 23:00 (Oct 6)
Check-out: 00:30 (Oct 7)
Night hours: 1.5 hours
Qualifies as night shift: No
Daily norm: 8.6 hours
```

### Night Shift Premium

Currently, the system tracks night hours for reporting purposes. Future enhancements may include night shift premium pay (additional 25-50% according to some collective agreements).

---

## 6. Break Time Rules

### Break Deduction

Break time is deducted from total hours worked:

```
net_hours = (check_out - check_in) - (break_minutes / 60)
```

**Example:**
```
Check-in: 09:00
Check-out: 17:00
Break: 60 minutes
Gross hours: 8.0 hours
Net hours: 8.0 - 1.0 = 7.0 hours
```

### Mandatory Breaks

Israeli labor law requires:
- 30 minutes break after 6 consecutive hours of work
- Break time is typically unpaid (deducted from work hours)

The MyHours system allows flexible break tracking but does not enforce mandatory breaks automatically.

---

## 7. Compensatory Days

### Earning Compensatory Days

Employees who work on Sabbath or holidays may earn compensatory days off:

**Criteria:**
- Work performed on Sabbath (Friday evening to Saturday evening)
- Work performed on official Jewish holidays

**Earning:**
- 1 compensatory day per full Sabbath/holiday worked
- Partial days may be calculated proportionally (employer policy)

**Usage:**
- Must be used within a specified period (typically 3-12 months)
- Can be used as regular days off
- Cannot be converted to cash (except upon termination)

### Compensatory Day Tracking

The system tracks:
- `date_earned` - When the compensatory day was earned
- `reason` - Why it was earned (Sabbath or Holiday)
- `date_used` - When the day was taken off (null if not used)

---

## 8. Special Calculations

### Shifts Crossing Sabbath/Holiday Boundaries

When a shift crosses from a regular day into Sabbath or from Sabbath into a regular day, the system uses a "critical points" algorithm to split the shift:

**Example: Shift crossing into Sabbath**
```
Check-in: Friday 20:00
Sabbath starts: Friday 18:00 (already started)
Check-out: Saturday 02:00

Since entire shift is within Sabbath:
- All hours paid at premium rates
```

**Example: Shift ending after Sabbath**
```
Check-in: Saturday 14:00
Sabbath ends: Saturday 19:00
Check-out: Saturday 22:00

Split:
- Saturday 14:00-19:00: 5 hours at premium rates (Sabbath)
- Saturday 19:00-22:00: 3 hours at regular rates
```

### Multiple Shifts Per Day

The system allows multiple shifts per day (e.g., split shift, double shift):
- Each shift is calculated independently
- Daily overtime is calculated based on total hours across all shifts on the same calendar day

---

## 9. Currency and Rounding

### Currency

All amounts are stored and calculated in Israeli Shekels (ILS):
- Symbol: ₪
- Code: ILS
- Subunit: Agora (1/100 of a Shekel)

### Precision and Rounding

**Hours:**
- Stored with 2 decimal places (e.g., 7.50 hours)
- Precision: 0.01 hours (36 seconds)

**Currency:**
- Stored with 2 decimal places (e.g., 1234.56 ILS)
- Precision: 0.01 ILS (1 Agora)

**Rounding:**
- Standard rounding (round half up)
- Applied at the final total, not intermediate calculations

---

## 10. Summary of Multipliers

### Quick Reference Table

| Work Type | Hours | Multiplier | Example (100 ILS/hr) |
|-----------|-------|------------|---------------------|
| Regular weekday | 0-8 | 1.00x | 100 ILS/hr |
| Night shift regular | 0-7 | 1.00x | 100 ILS/hr |
| Weekday OT Tier 1 | First 2 | 1.25x | 125 ILS/hr |
| Weekday OT Tier 2 | Beyond 2 | 1.50x | 150 ILS/hr |
| Premium regular | 0-norm | 1.50x | 150 ILS/hr |
| Premium OT Tier 1 | First 2 | 1.75x | 175 ILS/hr |
| Premium OT Tier 2 | Beyond 2 | 2.00x | 200 ILS/hr |

### Bonus Multipliers (for monthly employees)

| Work Type | Bonus Multiplier | Example (82.42 ILS/hr) |
|-----------|------------------|----------------------|
| Weekday OT Tier 1 | +0.25x | 20.61 ILS/hr bonus |
| Weekday OT Tier 2 | +0.50x | 41.21 ILS/hr bonus |
| Premium regular | +0.50x | 41.21 ILS/hr bonus |
| Premium OT Tier 1 | +0.75x | 61.82 ILS/hr bonus |
| Premium OT Tier 2 | +1.00x | 82.42 ILS/hr bonus |

---

## 11. Legal References

**Primary Legislation:**
- Hours of Work and Rest Law, 1951
- Payment of Wages Law, 1958
- Annual Leave Law, 1951

**Collective Agreements:**
- Various sector-specific agreements may have different terms
- The MyHours system implements the statutory minimum requirements
- Employers may configure higher rates or bonuses as needed

**Key Principles:**
1. Protection of worker rights
2. Fair compensation for extra work
3. Enhanced pay for Sabbath/holiday work
4. Rest and recovery periods

---

## 12. Important Notes for AI Implementation

When explaining salary calculations to employees:

1. **Always identify premium days first**
   - Check if work date is Sabbath or holiday
   - Use higher multipliers for all hours

2. **Apply correct daily norm**
   - 8 hours for regular shifts
   - 7 hours for night shifts (2+ hours during 22:00-06:00)

3. **Calculate overtime tiers correctly**
   - First 2 OT hours: Lower multiplier
   - Additional hours: Higher multiplier

4. **Explain monthly employee logic**
   - Proportional base salary
   - Bonuses on top for overtime/premium work

5. **Show detailed breakdown**
   - Separate regular, overtime, and premium hours
   - Show multipliers for each category
   - Calculate subtotals and total

6. **Provide context**
   - Explain why premium rates apply (Sabbath/holiday)
   - Reference Israeli labor law when appropriate
   - Compare to what weekday work would have paid

---

This documentation reflects the current implementation in MyHours as of January 2025.
