"""
Clean showtimes in a target date range.

Usage examples:
  python manage.py clean_showtimes
  python manage.py clean_showtimes --days-ahead 3
  python manage.py clean_showtimes --cinema-id 1
  python manage.py clean_showtimes --include-booked
  python manage.py clean_showtimes --dry-run
"""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.utils import OperationalError, ProgrammingError
from django.utils import timezone

from cinema.models import CinemaHall, Showtime


class Command(BaseCommand):
    help = "Clean showtimes in a date range (optionally preserving booked showtimes)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days-ahead",
            type=int,
            default=14,
            help="How many days ahead to clean showtimes.",
        )
        parser.add_argument(
            "--cinema-id",
            type=int,
            default=None,
            help="Optional cinema id filter.",
        )
        parser.add_argument(
            "--include-booked",
            action="store_true",
            help="Also delete showtimes that already have bookings.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview what would be deleted without writing changes.",
        )

    def handle(self, *args, **options):
        days_ahead = options["days_ahead"]
        cinema_id = options["cinema_id"]
        include_booked = options["include_booked"]
        dry_run = options["dry_run"]

        if days_ahead < 1:
            raise CommandError("--days-ahead must be >= 1")

        if not self._is_schema_ready():
            self.stdout.write(
                self.style.WARNING(
                    "Database schema is not ready for cleaning showtimes. "
                    "Run migrations first, then retry."
                )
            )
            return

        start_date = timezone.localdate()
        end_date = start_date + timedelta(days=days_ahead - 1)

        halls_qs = CinemaHall.objects.filter(
            is_active=True,
            cinema__is_active=True,
        )
        if cinema_id is not None:
            halls_qs = halls_qs.filter(cinema_id=cinema_id)

        halls = list(halls_qs.values_list("id", flat=True))
        if not halls:
            self.stdout.write(self.style.WARNING("No active halls found. Nothing to clean."))
            return

        cleanup_scope = Showtime.objects.filter(
            hall_id__in=halls,
            start_time__date__gte=start_date,
            start_time__date__lte=end_date,
        )

        scope_count = cleanup_scope.count()
        if scope_count == 0:
            self.stdout.write(self.style.SUCCESS("No showtimes found in target range."))
            return

        preserved_with_bookings = 0
        deletable_qs = cleanup_scope

        if not include_booked and "bookings_booking" in set(connection.introspection.table_names()):
            showtime_ids_with_bookings = set(
                cleanup_scope.filter(bookings__isnull=False)
                .distinct()
                .values_list("id", flat=True)
            )
            preserved_with_bookings = len(showtime_ids_with_bookings)
            deletable_qs = cleanup_scope.exclude(id__in=showtime_ids_with_bookings)

        deleted_count = deletable_qs.count()

        if not dry_run and deleted_count:
            deletable_qs.delete()

        result_prefix = "[DRY-RUN] " if dry_run else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{result_prefix}Clean showtimes finished: "
                f"scope={scope_count}, deleted={deleted_count}, "
                f"preserved_with_bookings={preserved_with_bookings}, "
                f"include_booked={include_booked}."
            )
        )

    @staticmethod
    def _is_schema_ready() -> bool:
        required_tables = {
            "cinema_cinema",
            "cinema_cinemahall",
            "cinema_showtime",
        }
        try:
            existing_tables = set(connection.introspection.table_names())
        except (OperationalError, ProgrammingError):
            return False
        return required_tables.issubset(existing_tables)
