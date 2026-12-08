# Legacy & Archive Registry (MyHours Backend)

This file tracks archived historical reports, superseded drafts, and remaining legacy code/fields in the backend so active documentation stays clean and accurate.

---

## 1. Remaining Legacy Code & Deprecated Fields

| Area | Item | Status / Replacement |
|------|------|----------------------|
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

## 2a. Removed Dead Code (Legacy Cleanup, Stage 1 — December 2026)

| Removed file | Reason |
|--------------|--------|
| `payroll/views.py` (1761 lines) | Unreachable monolith: the `payroll/views/` package always shadows it on import (0% coverage). |
| `core/tasks_idempotent_examples.py` | Example Celery tasks, never imported or scheduled. |
| `myhours/redis_settings.py` | Unused cache config helpers; caching is configured in `settings.py`. |
| `biometrics/exceptions.py` | Unused duplicate; `BiometricServiceError` lives in `biometrics/services/enhanced_biometric_service.py`. |
| `test_ai_raw_data.py` (repo root) | Manual script replaced by `ai_assistant/tests.py`. |
| `biometrics/services/biometrics.py` (`BiometricService`) | Legacy layer on the old `face_encodings` collection. Called only by `FaceRecognitionService`; crashed with real pymongo 4 (`if not collection` → `NotImplementedError`). |
| `biometrics/services/face_recognition_service.py` | Legacy OpenCV Haar recognizer, not used by any view. Live biometrics: `face_processor` → `enhanced_biometric_service` → `mongodb_repository` (`face_embeddings`). |
| `payroll/views/payroll_list_views.py::_legacy_payroll_calculation` | Broken fallback (treated a list as a QuerySet) that silently returned an empty payroll. Replaced by an explicit `503` response. |
| `payroll/views/earnings_views.py::_calculate_hourly_daily_earnings` | Dead helper with its own outdated Sabbath math; called only by tests. |
| `biometrics/services/mongodb_service.py` (`MongoDBService`) | Duplicate MongoDB access layer with conditional `faces` / `face_embeddings` selection. 2FA (`users/enhanced_auth_views.py`) consolidated onto `mongo_biometric_repository` (`mongodb_repository.py`); removed alongside `test_mongodb_service_targeted.py`. |

Removed tests of the deleted code: `biometrics/tests/test_biometric_service.py`, `biometrics/tests/test_face_recognition_service_targeted.py`, the `BiometricServiceTest` / `FaceRecognitionServiceTest` classes in `test_biometrics_fixed.py`, and the payroll tests for the two removed helpers.

Removed placeholder tests that could never run: `test_successful_verification` (`biometrics/verify/` is a test-only stub without real verification) and two seeder feature-flag placeholders whose body was only `skipTest()`.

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
