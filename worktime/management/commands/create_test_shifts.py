"""
Django management command to create test shifts for specified employees.
Creates day, evening, and night shifts including Friday/Saturday nights.
"""

import random
from datetime import datetime, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from users.models import Employee
from worktime.models import WorkLog


class Command(BaseCommand):
    help = "Create test shifts for specified employees with various shift types"

    def add_arguments(self, parser):
        parser.add_argument(
            "--start-date",
            type=str,
            required=True,
            help="Start date in format DD/MM/YYYY",
        )
        parser.add_argument(
            "--end-date",
            type=str,
            required=True,
            help="End date in format DD/MM/YYYY",
        )
        parser.add_argument(
            "--max-shifts",
            type=int,
            default=5,
            help="Maximum shifts per employee (default: 5)",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing work logs for the specified period before generating",
        )

    def handle(self, *args, **options):
        # Parse dates
        try:
            start_date = datetime.strptime(options["start_date"], "%d/%m/%Y").date()
            end_date = datetime.strptime(options["end_date"], "%d/%m/%Y").date()
        except ValueError:
            self.stdout.write(self.style.ERROR("Invalid date format. Use DD/MM/YYYY"))
            return

        max_shifts = options["max_shifts"]

        # Target employees by email
        target_emails = [
            "yosef.abramov@test.com",
            "dana.azulay@test.com",
            "yael.baron@test.com",
            "leah.benami@test.com",
            "gilad.friedman@test.com",
            "omer.klein@test.com",
            "noam.peretz@test.com",
            "itai.shapiro@test.com",
            "maya.shechter@test.com",
            "elior.weisman@test.com",
        ]

        employees = Employee.objects.filter(email__in=target_emails, is_active=True)

        if not employees.exists():
            self.stdout.write(self.style.ERROR("No matching employees found"))
            self.stdout.write("Looking for emails: " + ", ".join(target_emails))
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"🚀 Creating shifts for {employees.count()} employees "
                f"from {start_date} to {end_date}"
            )
        )

        if options["clear"]:
            deleted_count = WorkLog.objects.filter(
                employee__in=employees,
                check_in__date__gte=start_date,
                check_in__date__lte=end_date,
            ).delete()[0]
            self.stdout.write(f"   🗑️ Cleared {deleted_count} existing work logs")

        # Shift types with times
        shift_types = [
            {"name": "Morning", "start_hour": 7, "duration_hours": 8},
            {"name": "Day", "start_hour": 9, "duration_hours": 9},
            {"name": "Evening", "start_hour": 14, "duration_hours": 8},
            {"name": "Night", "start_hour": 22, "duration_hours": 8},  # 22:00 - 06:00
            {
                "name": "Late Night",
                "start_hour": 23,
                "duration_hours": 7,
            },  # 23:00 - 06:00
        ]

        # Generate dates in range
        all_dates = []
        current = start_date
        while current <= end_date:
            all_dates.append(current)
            current += timedelta(days=1)

        # Find Friday and Saturday nights specifically
        friday_nights = [d for d in all_dates if d.weekday() == 4]  # Friday
        saturday_nights = [d for d in all_dates if d.weekday() == 5]  # Saturday

        total_shifts = 0

        for employee in employees:
            self.stdout.write(f"\n👤 {employee.get_full_name()} ({employee.email}):")

            # Randomly select dates for this employee (max_shifts)
            num_shifts = random.randint(max(1, max_shifts - 2), max_shifts)

            # Ensure at least one Friday night and one Saturday night if available
            selected_dates = []

            # Add a Friday night shift if available
            if friday_nights and random.random() < 0.7:
                selected_dates.append((random.choice(friday_nights), "night"))

            # Add a Saturday night shift if available
            if saturday_nights and random.random() < 0.7:
                selected_dates.append((random.choice(saturday_nights), "night"))

            # Fill remaining with random dates and shift types
            remaining_slots = num_shifts - len(selected_dates)
            available_dates = [
                d for d in all_dates if d not in [sd[0] for sd in selected_dates]
            ]

            for _ in range(remaining_slots):
                if not available_dates:
                    break
                date = random.choice(available_dates)
                available_dates.remove(date)

                # Choose shift type (weighted towards day shifts but include nights)
                shift_type_choice = random.choices(
                    ["day", "evening", "night"], weights=[0.5, 0.3, 0.2], k=1
                )[0]
                selected_dates.append((date, shift_type_choice))

            # Create work logs
            for work_date, shift_category in selected_dates:
                # Select specific shift parameters
                if shift_category == "night":
                    shift = random.choice(
                        [s for s in shift_types if "Night" in s["name"]]
                    )
                elif shift_category == "evening":
                    shift = next(s for s in shift_types if s["name"] == "Evening")
                else:
                    shift = random.choice(
                        [s for s in shift_types if s["name"] in ["Morning", "Day"]]
                    )

                # Create check-in time
                check_in = timezone.make_aware(
                    datetime.combine(
                        work_date,
                        datetime.min.time().replace(
                            hour=shift["start_hour"],
                            minute=random.randint(0, 15),
                        ),
                    )
                )

                # Calculate check-out (handle overnight shifts)
                duration = timedelta(
                    hours=shift["duration_hours"], minutes=random.randint(0, 30)
                )
                check_out = check_in + duration

                # Determine day name
                day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
                day_name = day_names[work_date.weekday()]

                try:
                    worklog = WorkLog.objects.create(
                        employee=employee,
                        check_in=check_in,
                        check_out=check_out,
                        is_approved=True,
                        location_check_in="Office - Main Building",
                        location_check_out="Office - Main Building",
                        break_minutes=30 if shift["duration_hours"] >= 6 else 0,
                        notes=f"Test shift - {shift['name']} ({day_name})",
                    )

                    # Format times for display
                    ci_str = check_in.strftime("%d/%m %H:%M")
                    co_str = check_out.strftime("%d/%m %H:%M")

                    self.stdout.write(
                        f"   ✅ {day_name} {shift['name']}: {ci_str} → {co_str}"
                    )
                    total_shifts += 1

                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f"   ❌ Failed to create shift: {e}")
                    )

        self.stdout.write(
            self.style.SUCCESS(f"\n🎉 Total: {total_shifts} shifts created!")
        )
