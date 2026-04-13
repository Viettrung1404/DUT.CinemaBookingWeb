import re
import unicodedata

from cinema.models import Movie

from .catalog_service import CatalogService


def _normalize(value: str) -> str:
    text = unicodedata.normalize('NFD', value.lower())
    text = ''.join(char for char in text if unicodedata.category(char) != 'Mn')
    return text


class RecommendationService:
    GENRE_ALIASES = {
        'hanh dong': ['hanh dong', 'action', 'sieu anh hung'],
        'kinh di': ['kinh di', 'horror', 'ma'],
        'hai': ['hai', 'comedy', 'vui'],
        'vien tuong': ['vien tuong', 'sci-fi', 'khoa hoc vien tuong'],
        'lang man': ['lang man', 'romance', 'tinh cam'],
        'hoat hinh': ['hoat hinh', 'animation', 'anime'],
        'phieu luu': ['phieu luu', 'adventure'],
    }

    MOOD_TO_GENRE_HINT = {
        'vui': ['hai', 'phieu luu'],
        'gay can': ['hanh dong', 'kinh di'],
        'nhe nhang': ['lang man', 'hai'],
        'cam dong': ['lang man'],
    }

    def __init__(self):
        self.catalog_service = CatalogService()

    def recommend(self, entities: dict, message: str, limit: int = 5, user_profile: dict | None = None) -> list[dict]:
        query = Movie.objects.filter(is_active=True, status=Movie.Status.NOW_SHOWING)

        genre = (entities.get('genre') or '').strip()
        mood = (entities.get('mood') or '').strip()
        max_duration = entities.get('max_duration')
        reference_movie = (entities.get('reference_movie') or '').strip()

        genre_candidates = self._collect_genre_terms(genre, mood)
        if genre_candidates:
            filtered = query.none()
            for term in genre_candidates:
                filtered = filtered | query.filter(genre__icontains=term)
            query = filtered.distinct()

        if isinstance(max_duration, int) and max_duration > 0:
            query = query.filter(duration_minutes__lte=max_duration)

        if reference_movie:
            matched = self.catalog_service.find_best_movie(reference_movie)
            if matched and matched.genre:
                q_ref = query.filter(genre__icontains=matched.genre)
                if q_ref.exists():
                    query = q_ref

        movies = list(query.order_by('-is_featured', '-release_date')[: max(limit * 4, 8)])
        if not movies:
            movies = list(
                Movie.objects.filter(is_active=True, status=Movie.Status.NOW_SHOWING)
                .order_by('-is_featured', '-release_date')[: max(limit * 3, 8)]
            )

        ranked_movies = self._rank_movies(movies=movies, user_profile=user_profile or {})
        movies = ranked_movies[:limit]

        return [self.catalog_service.to_movie_card(movie) for movie in movies[:limit]]

    def _rank_movies(self, movies: list[Movie], user_profile: dict) -> list[Movie]:
        preferred_genres = [_normalize(item) for item in (user_profile.get('preferred_genres') or [])]

        def score(movie: Movie) -> tuple:
            movie_genre = _normalize(movie.genre or '')
            genre_boost = 0
            if preferred_genres:
                for preferred in preferred_genres:
                    if preferred and preferred in movie_genre:
                        genre_boost += 2

            featured_boost = 1 if movie.is_featured else 0
            return (genre_boost, featured_boost, movie.release_date)

        return sorted(movies, key=score, reverse=True)

    def _collect_genre_terms(self, genre: str, mood: str) -> list[str]:
        terms: list[str] = []
        genre_norm = _normalize(genre)
        mood_norm = _normalize(mood)

        if genre_norm:
            for key, aliases in self.GENRE_ALIASES.items():
                if genre_norm == key or genre_norm in aliases:
                    terms.extend(aliases)
            if not terms:
                terms.extend(re.split(r'[,/\\-]', genre_norm))

        if mood_norm:
            for mood_key, genres in self.MOOD_TO_GENRE_HINT.items():
                if mood_key in mood_norm:
                    terms.extend(genres)

        compact_terms = []
        for item in terms:
            cleaned = item.strip()
            if cleaned and cleaned not in compact_terms:
                compact_terms.append(cleaned)
        return compact_terms
