import re
import unicodedata

from .catalog_service import CatalogService
from .showtime_service import ShowtimeService


class BookingService:
    def __init__(self):
        self.catalog_service = CatalogService()
        self.showtime_service = ShowtimeService()

    def suggest_booking(self, entities: dict, message: str, context: dict, user_profile: dict | None = None) -> dict:
        normalized = self._normalize(message)
        quantity = self._resolve_quantity(entities, normalized)

        movie_title = (entities.get('movie_title') or '').strip()
        if not movie_title:
            movie_title = (context.get('last_movie_title') or '').strip()

        movie = self.catalog_service.find_best_movie(movie_title)
        if movie is None:
            if movie_title:
                return {
                    'status': 'movie_not_found',
                    'requested_movie_title': movie_title,
                    'quantity': quantity,
                    'showtimes': [],
                    'message': (
                        f"Hiện mình chưa tìm thấy phim '{movie_title}' trong lịch chiếu. "
                        'Mình sẽ gợi ý các phim đang chiếu để bạn chọn nhanh.'
                    ),
                }
            return {
                'status': 'need_movie',
                'quantity': quantity,
                'showtimes': [],
                'message': 'Ban muon dat phim nao? Hay noi ten phim de minh tim suat chieu phu hop.',
            }

        date_hint = (entities.get('datetime') or '').strip()
        time_hint = (entities.get('time') or '').strip()

        if not date_hint:
            if 'toi nay' in normalized:
                date_hint = 'tonight'
            elif 'ngay mai' in normalized:
                date_hint = 'tomorrow'
            else:
                date_hint = 'today'

        showtimes = self.showtime_service.list_showtimes(
            movie=movie,
            date_hint=date_hint,
            time_hint=time_hint,
            limit=6,
            user_profile=user_profile,
        )

        if not showtimes and time_hint:
            showtimes = self.showtime_service.list_showtimes(
                movie=movie,
                date_hint=date_hint,
                time_hint='',
                limit=6,
                user_profile=user_profile,
            )

        if not showtimes:
            return {
                'status': 'no_showtime',
                'movie': self.catalog_service.to_movie_card(movie),
                'quantity': quantity,
                'showtimes': [],
                'message': 'Hien phim nay chua co suat chieu phu hop. Ban muon doi ngay khac khong?',
            }

        return {
            'status': 'ready',
            'movie': self.catalog_service.to_movie_card(movie),
            'quantity': quantity,
            'showtimes': showtimes,
            'message': 'Minh da tim thay suat chieu phu hop. Ban chon mot suat de vao buoc chon ghe.',
        }

    def _resolve_quantity(self, entities: dict, normalized_message: str) -> int:
        parsed = entities.get('ticket_quantity')
        if isinstance(parsed, int) and parsed > 0:
            return parsed

        match = re.search(r'(\d+)\s*(ve|ve\b)', normalized_message)
        if match:
            value = int(match.group(1))
            if value > 0:
                return value
        return 1

    def _normalize(self, value: str) -> str:
        text = unicodedata.normalize('NFD', value.lower())
        text = ''.join(char for char in text if unicodedata.category(char) != 'Mn')
        return text
