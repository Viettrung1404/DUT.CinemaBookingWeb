"""
Fetch Vietnamese movies from TMDB API and save with poster + backdrop.

Requirements:
  pip install requests
  Set TMDB_API_KEY in .env (get free key at https://www.themoviedb.org/settings/api)

Usage:
  python manage.py fetch_tmdb_movies
  python manage.py fetch_tmdb_movies --year-from 2020 --year-to 2026
  python manage.py fetch_tmdb_movies --overwrite
"""

import time
import io
import requests
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.core.files.base import ContentFile
from decouple import config

from cinema.models import Movie


TMDB_BASE = 'https://api.themoviedb.org/3'
IMG_BASE_POSTER = 'https://image.tmdb.org/t/p/w500'
IMG_BASE_BACKDROP = 'https://image.tmdb.org/t/p/w1280'

# TMDB genre IDs → Vietnamese labels
GENRE_MAP = {
    28: 'Hành động', 12: 'Phiêu lưu', 16: 'Hoạt hình',
    35: 'Hài', 80: 'Tội phạm', 99: 'Tài liệu',
    18: 'Tâm lý', 10751: 'Gia đình', 14: 'Huyền ảo',
    36: 'Lịch sử', 27: 'Kinh dị', 10402: 'Âm nhạc',
    9648: 'Bí ẩn', 10749: 'Tình cảm', 878: 'Khoa học viễn tưởng',
    10770: 'TV Movie', 53: 'Hồi hộp', 10752: 'Chiến tranh', 37: 'Cao bồi',
}

# Certification strings → our Movie.Rating values
RATING_KEYWORDS = {
    # Vietnam ratings (CGV/Vietnam Cinema)
    'P': 'P',
    'K': 'P',          # under 13 with parent — treat as P
    'T13': 'C13', 'C13': 'C13',
    'T16': 'C16', 'C16': 'C16',
    'T18': 'C18', 'C18': 'C18',
    # MPAA (US)
    'G': 'P',
    'PG': 'C13',
    'PG-13': 'C13',
    'R': 'C16',
    'NC-17': 'C18',
    # UK
    'U': 'P', 'PG': 'C13', '12': 'C13', '12A': 'C13',
    '15': 'C16', '18': 'C18',
    # Australia
    'G': 'P', 'PG': 'C13', 'M': 'C13', 'MA15+': 'C16', 'R18+': 'C18',
}


