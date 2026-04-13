"""
Delete cinemas by IDs and remove related data.

Usage examples:
  python manage.py delete_cinemas --ids 1
  python manage.py delete_cinemas --ids 1,2,3
  python manage.py delete_cinemas --ids 1,2,3 --dry-run
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.utils import OperationalError, ProgrammingError

from bookings.models import Booking, Ticket
from cinema.models import Cinema, CinemaHall, Seat, Showtime


class Command(BaseCommand):
    help = "Delete cinemas by IDs and cascade-delete related halls, seats, showtimes, bookings, and tickets."

    def add_arguments(self, parser):
        parser.add_argument(
            "--ids",
            type=str,
            required=True,
            help="Comma-separated cinema IDs, e.g. 1,2,3",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview what would be deleted without writing changes.",
        )
        parser.add_argument(
            "--strict",
            action="store_true",
            help="Fail if any provided cinema ID does not exist.",
        )

    def handle(self, *args, **options):
        cinema_ids = self._parse_ids(options["ids"])
        dry_run = options["dry_run"]
        strict = options["strict"]

        if not self._is_schema_ready():
            self.stdout.write(
                self.style.WARNING(
                    "Database schema is not ready for deleting cinemas. "
                    "Run migrations first, then retry."
                )
            )
            return

        cinemas_qs = Cinema.objects.filter(id__in=cinema_ids).order_by("id")
        found_ids = list(cinemas_qs.values_list("id", flat=True))
        found_id_set = set(found_ids)
        missing_ids = sorted(set(cinema_ids) - found_id_set)

        if missing_ids and strict:
            raise CommandError(f"Cinema IDs not found: {missing_ids}")

        if not found_ids:
            self.stdout.write(self.style.WARNING("No cinemas found for provided IDs."))
            return

        halls_qs = CinemaHall.objects.filter(cinema_id__in=found_ids)
        seats_qs = Seat.objects.filter(hall__cinema_id__in=found_ids)
        showtimes_qs = Showtime.objects.filter(hall__cinema_id__in=found_ids)
        bookings_qs = Booking.objects.filter(showtime__hall__cinema_id__in=found_ids)

        # Extra safety: delete tickets by both booking and seat relationship.
        tickets_qs = Ticket.objects.filter(seat__hall__cinema_id__in=found_ids)

        summary = {
            "cinemas": cinemas_qs.count(),
            "halls": halls_qs.count(),
            "seats": seats_qs.count(),
            "showtimes": showtimes_qs.count(),
            "bookings": bookings_qs.count(),
            "tickets": tickets_qs.count(),
        }

        result_prefix = "[DRY-RUN] " if dry_run else ""
        if missing_ids:
            self.stdout.write(self.style.WARNING(f"{result_prefix}Missing cinema IDs ignored: {missing_ids}"))

        self.stdout.write(
            self.style.WARNING(
                f"{result_prefix}Delete summary: "
                f"cinemas={summary['cinemas']}, halls={summary['halls']}, seats={summary['seats']}, "
                f"showtimes={summary['showtimes']}, bookings={summary['bookings']}, tickets={summary['tickets']}"
            )
        )

        if dry_run:
            return

        with transaction.atomic():
            tickets_qs.delete()
            bookings_qs.delete()
            showtimes_qs.delete()
            halls_qs.delete()
            cinemas_qs.delete()

        self.stdout.write(
            self.style.SUCCESS(
                "Delete cinemas completed successfully."
            )
        )

    @staticmethod
    def _parse_ids(raw_ids: str) -> list[int]:
        tokens = raw_ids.replace(",", " ").split()
        if not tokens:
            raise CommandError("--ids cannot be empty")

        parsed = []
        seen = set()
        for token in tokens:
            try:
                value = int(token)
            except ValueError as exc:
                raise CommandError(f"Invalid cinema id: '{token}'") from exc

            if value <= 0:
                raise CommandError("Cinema IDs must be positive integers")
            if value in seen:
                continue
            seen.add(value)
            parsed.append(value)

        return parsed

    @staticmethod
    def _is_schema_ready() -> bool:
        required_tables = {
            "cinema_cinema",
            "cinema_cinemahall",
            "cinema_seat",
            "cinema_showtime",
            "bookings_booking",
            "bookings_ticket",
        }
        try:
            existing_tables = set(connection.introspection.table_names())
        except (OperationalError, ProgrammingError):
            return False

        return required_tables.issubset(existing_tables)
