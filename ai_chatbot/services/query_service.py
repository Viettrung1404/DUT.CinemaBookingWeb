"""
QueryService — truy vấn database theo intent đã phân loại.
Sử dụng Django ORM để query cinema, bookings models.
"""

import logging
import unicodedata
from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone
from django.db.models import Q

from cinema.models import Movie, Showtime, Cinema, CinemaHall, SeatCategory
from bookings.models import Booking, Ticket

logger = logging.getLogger(__name__)


class QueryService:
    """Truy vấn DB cinema dựa trên intent và entities."""

    @staticmethod
    def _normalize_text(value: str) -> str:
        if not value:
            return ""
        normalized = unicodedata.normalize("NFD", value)
        stripped = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
        return stripped.lower().strip()

    def _match_movie_ids_by_name(self, name: str) -> list[int]:
        normalized = self._normalize_text(name)
        if not normalized:
            return []
        ids = []
        for movie in Movie.objects.filter(is_active=True).only("id", "title", "original_title"):
            title = self._normalize_text(movie.title)
            original = self._normalize_text(movie.original_title or "")
            if normalized in title or (original and normalized in original):
                ids.append(movie.id)
        return ids

    def _match_cinema_ids_by_name(self, name: str) -> list[int]:
        normalized = self._normalize_text(name)
        if not normalized:
            return []
        ids = []
        for cinema in Cinema.objects.only("id", "name"):
            if normalized in self._normalize_text(cinema.name):
                ids.append(cinema.id)
        return ids

    def _match_cinema_ids_by_city(self, city: str) -> list[int]:
        normalized = self._normalize_text(city)
        if not normalized:
            return []
        ids = []
        for cinema in Cinema.objects.only("id", "city"):
            if normalized in self._normalize_text(cinema.city or ""):
                ids.append(cinema.id)
        return ids

    def get_now_showing(self, city: str | None = None) -> list[dict]:
        """Lấy danh sách phim đang chiếu."""
        qs = Movie.objects.filter(
            status=Movie.Status.NOW_SHOWING,
            is_active=True
        )

        if city:
            cinema_ids = self._match_cinema_ids_by_city(city)
            showtime_qs = Showtime.objects.filter(
                is_active=True,
                start_time__gte=timezone.now(),
            )
            if cinema_ids:
                showtime_qs = showtime_qs.filter(hall__cinema_id__in=cinema_ids)
            else:
                showtime_qs = showtime_qs.filter(hall__cinema__city__icontains=city)

            movie_ids = list(showtime_qs.values_list("movie_id", flat=True).distinct())
            if movie_ids:
                qs = qs.filter(id__in=movie_ids)
            else:
                return []

        movies = qs.order_by('-is_featured', '-release_date')[:10]

        return [self._movie_to_dict(m) for m in movies]

    def get_coming_soon(self, city: str | None = None) -> list[dict]:
        """Lấy danh sách phim sắp chiếu."""
        qs = Movie.objects.filter(
            status=Movie.Status.COMING_SOON,
            is_active=True
        )

        if city:
            cinema_ids = self._match_cinema_ids_by_city(city)
            showtime_qs = Showtime.objects.filter(
                is_active=True,
                start_time__gte=timezone.now(),
            )
            if cinema_ids:
                showtime_qs = showtime_qs.filter(hall__cinema_id__in=cinema_ids)
            else:
                showtime_qs = showtime_qs.filter(hall__cinema__city__icontains=city)

            movie_ids = list(showtime_qs.values_list("movie_id", flat=True).distinct())
            if movie_ids:
                qs = qs.filter(id__in=movie_ids)
            else:
                return []

        movies = qs.order_by('release_date')[:10]

        return [self._movie_to_dict(m) for m in movies]

    def search_movie(self, name: str) -> list[dict]:
        """Tìm phim theo tên (fuzzy)."""
        if not name:
            return []

        movies = Movie.objects.filter(
            Q(title__icontains=name) | Q(original_title__icontains=name),
            is_active=True
        )[:5]

        return [self._movie_to_dict(m, detail=True) for m in movies]

    def get_showtimes(
        self,
        movie_name: str = None,
        target_date: date = None,
        cinema_name: str = None,
        city: str = None
    ) -> dict:
        """Lấy lịch chiếu theo phim/ngày/rạp. Trả về dict có showtimes + metadata."""
        now = timezone.now()
        qs = Showtime.objects.filter(
            is_active=True,
            start_time__gte=now,
        ).select_related('movie', 'hall', 'hall__cinema')

        if movie_name:
            movie_ids = self._match_movie_ids_by_name(movie_name)
            if movie_ids:
                qs = qs.filter(movie_id__in=movie_ids)
            else:
                qs = qs.filter(movie__title__icontains=movie_name)

        if target_date:
            qs = qs.filter(start_time__date=target_date)
        else:
            # Mặc định: lịch chiếu 7 ngày tới
            qs = qs.filter(
                start_time__date__lte=now.date() + timedelta(days=7)
            )

        if cinema_name:
            cinema_ids = self._match_cinema_ids_by_name(cinema_name)
            if cinema_ids:
                qs = qs.filter(hall__cinema_id__in=cinema_ids)
            else:
                qs = qs.filter(hall__cinema__name__icontains=cinema_name)

        if city:
            cinema_ids = self._match_cinema_ids_by_city(city)
            if cinema_ids:
                qs = qs.filter(hall__cinema_id__in=cinema_ids)
            else:
                qs = qs.filter(hall__cinema__city__icontains=city)

        showtimes = qs.order_by('start_time')[:15]
        filtered = []
        seen_ids = set()
        for showtime in showtimes:
            if showtime.id in seen_ids:
                continue
            item = self._showtime_to_dict(showtime)
            if item.get("is_bookable") and item.get("available_seats", 0) > 0:
                filtered.append(item)
                seen_ids.add(showtime.id)
        result = {"showtimes": filtered}

        if not result["showtimes"] and (city or cinema_name):
            location = cinema_name or city
            result["location_filtered"] = True
            result["location_hint"] = location

        # Nếu không tìm thấy lịch chiếu và có tên phim -> kiểm tra phim tồn tại
        if not result["showtimes"] and movie_name:
            movie = Movie.objects.filter(
                Q(title__icontains=movie_name) | Q(original_title__icontains=movie_name),
                is_active=True
            ).first()
            if movie:
                result["movie_exists"] = True
                result["movie_title"] = movie.title
                result["movie_status"] = movie.status
                result["movie_status_display"] = movie.get_status_display()
                result["movie_slug"] = movie.slug
                if movie.status == Movie.Status.COMING_SOON:
                    result["release_date"] = movie.release_date.strftime('%d/%m/%Y')

        return result

    def get_ticket_price(self, movie_name: str = None) -> dict:
        """Lấy thông tin giá vé cho phim."""
        now = timezone.now()
        qs = Showtime.objects.filter(
            is_active=True,
            start_time__gte=now,
        ).select_related('movie')

        if movie_name:
            movie_ids = self._match_movie_ids_by_name(movie_name)
            if movie_ids:
                qs = qs.filter(movie_id__in=movie_ids)
            else:
                qs = qs.filter(movie__title__icontains=movie_name)

        showtime = qs.first()
        if not showtime:
            return {"found": False, "message": "Không tìm thấy suất chiếu."}

        # Lấy giá cơ bản + phụ thu theo loại ghế
        categories = SeatCategory.objects.filter(is_active=True).order_by('display_order')
        prices = []
        for cat in categories:
            surcharge = cat.calculate_surcharge(showtime.base_price)
            final = showtime.base_price + surcharge
            prices.append({
                "category": cat.name,
                "base_price": int(showtime.base_price),
                "surcharge": int(surcharge),
                "total": int(final),
            })

        return {
            "found": True,
            "movie": showtime.movie.title,
            "base_price": int(showtime.base_price),
            "prices": prices,
        }

    def check_seat_availability(
        self,
        movie_name: str = None,
        seat_category: str = None
    ) -> dict:
        """Kiểm tra ghế trống cho suất chiếu."""
        now = timezone.now()
        qs = Showtime.objects.filter(
            is_active=True,
            start_time__gte=now,
        ).select_related('movie', 'hall')

        if movie_name:
            qs = qs.filter(movie__title__icontains=movie_name)

        showtime = qs.first()
        if not showtime:
            return {"found": False, "message": "Không tìm thấy suất chiếu."}

        available = showtime.get_available_seats()

        if seat_category:
            available = available.filter(
                category__name__icontains=seat_category
            )

        total_available = available.count()
        total_capacity = showtime.hall.seats.filter(
            is_active=True, is_aisle=False
        ).count()

        # Phân nhóm theo loại ghế
        by_category = {}
        for seat in available.select_related('category'):
            cat_name = seat.category.name
            by_category[cat_name] = by_category.get(cat_name, 0) + 1

        return {
            "found": True,
            "movie": showtime.movie.title,
            "showtime": showtime.start_time.strftime('%H:%M %d/%m'),
            "hall": str(showtime.hall),
            "total_available": total_available,
            "total_capacity": total_capacity,
            "by_category": by_category,
            "showtime_id": showtime.id,
        }

    def get_user_bookings(self, user) -> list[dict]:
        """Lấy danh sách booking của user."""
        if not user or not user.is_authenticated:
            return []

        bookings = Booking.objects.filter(
            user=user
        ).select_related(
            'showtime', 'showtime__movie', 'showtime__hall'
        ).order_by('-created_at')[:5]

        result = []
        for b in bookings:
            result.append({
                "code": b.booking_code,
                "movie": b.showtime.movie.title,
                "showtime": b.showtime.start_time.strftime('%H:%M %d/%m/%Y'),
                "hall": str(b.showtime.hall),
                "status": b.get_status_display(),
                "status_raw": b.status,
                "total": int(b.total_price),
                "tickets": b.tickets.count(),
            })
        return result

    def get_genre_recommendations(self, genre: str) -> list[dict]:
        """Gợi ý phim theo thể loại."""
        if not genre:
            return []

        movies = Movie.objects.filter(
            genre__icontains=genre,
            is_active=True,
            status__in=[Movie.Status.NOW_SHOWING, Movie.Status.COMING_SOON],
        ).order_by('-is_featured', '-release_date')[:5]

        return [self._movie_to_dict(m) for m in movies]

    # ── Helpers ──

    def _movie_to_dict(self, movie: Movie, detail=False) -> dict:
        data = {
            "title": movie.title,
            "genre": movie.genre,
            "status": movie.get_status_display(),
            "status_raw": movie.status,
            "duration": movie.duration_formatted,
            "rating": movie.get_rating_display(),
            "slug": movie.slug,
        }
        if detail:
            data.update({
                "description": movie.description[:200],
                "director": movie.director,
                "cast": movie.cast[:100] if movie.cast else '',
                "release_date": movie.release_date.strftime('%d/%m/%Y'),
                "language": movie.language,
            })
        return data

    def _showtime_to_dict(self, showtime: Showtime) -> dict:
        available_seats = showtime.get_available_seats().count()
        return {
            "id": showtime.id,
            "movie": showtime.movie.title,
            "movie_slug": showtime.movie.slug,
            "hall": str(showtime.hall),
            "cinema": showtime.hall.cinema.name,
            "city": showtime.hall.cinema.city,
            "time": showtime.start_time.strftime('%H:%M'),
            "date": showtime.start_time.strftime('%d/%m/%Y'),
            "base_price": int(showtime.base_price),
            "is_bookable": showtime.is_bookable,
            "available_seats": available_seats,
        }
