"""
Expire stale bookings that are still in HELD/CREATED state.

Usage examples:
  python manage.py expire_held_bookings
  python manage.py expire_held_bookings --grace-minutes 2
  python manage.py expire_held_bookings --expire-created-minutes 30
  python manage.py expire_held_bookings --dry-run
"""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.utils import OperationalError, ProgrammingError
from django.utils import timezone

from bookings.models import Booking


class Command(BaseCommand):
    help = "Expire stale HELD bookings (and optional stale CREATED bookings)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--grace-minutes",
            type=int,
            default=0,
            help="Extra grace time before expiring HELD bookings.",
        )
        parser.add_argument(
            "--expire-created-minutes",
            type=int,
            default=0,
            help="Also expire CREATED bookings older than N minutes (0 = skip).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview what would be expired without writing changes.",
        )

    def handle(self, *args, **options):
        grace_minutes = options["grace_minutes"]
        expire_created_minutes = options["expire_created_minutes"]
        dry_run = options["dry_run"]

        if grace_minutes < 0:
            raise CommandError("--grace-minutes must be >= 0")
        if expire_created_minutes < 0:
            raise CommandError("--expire-created-minutes must be >= 0")

        if not self._is_schema_ready():
            self.stdout.write(
                self.style.WARNING(
                    "Database schema is not ready for booking expiration. "
                    "Run migrations first, then retry."
                )
            )
            return

        now = timezone.now()

        held_threshold = now - timedelta(minutes=grace_minutes)
        held_qs = Booking.objects.filter(
            status=Booking.Status.HELD,
            held_until__isnull=False,
            held_until__lte=held_threshold,
        )
        held_count = held_qs.count()

        created_count = 0
        created_qs = Booking.objects.none()
        if expire_created_minutes > 0:
            created_threshold = now - timedelta(minutes=expire_created_minutes)
            created_qs = Booking.objects.filter(
                status=Booking.Status.CREATED,
                created_at__lte=created_threshold,
            )
            created_count = created_qs.count()

        total = held_count + created_count
        if total == 0:
            self.stdout.write(self.style.SUCCESS("No stale bookings to expire."))
            return

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"[DRY-RUN] Would expire {held_count} HELD and {created_count} CREATED bookings."
                )
            )
            return

        updated_held = held_qs.update(status=Booking.Status.EXPIRED)
        updated_created = 0
        if expire_created_minutes > 0:
            updated_created = created_qs.update(status=Booking.Status.EXPIRED)

        self.stdout.write(
            self.style.SUCCESS(
                f"Expired {updated_held} HELD and {updated_created} CREATED bookings."
            )
        )

    @staticmethod
    def _is_schema_ready() -> bool:
        try:
            existing_tables = set(connection.introspection.table_names())
        except (OperationalError, ProgrammingError):
            return False
        return "bookings_booking" in existing_tables
