# MyHours Backend Documentation

This directory contains comprehensive documentation for the MyHours backend system.

## 📁 Documentation Structure

### 🏗️ Architecture & Core
- **[CLEAN_ARCHITECTURE_REPORT.md](./CLEAN_ARCHITECTURE_REPORT.md)** - System architecture overview and design principles

### 📱 Features
- **[COMPENSATORY_DAYS_SOLUTION_SUMMARY.md](./features/COMPENSATORY_DAYS_SOLUTION_SUMMARY.md)** - Israeli labor law compliance implementation
- **[INVITATION_FLOW.md](./features/INVITATION_FLOW.md)** - Employee invitation system
- **[simple_notification_guide.md](./features/simple_notification_guide.md)** - Push notification system
- **[LOG_OPTIMIZATION_GUIDE.md](./features/LOG_OPTIMIZATION_GUIDE.md)** - Log rotation and optimization system

### 🤖 AI Assistant
- **[ai_assistant/README.md](./ai_assistant/README.md)** - AI salary explainer architecture, scenarios, and premium day unification (`0021`)
- **[ai_assistant/DATABASE_SCHEMA.md](./ai_assistant/DATABASE_SCHEMA.md)** - Core database models (`Employee`, `Salary`, `WorkLog`, `DailyPayrollCalculation`, `Holiday`)
- **[ai_assistant/API_CONTRACT.md](./ai_assistant/API_CONTRACT.md)** - Data contract for `get_real_salary_data()` and raw work log payloads
- **[ai_assistant/ISRAELI_LABOR_LAW.md](./ai_assistant/ISRAELI_LABOR_LAW.md)** - Israeli labor law calculation rules and examples

### 📊 Status & Reports  
- **[FINAL_STATUS.md](./status/FINAL_STATUS.md)** - System status and capabilities
- **[deployment_warnings.md](./status/deployment_warnings.md)** - Production deployment considerations

### 🚀 Deployment
- **[PRODUCTION_DEPLOY.md](./deployment/PRODUCTION_DEPLOY.md)** - Production deployment guide
- **[TESTING.md](./TESTING.md)** - Testing procedures and guidelines

### 📚 Archive & Legacy
- **[archive/LEGACY.md](./archive/LEGACY.md)** - Registry of legacy code, deprecated fields, and archived payroll/worktime reports
- **[archive/](./archive/)** - Historical technical documentation and completed refactor plans

## 🎯 Quick Start

### For Developers
1. Read [CLEAN_ARCHITECTURE_REPORT.md](./CLEAN_ARCHITECTURE_REPORT.md) for system overview
2. Check [TESTING.md](./TESTING.md) for testing procedures
3. Review relevant feature documentation in [features/](./features/)

### For DevOps/Deployment
1. Check [status/FINAL_STATUS.md](./status/FINAL_STATUS.md) for current system state
2. Review [deployment/PRODUCTION_DEPLOY.md](./deployment/PRODUCTION_DEPLOY.md) for deployment steps
3. Check [status/deployment_warnings.md](./status/deployment_warnings.md) for production considerations

### For Project Managers
1. Review [status/FINAL_STATUS.md](./status/FINAL_STATUS.md) for project completion status
2. Check feature documentation in [features/](./features/) for implemented capabilities

## 📋 System Overview

### Core Features Implemented
- ✅ **Biometric System** - Face recognition check-in/check-out (encrypted MongoDB embeddings)
- ✅ **Payroll Calculations** - Israeli labor law compliant strategy engine with unified `premium_day_*` fields (migration `0021`)
- ✅ **Compensatory Days** - Holiday and Sabbath work compensation
- ✅ **Employee Management** - User roles, permissions, invitations, device tokens
- ✅ **Work Time Tracking** - Check-in/check-out with geolocation, break tracking, soft delete, and partial indexes
- ✅ **Notification System** - Smart work hour notifications
- ✅ **AI Assistant** - Salary explanation API and real-data aggregation (`ai_assistant`)

### Technologies
- **Backend**: Django 5.1.12 + Django REST Framework 3.15.2
- **Databases**: PostgreSQL 15 (primary), MongoDB 7 (biometrics), Redis 7 (cache & Celery)
- **Authentication**: Hybrid Token + Device Token + Biometric 2FA
- **Testing**: pytest with 1,800+ tests
- **Deployment**: Docker Compose containerization ready

## 🔧 Maintenance

This documentation is organized to minimize duplication and maintain clarity:
- **Active documentation** is in `docs/` and `docs/ai_assistant/`
- **Legacy registry & completed reports** are archived in `docs/archive/` (see [LEGACY.md](./archive/LEGACY.md))
- **Feature-specific docs** are in `features/`
- **Status reports** are in `status/`

Last updated: December 2026