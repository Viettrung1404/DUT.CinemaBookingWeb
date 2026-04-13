from collections import Counter
import re
import unicodedata

from bookings.models import Booking


def _normalize(value: str) -> str:
    text = unicodedata.normalize('NFD', (value or '').lower())
    return ''.join(char for char in text if unicodedata.category(char) != 'Mn')


class PersonalizationService:
    def build_profile(self, user) -> dict:
        if not user or not getattr(user, 'is_authenticated', False):
            return {
                'is_personalized': False,
                'preferred_genres': [],
                'preferred_cinemas': [],
                'preferred_hour': None,
            }

        bookings = (
            Booking.objects.filter(user=user, status=Booking.Status.CONFIRMED)
            .select_related('showtime', 'showtime__movie', 'showtime__hall', 'showtime__hall__cinema')
            .order_by('-created_at')[:80]
        )

        if not bookings:
            return {
                'is_personalized': False,
                'preferred_genres': [],
                'preferred_cinemas': [],
                'preferred_hour': None,
            }

        genre_counter: Counter[str] = Counter()
        cinema_counter: Counter[str] = Counter()
        hour_counter: Counter[int] = Counter()

        for booking in bookings:
            showtime = booking.showtime
            if not showtime:
                continue

            movie = showtime.movie
            if movie and movie.genre:
                for genre in self._extract_genre_tokens(movie.genre):
                    genre_counter[genre] += 1

            cinema = showtime.hall.cinema if showtime.hall_id else None
            if cinema and cinema.name:
                cinema_counter[cinema.name] += 1

            if showtime.start_time:
                hour_counter[showtime.start_time.hour] += 1

        preferred_genres = [genre for genre, _count in genre_counter.most_common(3)]
        preferred_cinemas = [cinema for cinema, _count in cinema_counter.most_common(2)]
        preferred_hour = hour_counter.most_common(1)[0][0] if hour_counter else None

        return {
            'is_personalized': True,
            'preferred_genres': preferred_genres,
            'preferred_cinemas': preferred_cinemas,
            'preferred_hour': preferred_hour,
        }

    def profile_note(self, profile: dict) -> str:
        if not profile.get('is_personalized'):
            return ''

        parts = []
        genres = profile.get('preferred_genres') or []
        cinemas = profile.get('preferred_cinemas') or []
        hour = profile.get('preferred_hour')

        if genres:
            parts.append(f"the loai ban hay xem: {', '.join(genres[:2])}")
        if cinemas:
            parts.append(f"rap yeu thich: {', '.join(cinemas[:1])}")
        if isinstance(hour, int):
            parts.append(f"khung gio thuong dat: {hour:02d}:00")

        return '; '.join(parts)

    def _extract_genre_tokens(self, raw: str) -> list[str]:
        normalized = _normalize(raw)
        tokens = []
        for part in re.split(r'[,/\\|\-]', normalized):
            item = part.strip()
            if item and item not in tokens:
                tokens.append(item)
        return tokens
