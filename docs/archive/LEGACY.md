# Legacy & Archive Registry (MyHours Backend)

This file tracks archived historical reports, superseded drafts, and remaining legacy code/fields in the backend so active documentation stays clean and accurate.

---

## 1. Remaining Legacy Code & Deprecated Fields

| Area | Item | Status / Replacement |
|------|------|----------------------|
| `payroll` | `payroll/views.py` (monolith) | Superseded by modular `payroll/views/` package (`payroll_list_views`, `earnings_views`, `calculation_views`, `analytics_views`). Kept temporarily for backward compatibility. |
| `payroll` | `DailyPayrollCalculation.total_pay` | Deprecated in favor of `total_gross_pay` (`base_pay + bonus_pay`). |
| `payroll` | `DailyPayrollCalculation.sabbath_*` / `bonus_sabbath_overtime_pay_*` | Renamed in migration `0021_rename_sabbath_to_premium_day.py` to unified `premium_day_*` / `bonus_premium_day_overtime_pay_*` fields (distinguished via `is_sabbath` and `is_holiday`). |
| `payroll` | `PayrollBreakdown` `sabbath_*` & `holiday_*` keys | Maintained alongside `premium_day_*` for API/frontend (`frontend2`) backward compatibility. |
| `users` | `Employee.hourly_rate`, `Employee.monthly_salary` | Deprecated; active salary configuration lives in `payroll.models.Salary`. |
| `ai_assistant` | `ai_assistant/services/bedrock_api_service.py` (AWS API Gateway / Lambda / Bedrock) | Legacy MVP integration; AWS subscription expired — candidate for direct LLM integration using local knowledge base (`bedrock_myhours/s3/`). |

---

## 2. Deleted Obsolete Drafts (Superseded by Migration `0021`)

The following temporary November 2025 drafts described an abandoned design with separate `holiday_*` DB columns and were removed after standardizing on unified `premium_day_*` fields:
- `HOLIDAY_FIELDS_ADDED.md`
- `PAYROLL_DATA_FLOW.md`
- `STEP2_AND_3_COMPLETE.md`
- `STEP4_COMPLETE.md`

Current canonical documentation for the unified schema is in [`docs/ai_assistant/`](../ai_assistant/README.md).

---

## 3. Archived Reports in `docs/archive/`

### Payroll (Completed Refactors & Optimizations)
- `VIEWS_SPLIT_PLAN.md` — Initial plan for splitting `payroll/views.py` and `biometrics/views.py` (completed).
- `PAYROLL_REFACTOR_PLAN.md` / `PAYROLL_REFACTOR_PLAN_RU.md` — Strategy engine consolidation plan (completed in PR #15/#16).
- `PAYROLL_PERFORMANCE_OPTIMIZATION_PLAN.md` / `PAYROLL_PERFORMANCE_OPTIMIZATION_PLAN_RU.md` — Bulk payroll & caching optimization plan (implemented).
- `PAYROLL_ADAPTER_REMOVAL_PLAN.md` — Removal of legacy payroll adapters (completed).
- `PAYROLL_DATABASE_CONSTRAINTS_FIX.md` — Unique active salary constraint fix (migrated).
- `COMPENSATORY_DAYS_FIX_DOCUMENTATION.md` — Historical compensatory days fix.
- `WEEKLY_HOUR_FIX_REPORT.md` — Historical weekly hour calculation report.

### Worktime (Completed Indexes & Performance Analysis)
- `PERFORMANCE_ANALYSIS_WORKLOG.md` — O(N²) → O(1) overlap validation analysis (implemented in `WorkLog._validate_no_overlaps`).
- `WORKLOG_PARTIAL_INDEX_ANALYSIS.md` / `WORKLOG_PARTIAL_INDEX_SUMMARY.md` — Partial index design for `is_deleted=False` (migrated in `worktime/0008`).
- `DELETED_AT_ISNULL_CHECK.md` — Audit of `is_deleted` vs `deleted_at` soft-delete filtering.

### General / Biometrics
- `BIOMETRICS_STATUS.md` — Historical biometrics status snapshot.
- `FINAL_CLEANUP_REPORT.md` — Earlier repository cleanup report.