class Command(BaseCommand):
    help = 'Fetch Vietnamese cinema movies from TMDB API with real posters & backdrops'

    def add_arguments(self, parser):
        parser.add_argument('--year-from', type=int, default=2015)
        parser.add_argument('--year-to', type=int, default=2026)
        parser.add_argument('--overwrite', action='store_true',
                            help='Overwrite existing movie records')
        parser.add_argument('--no-images', action='store_true',
                            help='Skip downloading images (faster)')
        parser.add_argument('--max-pages', type=int, default=20,
                            help='Max TMDB pages to fetch per year (20 results/page)')

    def handle(self, *args, **options):
        api_key = config('TMDB_API_KEY', default='')
        if not api_key or api_key == 'your_tmdb_api_key_here':
            raise CommandError(
                '❌ Chưa cấu hình TMDB_API_KEY.\n'
                '1. Đăng ký miễn phí tại: https://www.themoviedb.org/settings/api\n'
                '2. Thêm vào .env: TMDB_API_KEY=your_key_here'
            )

        self.api_key = api_key
        self.overwrite = options['overwrite']
        self.download_images = not options['no_images']
        self.max_pages = options['max_pages']
        self.session = requests.Session()
        self.session.headers.update({'Accept': 'application/json'})

        year_from = options['year_from']
        year_to = options['year_to']

        self.stdout.write(f'🎬 Fetching Vietnamese movies {year_from}–{year_to} from TMDB...\n')

        total_created = 0
        total_updated = 0

        for year in range(year_from, year_to + 1):
            self.stdout.write(f'\n📅 Năm {year}:')
            created, updated = self._fetch_year(year)
            total_created += created
            total_updated += updated
            self.stdout.write(f'   → {created} tạo mới, {updated} cập nhật')

        self.stdout.write(self.style.SUCCESS(
            f'\n✅ Hoàn tất! Tổng: {total_created} phim mới, {total_updated} phim cập nhật.\n'
        ))

    # ─────────────────── FETCH BY YEAR ───────────────────

    def _fetch_year(self, year: int):
        created = updated = 0
        page = 1

        while page <= self.max_pages:
            data = self._tmdb_get('/discover/movie', {
                'with_origin_country': 'VN',
                'primary_release_year': year,
                'sort_by': 'revenue.desc',
                'page': page,
                'language': 'vi-VN',
            })
            if not data:
                break

            results = data.get('results', [])
            total_pages = data.get('total_pages', 1)

            for item in results:
                c, u = self._process_movie(item)
                created += c
                updated += u

            if page >= total_pages:
                break
            page += 1
            time.sleep(0.25)  # Respect TMDB rate limit (40 req/10s)

        return created, updated

    # ─────────────────── PROCESS MOVIE ───────────────────

    def _process_movie(self, item: dict):
        tmdb_id = item.get('id')
        title = item.get('title') or item.get('original_title', '')
        if not title:
            return 0, 0

        # Get full details (for runtime, countries, release_dates)
        details = self._tmdb_get(f'/movie/{tmdb_id}', {
            'append_to_response': 'release_dates',
            'language': 'vi-VN',
        })
        if not details:
            details = item

        release_str = details.get('release_date') or item.get('release_date', '')
        if not release_str:
            return 0, 0
        try:
            release_date = date.fromisoformat(release_str)
        except ValueError:
            return 0, 0

        # Map genre
        genre_ids = item.get('genre_ids', [])
        if not genre_ids and details.get('genres'):
            genre_ids = [g['id'] for g in details['genres']]
        genres = [GENRE_MAP.get(gid, '') for gid in genre_ids if gid in GENRE_MAP]
        genre_str = ', '.join(genres[:3]) if genres else 'Phim Việt'

        # ── Status ───────────────────────────────────────────────────────────
        # Step 1: trust TMDB's own status field for pre-release / canceled films.
        tmdb_status = (details.get('status') or '').strip()
        _PRE_RELEASE = {'Rumored', 'Planned', 'In Production', 'Post Production'}
        today = date.today()

        if tmdb_status in _PRE_RELEASE or release_date > today:
            status = Movie.Status.COMING_SOON
        else:
            # Step 2: prefer the Vietnam theatrical release date when available,
            # because `release_date` in details is the global primary release date
            # and may differ from when the film actually played in VN cinemas.
            vn_release = self._get_vn_release_date(details) or release_date

            days_since_vn = (today - vn_release).days
            # Vietnamese cinema runs are typically 3–6 weeks (21–42 days).
            # Use 45 days as a conservative ceiling for NOW_SHOWING.
            if days_since_vn > 45:
                status = Movie.Status.ENDED
            else:
                status = Movie.Status.NOW_SHOWING

        # Rating from release_dates
        rating = self._get_rating(details)

        # Director + cast from credits
        director, cast = self._get_credits(tmdb_id)

        # Description: prefer Vietnamese, fall back to original
        description = (
            details.get('overview') or item.get('overview', '')
        ).strip() or 'Phim chiếu rạp Việt Nam.'

        # Duration
        runtime = details.get('runtime') or 100

        # Trailer
        trailer_url = self._get_trailer_url(tmdb_id)

        # Is featured (popular films)
        is_featured = (details.get('popularity') or 0) > 20

        existing = Movie.objects.filter(title=title, release_date__year=release_date.year).first()

        if existing and not self.overwrite:
            # Metadata stays untouched, but still fill in missing images.
            if self.download_images:
                poster_path   = item.get('poster_path')   or details.get('poster_path')
                backdrop_path = item.get('backdrop_path') or details.get('backdrop_path')
                try:
                    self._save_poster(existing, poster_path)
                except Exception as e:
                    self.stderr.write(f'    ⚠ Poster error "{title}": {e}')
                try:
                    self._save_backdrop(existing, backdrop_path)
                except Exception as e:
                    self.stderr.write(f'    ⚠ Backdrop error "{title}": {e}')
            return 0, 0  # metadata not updated

        if existing:
            movie = existing
            created_flag = False
        else:
            movie = Movie(title=title)
            created_flag = True

        movie.original_title = details.get('original_title', title)
        movie.description = description
        movie.duration_minutes = max(runtime, 1)
        movie.genre = genre_str
        movie.director = director
        movie.cast = cast
        movie.release_date = release_date
        movie.trailer_url = trailer_url
        movie.status = status
        movie.rating = rating
        movie.language = 'Tiếng Việt'
        movie.is_featured = is_featured
        movie.is_active = True
        movie.save()  # generates slug

        # Download images
        if self.download_images:
            poster_path   = item.get('poster_path')   or details.get('poster_path')
            backdrop_path = item.get('backdrop_path') or details.get('backdrop_path')
            try:
                self._save_poster(movie, poster_path)
            except Exception as e:
                self.stderr.write(f'    ⚠ Poster error "{title}": {e}')
            try:
                self._save_backdrop(movie, backdrop_path)
            except Exception as e:
                self.stderr.write(f'    ⚠ Backdrop error "{title}": {e}')

        icon = '✓' if created_flag else '↺'
        self.stdout.write(f'   {icon} {title} ({release_date.year})')
        return (1, 0) if created_flag else (0, 1)

    # ─────────────────── HELPERS ───────────────────

    def _tmdb_get(self, endpoint: str, params: dict) -> dict | None:
        params['api_key'] = self.api_key
        try:
            r = self.session.get(f'{TMDB_BASE}{endpoint}', params=params, timeout=10)
            if r.status_code == 429:
                self.stdout.write('   ⏳ Rate limit, waiting 5s...')
                time.sleep(5)
                r = self.session.get(f'{TMDB_BASE}{endpoint}', params=params, timeout=10)
            r.raise_for_status()
            return r.json()
        except Exception:
            return None

    def _get_credits(self, tmdb_id: int):
        data = self._tmdb_get(f'/movie/{tmdb_id}/credits', {'language': 'vi-VN'})
        if not data:
            return '', ''
        crew = data.get('crew', [])
        directors = [p['name'] for p in crew if p.get('job') == 'Director']
        cast = [p['name'] for p in data.get('cast', [])[:8]]
        return ', '.join(directors[:2]), ', '.join(cast)

    def _get_trailer_url(self, tmdb_id: int) -> str:
        data = self._tmdb_get(f'/movie/{tmdb_id}/videos', {'language': 'vi-VN'})
        if data:
            for v in data.get('results', []):
                if v.get('type') == 'Trailer' and v.get('site') == 'YouTube':
                    return f"https://www.youtube.com/watch?v={v['key']}"
        # Fallback: try English trailers
        data = self._tmdb_get(f'/movie/{tmdb_id}/videos', {'language': 'en-US'})
        if data:
            for v in data.get('results', []):
                if v.get('type') == 'Trailer' and v.get('site') == 'YouTube':
                    return f"https://www.youtube.com/watch?v={v['key']}"
        return ''

    def _get_rating(self, details: dict) -> str:
        """Extract rating from TMDB release_dates, scanning all countries."""
        # Priority order: VN → US → AU → GB → then any country
        PRIORITY = ['VN', 'US', 'AU', 'GB']
        found: dict[str, str] = {}  # iso → rating

        try:
            rd = details.get('release_dates', {}).get('results', [])
            if not rd:
                # If append_to_response didn't work, call separately
                tmdb_id = details.get('id')
                if tmdb_id:
                    data = self._tmdb_get(f'/movie/{tmdb_id}/release_dates', {})
                    rd = (data or {}).get('results', [])

            for country in rd:
                iso = country.get('iso_3166_1', '')
                for rd_item in country.get('release_dates', []):
                    cert = rd_item.get('certification', '').strip().upper()
                    if cert and cert in RATING_KEYWORDS:
                        found[iso] = RATING_KEYWORDS[cert]
                        break

            # Return highest-priority found rating
            for iso in PRIORITY:
                if iso in found:
                    return found[iso]
            # Any country
            if found:
                return next(iter(found.values()))

        except Exception:
            pass

        return Movie.Rating.P  # Safe default = 'P'

    def _get_vn_release_date(self, details: dict) -> date | None:
        """Return the Vietnamese theatrical release date from TMDB release_dates[].

        TMDB release type codes:
          1 = Premiere, 2 = Theatrical (limited), 3 = Theatrical, 4 = Digital,
          5 = Physical, 6 = TV
        We prefer type 3 (Theatrical), then 2, then any VN date.
        """
        try:
            rd_results = details.get('release_dates', {}).get('results', [])
            if not rd_results:
                tmdb_id = details.get('id')
                if tmdb_id:
                    data = self._tmdb_get(f'/movie/{tmdb_id}/release_dates', {})
                    rd_results = (data or {}).get('results', [])

            vn_entry = next(
                (c for c in rd_results if c.get('iso_3166_1') == 'VN'), None
            )
            if not vn_entry:
                return None

            dates_by_type: dict[int, date] = {}
            for rd_item in vn_entry.get('release_dates', []):
                raw = (rd_item.get('release_date') or '')[:10]
                rtype = rd_item.get('type', 0)
                if raw:
                    try:
                        dates_by_type[rtype] = date.fromisoformat(raw)
                    except ValueError:
                        pass

            # Prefer theatrical (type 3), then limited theatrical (type 2), then any
            for preferred_type in (3, 2, 1, 4, 5, 6):
                if preferred_type in dates_by_type:
                    return dates_by_type[preferred_type]

        except Exception:
            pass
        return None

    def _save_poster(self, movie: Movie, path: str | None):
        if not path:
            return
        if movie.poster:
            # Image already stored — only re-download when --overwrite is set
            if not self.overwrite:
                return
        url = f'{IMG_BASE_POSTER}{path}'
        r = self.session.get(url, timeout=15)
        r.raise_for_status()
        fname = f'{movie.slug}_poster.jpg'
        movie.poster.save(fname, ContentFile(r.content), save=True)

    def _save_backdrop(self, movie: Movie, path: str | None):
        if not path:
            return
        if movie.backdrop:
            # Image already stored — only re-download when --overwrite is set
            if not self.overwrite:
                return
        url = f'{IMG_BASE_BACKDROP}{path}'
        r = self.session.get(url, timeout=15)
        r.raise_for_status()
        fname = f'{movie.slug}_backdrop.jpg'
        movie.backdrop.save(fname, ContentFile(r.content), save=True)
