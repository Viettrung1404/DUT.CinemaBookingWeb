import re
from datetime import datetime, time, timedelta

from django.urls import reverse
from django.utils import timezone

from cinema.models import Movie, Showtime


class ShowtimeService:
    def list_showtimes(
        self,
        movie: Movie | None = None,
        date_hint: str = '',
        time_hint: str = '',
        limit: int = 12,
        user_profile: dict | None = None,
    ) -> list[dict]:
        now = timezone.localtime()
        start_dt, end_dt = self._resolve_date_range(date_hint)

        queryset = Showtime.objects.filter(
            is_active=True,
            start_time__gte=max(now, start_dt),
            start_time__lte=end_dt,
        ).select_related('movie', 'hall', 'hall__cinema')

        if movie is not None:
            queryset = queryset.filter(movie=movie)

        hour = self._extract_hour(time_hint)
        if hour is not None:
            queryset = queryset.filter(start_time__hour=hour)

        showtimes = list(queryset.order_by('start_time')[: max(limit * 4, 12)])
        showtimes = self._rank_showtimes(showtimes=showtimes, user_profile=user_profile or {})[:limit]

        payload = []
        for showtime in showtimes:
            start_local = timezone.localtime(showtime.start_time)
            payload.append({
                'id': showtime.id,
                'movie_id': showtime.movie_id,
                'movie_title': showtime.movie.title,
                'cinema_name': showtime.hall.cinema.name,
                'hall_name': showtime.hall.name,
                'start_time_iso': start_local.isoformat(),
                'start_time_text': start_local.strftime('%d/%m %H:%M'),
                'booking_url': reverse('bookings:select_seats', kwargs={'showtime_id': showtime.id}),
            })
        return payload

    def _rank_showtimes(self, showtimes: list[Showtime], user_profile: dict) -> list[Showtime]:
        preferred_cinemas = [item.lower() for item in (user_profile.get('preferred_cinemas') or [])]
        preferred_hour = user_profile.get('preferred_hour')

        def score(item: Showtime) -> tuple:
            cinema_name = item.hall.cinema.name.lower() if item.hall_id and item.hall.cinema_id else ''
            cinema_boost = 2 if cinema_name and cinema_name in preferred_cinemas else 0

            hour_penalty = 0
            if isinstance(preferred_hour, int) and item.start_time:
                start_local = timezone.localtime(item.start_time)
                hour_penalty = abs(start_local.hour - preferred_hour)

            start_local = timezone.localtime(item.start_time)
            return (cinema_boost, -hour_penalty, -start_local.timestamp())

        return sorted(showtimes, key=score, reverse=True)

    def _resolve_date_range(self, date_hint: str) -> tuple[datetime, datetime]:
        local_now = timezone.localtime()
        today = local_now.date()

        normalized = (date_hint or '').strip().lower()
        if normalized in {'today', 'hom nay'}:
            target = today
        elif normalized in {'tonight', 'toi nay'}:
            target = today
        elif normalized in {'tomorrow', 'ngay mai'}:
            target = today + timedelta(days=1)
        else:
            target = self._parse_date_str(normalized) or today

        day_start = datetime.combine(target, time(0, 0, 0))
        day_end = datetime.combine(target, time(23, 59, 59))

        start_dt = timezone.make_aware(day_start, timezone.get_current_timezone())
        end_dt = timezone.make_aware(day_end, timezone.get_current_timezone())

        if normalized in {'tonight', 'toi nay'}:
            start_dt = max(start_dt, timezone.make_aware(datetime.combine(target, time(18, 0, 0))))

        return start_dt, end_dt

    def _parse_date_str(self, value: str) -> datetime.date | None:
        if not value:
            return None
        patterns = ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%d/%m')
        today = timezone.localdate()

        for pattern in patterns:
            try:
                parsed = datetime.strptime(value, pattern)
                if pattern == '%d/%m':
                    candidate = parsed.replace(year=today.year).date()
                    if candidate < today:
                        candidate = candidate.replace(year=today.year + 1)
                    return candidate
                return parsed.date()
            except ValueError:
                continue
        return None

    def _extract_hour(self, time_hint: str) -> int | None:
        if not time_hint:
            return None

        matched = re.search(r'(\d{1,2})', time_hint)
        if not matched:
            return None

        hour = int(matched.group(1))
        if 0 <= hour <= 23:
            return hour
        return None
