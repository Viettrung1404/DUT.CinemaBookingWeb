"""
Generate future showtimes after cleaning the target date range.

Usage examples:
  python manage.py generate_showtimes
  python manage.py generate_showtimes --days-ahead 14
  python manage.py generate_showtimes --hours 9,12,15,18,21
  python manage.py generate_showtimes --cinema-id 1 --dry-run
"""

from datetime import date, datetime, time as dt_time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.utils import OperationalError, ProgrammingError
from django.utils import timezone

from cinema.models import CinemaHall, Movie, Showtime


class Command(BaseCommand):
    help = "Clean target range then generate upcoming showtimes."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days-ahead",
            type=int,
            default=14,
            help="How many days ahead to generate showtimes.",
        )
        parser.add_argument(
            "--hours",
            type=str,
            default="9,12,15,18,21",
            help="Comma-separated local hours to create showtimes.",
        )
        parser.add_argument(
            "--lead-minutes",
            type=int,
            default=30,
            help="Skip slots too close to current time.",
        )
        parser.add_argument(
            "--cinema-id",
            type=int,
            default=None,
            help="Optional cinema id filter.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview how many showtimes would be created.",
        )

    def handle(self, *args, **options):
        days_ahead = options["days_ahead"]
        lead_minutes = options["lead_minutes"]
        cinema_id = options["cinema_id"]
        dry_run = options["dry_run"]

        if days_ahead < 1:
            raise CommandError("--days-ahead must be >= 1")
        if lead_minutes < 0:
            raise CommandError("--lead-minutes must be >= 0")

        show_hours = self._parse_hours(options["hours"])
        tz = timezone.get_current_timezone()
        now = timezone.now()
        start_date = timezone.localdate()
        end_date = start_date + timedelta(days=days_ahead - 1)

        if not self._is_schema_ready():
            self.stdout.write(
                self.style.WARNING(
                    "Database schema is not ready for showtime generation. "
                    "Run migrations first, then retry."
                )
            )
            return

        halls_qs = CinemaHall.objects.filter(
            is_active=True,
            cinema__is_active=True,
        ).select_related("cinema").order_by("cinema_id", "name", "id")
        if cinema_id is not None:
            halls_qs = halls_qs.filter(cinema_id=cinema_id)
        halls = list(halls_qs)

        if not halls:
            self.stdout.write(self.style.WARNING("No active halls found. Nothing to generate."))
            return

        movies = list(
            Movie.objects.filter(
                is_active=True,
                release_date__lte=end_date,
            )
            .exclude(status=Movie.Status.ENDED)
            .order_by("release_date", "id")
        )

        cleanup_scope = Showtime.objects.filter(
            hall__in=halls,
            start_time__date__gte=start_date,
            start_time__date__lte=end_date,
        )
        cleanup_scope_count = cleanup_scope.count()

        showtime_ids_with_bookings = set(
            cleanup_scope.filter(bookings__isnull=False)
            .distinct()
            .values_list("id", flat=True)
        )
        preserved_with_bookings = len(showtime_ids_with_bookings)

        deletable_qs = cleanup_scope.exclude(id__in=showtime_ids_with_bookings)
        deletable_ids = list(deletable_qs.values_list("id", flat=True))
        deleted_count = len(deletable_ids)
        if not dry_run and deleted_count:
            Showtime.objects.filter(id__in=deletable_ids).delete()

        result_prefix = "[DRY-RUN] " if dry_run else ""
        self.stdout.write(
            self.style.WARNING(
                f"{result_prefix}Cleanup showtimes: scope={cleanup_scope_count}, "
                f"deleted={deleted_count}, preserved_with_bookings={preserved_with_bookings}."
            )
        )

        if not movies:
            self.stdout.write(self.style.WARNING("No eligible movies found. Nothing to generate."))
            return

        created = 0
        existing = 0
        skipped_past = 0
        skipped_conflict = 0

        existing_slot_keys = set()
        intervals_by_hall_day = {}

        existing_rows = Showtime.objects.filter(
            hall__in=halls,
            start_time__date__gte=start_date,
            start_time__date__lte=end_date,
        ).values_list("hall_id", "start_time", "end_time")

        for hall_id, start_at, end_at in existing_rows:
            slot_key = (hall_id, start_at)
            existing_slot_keys.add(slot_key)

            day_key = timezone.localtime(start_at).date()
            interval_end = end_at or (start_at + timedelta(hours=3))
            intervals_by_hall_day.setdefault((hall_id, day_key), []).append((start_at, interval_end))

        for offset in range(days_ahead):
            day = start_date + timedelta(days=offset)
            available_movies = [movie for movie in movies if movie.release_date <= day]
            if not available_movies:
                continue

            for hall in halls:
                for slot_index, hour in enumerate(show_hours):
                    naive_start = datetime.combine(day, dt_time(hour=hour, minute=0))
                    start_time = timezone.make_aware(naive_start, timezone=tz)

                    # Avoid creating slots in the past or very near now.
                    if start_time <= now + timedelta(minutes=lead_minutes):
                        skipped_past += 1
                        continue

                    slot_key = (hall.id, start_time)
                    if slot_key in existing_slot_keys:
                        existing += 1
                        continue

                    movie = self._pick_movie(available_movies, hall.id, day, slot_index)
                    base_price = self._calculate_base_price(day=day, hour=hour, hall=hall)
                    end_time = start_time + timedelta(minutes=movie.duration_minutes + 15)

                    interval_key = (hall.id, day)
                    intervals = intervals_by_hall_day.setdefault(interval_key, [])
                    if self._has_overlap(start_time, end_time, intervals):
                        skipped_conflict += 1
                        continue

                    showtime = Showtime(
                        movie=movie,
                        hall=hall,
                        start_time=start_time,
                        base_price=base_price,
                        is_active=True,
                    )

                    if not dry_run:
                        showtime.save()
                    created += 1
                    existing_slot_keys.add(slot_key)
                    intervals.append((start_time, end_time))

        self.stdout.write(
            self.style.SUCCESS(
                f"{result_prefix}Showtime generation finished: "
                f"created={created}, existing={existing}, "
                f"skipped_past={skipped_past}, skipped_conflict={skipped_conflict}."
            )
        )

    @staticmethod
    def _is_schema_ready() -> bool:
        required_tables = {
            "cinema_cinema",
            "cinema_cinemahall",
            "cinema_movie",
            "cinema_showtime",
        }
        try:
            existing_tables = set(connection.introspection.table_names())
        except (OperationalError, ProgrammingError):
            return False
        return required_tables.issubset(existing_tables)

    @staticmethod
    def _parse_hours(raw_hours: str) -> list[int]:
        try:
            hours = sorted({int(part.strip()) for part in raw_hours.split(",") if part.strip()})
        except ValueError as exc:
            raise CommandError("--hours must be a comma-separated list of integers.") from exc

        if not hours:
            raise CommandError("--hours cannot be empty.")

        for hour in hours:
            if hour < 0 or hour > 23:
                raise CommandError("--hours values must be between 0 and 23.")

        return hours

    @staticmethod
    def _pick_movie(movies: list[Movie], hall_id: int, day: date, slot_index: int) -> Movie:
        idx = (hall_id * 97 + day.toordinal() * 13 + slot_index * 7) % len(movies)
        return movies[idx]

    @staticmethod
    def _calculate_base_price(day: date, hour: int, hall: CinemaHall) -> Decimal:
        price = Decimal("85000")

        if day.weekday() >= 5:  # Saturday/Sunday
            price += Decimal("10000")

        if hour >= 18:
            price += Decimal("15000")

        screen = (hall.screen_type or "").upper()
        if "IMAX" in screen or "4DX" in screen:
            price += Decimal("20000")
        elif "DOLBY" in screen:
            price += Decimal("10000")

        return price.quantize(Decimal("1"))

    @staticmethod
    def _has_overlap(start_at, end_at, intervals) -> bool:
        for existing_start, existing_end in intervals:
            if start_at < existing_end and end_at > existing_start:
                return True
        return False
