import re
from difflib import SequenceMatcher

from django.db.models import Q
from django.urls import reverse

from cinema.models import Movie


class CatalogService:
    STOPWORDS = {
        'phim', 'cho', 'toi', 'moi', 'muon', 'xem', 'co', 'nao', 'khong',
        'toi', 'la', 'nhung', 'nay', 'kia', 'voi', 'giong', 'hay', 'duoc',
    }

    def to_movie_card(self, movie: Movie) -> dict:
        poster_url = movie.poster.url if movie.poster else ''
        return {
            'id': movie.id,
            'title': movie.title,
            'genre': movie.genre,
            'duration_minutes': movie.duration_minutes,
            'rating': movie.rating,
            'description': movie.description,
            'trailer_url': movie.trailer_url,
            'poster_url': poster_url,
            'detail_url': reverse('cinema:movie_detail', kwargs={'slug': movie.slug}),
        }

    def find_best_movie(self, raw_query: str | None) -> Movie | None:
        if not raw_query:
            return None

        query = raw_query.strip()
        if not query:
            return None

        queryset = Movie.objects.filter(is_active=True)
        title_filter = Q(title__icontains=query) | Q(original_title__icontains=query)
        tokens = [
            token for token in re.split(r'\s+', query)
            if token and token.lower() not in self.STOPWORDS and len(token) >= 2
        ]
        for token in tokens:
            title_filter |= Q(title__icontains=token) | Q(original_title__icontains=token)

        candidates = list(
            queryset.filter(title_filter)
            .order_by('-is_featured', '-release_date')[:30]
        )
        if not candidates:
            return None

        best = max(candidates, key=lambda movie: self._score_match(query, movie))
        return best

    def _score_match(self, query: str, movie: Movie) -> float:
        query_text = query.lower().strip()
        title_score = SequenceMatcher(None, query_text, movie.title.lower()).ratio()
        origin_score = SequenceMatcher(None, query_text, (movie.original_title or '').lower()).ratio()

        contains_bonus = 0.0
        if query_text in movie.title.lower() or query_text in (movie.original_title or '').lower():
            contains_bonus += 0.35

        return max(title_score, origin_score) + contains_bonus
