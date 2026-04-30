"""
Delete movies by IDs (or ALL movies when --ids is omitted) and remove related
data (showtimes, bookings, tickets).

By default, movies that still have active bookings (HELD or CONFIRMED) are
protected to avoid losing customer data.  Pass --include-booked to force-delete
everything regardless.

Usage examples:
  # --- target specific movies ---
  python manage.py delete_movies --ids 1
  python manage.py delete_movies --ids 1,2,3 --dry-run
  python manage.py delete_movies --ids 1,2,3
  python manage.py delete_movies --ids 1,2,3 --include-booked
  python manage.py delete_movies --ids 1,2,3 --include-booked --dry-run
  python manage.py delete_movies --ids 1,2,3 --strict

  # --- target ALL movies in the database ---
  python manage.py delete_movies --dry-run
  python manage.py delete_movies
  python manage.py delete_movies --include-booked --dry-run
  python manage.py delete_movies --include-booked
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.utils import OperationalError, ProgrammingError

from bookings.models import Booking, Ticket
from cinema.models import Movie, Showtime


class Command(BaseCommand):
    help = (
        "Delete movies by IDs (or ALL movies when --ids is omitted) and "
        "cascade-delete related showtimes, bookings, and tickets.  "
        "Movies with active bookings are protected by default — "
        "use --include-booked to remove them too."
    )

    # ------------------------------------------------------------------
    # Argument definition
    # ------------------------------------------------------------------

    def add_arguments(self, parser):
        parser.add_argument(
            "--ids",
            type=str,
            default=None,
            help=(
                "Comma-separated movie IDs to delete, e.g. 1,2,3.  "
                "Omit to target ALL movies in the database."
            ),
        )
        parser.add_argument(
            "--include-booked",
            action="store_true",
            help=(
                "Also delete movies that already have bookings "
                "(HELD / CONFIRMED).  Without this flag those movies are skipped."
            ),
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview what would be deleted without writing any changes.",
        )
        parser.add_argument(
            "--strict",
            action="store_true",
            help="Fail (exit non-zero) if any provided movie ID does not exist.",
        )

    # ------------------------------------------------------------------
    # Main handler
    # ------------------------------------------------------------------

    def handle(self, *args, **options):
        raw_ids        = options["ids"]
        include_booked = options["include_booked"]
        dry_run        = options["dry_run"]
        strict         = options["strict"]

        if not self._is_schema_ready():
            self.stdout.write(
                self.style.WARNING(
                    "Database schema is not ready.  "
                    "Run migrations first, then retry."
                )
            )
            return

        prefix = "[DRY-RUN] " if dry_run else ""

        # ---- resolve target movies ---------------------------------------
        if raw_ids is None:
            # No --ids supplied → target every movie in the DB
            self.stdout.write(
                self.style.WARNING(
                    f"{prefix}No --ids provided — targeting ALL movies in the database."
                )
            )
            movies_qs = Movie.objects.all().order_by("id")
            found_ids = list(movies_qs.values_list("id", flat=True))
        else:
            movie_ids = self._parse_ids(raw_ids)
            movies_qs = Movie.objects.filter(id__in=movie_ids).order_by("id")
            found_ids = list(movies_qs.values_list("id", flat=True))
            missing   = sorted(set(movie_ids) - set(found_ids))

            if missing and strict:
                raise CommandError(f"Movie IDs not found: {missing}")

            if missing:
                self.stdout.write(
                    self.style.WARNING(f"{prefix}Missing movie IDs (ignored): {missing}")
                )

        if not found_ids:
            self.stdout.write(self.style.WARNING("No movies found. Nothing to delete."))
            return

        # ---- separate movies with / without active bookings --------------
        booked_movie_ids = set(
            Booking.objects.filter(
                showtime__movie_id__in=found_ids,
                status__in=[Booking.Status.HELD, Booking.Status.CONFIRMED],
            )
            .values_list("showtime__movie_id", flat=True)
            .distinct()
        )

        if booked_movie_ids and not include_booked:
            self.stdout.write(
                self.style.WARNING(
                    f"{prefix}Skipping {len(booked_movie_ids)} movie(s) with active "
                    f"bookings (IDs: {sorted(booked_movie_ids)}).  "
                    "Pass --include-booked to delete them too."
                )
            )

        deletable_ids = (
            found_ids
            if include_booked
            else [mid for mid in found_ids if mid not in booked_movie_ids]
        )

        if not deletable_ids:
            self.stdout.write(
                self.style.WARNING(
                    f"{prefix}No movies eligible for deletion after filtering."
                )
            )
            return

        # ---- gather counts for the summary report ------------------------
        deletable_movies_qs  = Movie.objects.filter(id__in=deletable_ids)
        showtimes_qs         = Showtime.objects.filter(movie_id__in=deletable_ids)
        bookings_qs          = Booking.objects.filter(showtime__movie_id__in=deletable_ids)
        tickets_qs           = Ticket.objects.filter(booking__showtime__movie_id__in=deletable_ids)

        summary = {
            "movies":    deletable_movies_qs.count(),
            "showtimes": showtimes_qs.count(),
            "bookings":  bookings_qs.count(),
            "tickets":   tickets_qs.count(),
        }

        self.stdout.write(
            self.style.WARNING(
                f"{prefix}Delete summary — "
                f"movies={summary['movies']}, "
                f"showtimes={summary['showtimes']}, "
                f"bookings={summary['bookings']}, "
                f"tickets={summary['tickets']}"
            )
        )

        if dry_run:
            return

        # ---- execute deletion in a single transaction --------------------
        with transaction.atomic():
            tickets_qs.delete()
            bookings_qs.delete()
            showtimes_qs.delete()
            deletable_movies_qs.delete()

        self.stdout.write(
            self.style.SUCCESS("delete_movies completed successfully.")
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_ids(raw: str) -> list[int]:
        """Parse a comma-/space-separated string of positive integer IDs."""
        tokens = raw.replace(",", " ").split()
        if not tokens:
            raise CommandError("--ids value cannot be empty")

        parsed: list[int] = []
        seen: set[int] = set()
        for token in tokens:
            try:
                value = int(token)
            except ValueError as exc:
                raise CommandError(f"Invalid movie id: '{token}'") from exc
            if value <= 0:
                raise CommandError("Movie IDs must be positive integers")
            if value not in seen:
                seen.add(value)
                parsed.append(value)
        return parsed

    @staticmethod
    def _is_schema_ready() -> bool:
        required = {
            "cinema_movie",
            "cinema_showtime",
            "bookings_booking",
            "bookings_ticket",
        }
        try:
            existing = set(connection.introspection.table_names())
        except (OperationalError, ProgrammingError):
            return False
        return required.issubset(existing)
