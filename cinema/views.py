"""
Cinema views: Home, Movie list/detail, Showtime.
"""

from datetime import datetime, timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, DetailView
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Case, Count, IntegerField, Max, Q, Value, When
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from django.utils import timezone

from .models import Movie, Cinema, Showtime, SeatCategory, MovieFavorite, MovieReview


REVIEWS_PER_PAGE = 5


def _parse_positive_int(value, default=1):
    try:
        parsed = int((value or '').strip())
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _parse_star_filter(params):
    raw = (params.get('stars') or '').strip()
    if raw in {'1', '2', '3', '4', '5'}:
        return int(raw)
    return None


def _build_review_page_links(page_obj):
    total = page_obj.paginator.num_pages
    current = page_obj.number

    if total <= 7:
        return list(range(1, total + 1))

    window = 2
    left = max(2, current - window)
    right = min(total - 1, current + window)

    links = [1]
    if left > 2:
        links.append(None)

    links.extend(range(left, right + 1))

    if right < total - 1:
        links.append(None)
    links.append(total)

    result = []
    for item in links:
        if item is None:
            if result and result[-1] is None:
                continue
            result.append(None)
            continue
        if item in result:
            continue
        result.append(item)
    return result


def _render_reviews_fragment(movie, request, *, stars_filter=None, page_number=1):
    all_reviews = MovieReview.objects.filter(movie=movie)
    summary = all_reviews.aggregate(avg=Avg('rating'), count=Count('id'), latest=Max('updated_at'))
    avg_rating = float(summary['avg'] or 0)
    review_count = int(summary['count'] or 0)
    latest_updated = summary['latest']

    reviews_qs = all_reviews.select_related('user', 'movie')

    if stars_filter is not None:
        reviews_qs = reviews_qs.filter(rating=stars_filter)

    if request.user.is_authenticated:
        reviews_qs = reviews_qs.annotate(
            mine_first=Case(
                When(user=request.user, then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            )
        ).order_by('mine_first', '-created_at')
    else:
        reviews_qs = reviews_qs.order_by('-created_at')

    paginator = Paginator(reviews_qs, REVIEWS_PER_PAGE)
    page_obj = paginator.get_page(page_number)
    page_links = _build_review_page_links(page_obj)

    reviews_html = render_to_string(
        'cinema/partials/reviews_list.html',
        {
            'reviews_page_obj': page_obj,
            'reviews_page_links': page_links,
            'stars_filter': stars_filter,
            'star_range': range(1, 6),
        },
        request=request,
    )

    return {
        'avg_rating': round(avg_rating, 1),
        'review_count': review_count,
        'latest_updated': latest_updated.isoformat() if latest_updated else '',
        'stars_filter': stars_filter,
        'page_number': page_obj.number,
        'reviews_html': reviews_html,
    }


@ensure_csrf_cookie
def home(request):
    featured = Movie.objects.filter(status=Movie.Status.NOW_SHOWING, is_featured=True, is_active=True)[:5]
    now_showing = Movie.objects.filter(status=Movie.Status.NOW_SHOWING, is_active=True).order_by('-release_date')[:8]
    coming_soon = Movie.objects.filter(status=Movie.Status.COMING_SOON, is_active=True).order_by('release_date')[:6]
    cinemas = Cinema.objects.filter(is_active=True)[:6]

    favorite_movie_ids = set()
    if request.user.is_authenticated:
        movie_ids = {m.id for m in list(featured) + list(now_showing) + list(coming_soon)}
        if movie_ids:
            favorite_movie_ids = set(
                MovieFavorite.objects.filter(
                    user=request.user,
                    movie_id__in=movie_ids,
                ).values_list('movie_id', flat=True)
            )
    return render(request, 'cinema/home.html', {
        'featured': featured,
        'now_showing': now_showing,
        'coming_soon': coming_soon,
        'cinemas': cinemas,
        'favorite_movie_ids': favorite_movie_ids,
    })


@method_decorator(ensure_csrf_cookie, name='dispatch')
class MovieListView(ListView):
    model = Movie
    template_name = 'cinema/movie_list.html'
    context_object_name = 'movies'
    paginate_by = 12

    def get_queryset(self):
        qs = Movie.objects.filter(is_active=True)
        status = self.request.GET.get('status')
        if status in ['NOW_SHOWING', 'COMING_SOON']:
            qs = qs.filter(status=status)
        genre = self.request.GET.get('genre', '').strip()
        if genre:
            qs = qs.filter(genre__icontains=genre)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(director__icontains=q) | Q(cast__icontains=q))
        return qs.order_by('-release_date')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['genres'] = Movie.objects.filter(is_active=True).values_list('genre', flat=True).distinct()
        ctx['current_status'] = self.request.GET.get('status', '')
        ctx['current_genre'] = self.request.GET.get('genre', '')
        ctx['search_q'] = self.request.GET.get('q', '')

        movies = ctx.get('movies') or []
        if self.request.user.is_authenticated and movies:
            movie_ids = [m.id for m in movies]
            favorite_ids = set(
                MovieFavorite.objects.filter(
                    user=self.request.user,
                    movie_id__in=movie_ids,
                ).values_list('movie_id', flat=True)
            )
            ctx['favorite_movie_ids'] = favorite_ids
        else:
            ctx['favorite_movie_ids'] = set()
        return ctx


@method_decorator(ensure_csrf_cookie, name='dispatch')
class MovieDetailView(DetailView):
    model = Movie
    template_name = 'cinema/movie_detail.html'
    context_object_name = 'movie'

    def _is_ajax(self):
        return self.request.headers.get('x-requested-with') == 'XMLHttpRequest'

    def get_template_names(self):
        if self._is_ajax():
            if self.request.GET.get('fragment') == 'cinema-select':
                return ['cinema/partials/movie_cinema_select.html']
            return ['cinema/partials/movie_showtimes_section.html']
        return [self.template_name]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        now = timezone.now()
        today = timezone.localdate()
        date_options = [today + timedelta(days=offset) for offset in range(6)]
        selected_date = today

        selected_date_raw = self.request.GET.get('date', '').strip()
        if selected_date_raw:
            try:
                candidate_date = datetime.strptime(selected_date_raw, '%Y-%m-%d').date()
                if candidate_date in date_options:
                    selected_date = candidate_date
            except ValueError:
                pass

        showtimes_qs = Showtime.objects.filter(
            movie=self.object,
            is_active=True,
            start_time__gte=now,
            start_time__date__range=(date_options[0], date_options[-1]),
        ).select_related('hall', 'hall__cinema')

        date_filtered_qs = showtimes_qs.filter(start_time__date=selected_date)

        city_options = list(
            date_filtered_qs.values_list('hall__cinema__city', flat=True)
            .distinct()
            .order_by('hall__cinema__city')
        )
        if not city_options:
            city_options = list(
                showtimes_qs.values_list('hall__cinema__city', flat=True)
                .distinct()
                .order_by('hall__cinema__city')
            )

        selected_city = self.request.GET.get('city', '').strip()
        if city_options and selected_city not in city_options:
            selected_city = city_options[0]

        cinema_options_qs = date_filtered_qs
        if selected_city:
            cinema_options_qs = cinema_options_qs.filter(hall__cinema__city=selected_city)

        cinema_options = list(
            cinema_options_qs.values('hall__cinema_id', 'hall__cinema__name')
            .distinct()
            .order_by('hall__cinema__name')
        )

        selected_cinema_raw = self.request.GET.get('cinema_id', '').strip()
        selected_cinema_id = None
        selected_cinema_name = ''
        if cinema_options:
            valid_cinema_ids = {str(opt['hall__cinema_id']) for opt in cinema_options}
            if selected_cinema_raw in valid_cinema_ids:
                selected_cinema_id = int(selected_cinema_raw)
            else:
                selected_cinema_id = cinema_options[0]['hall__cinema_id']
            selected_cinema_name = next(
                (
                    opt['hall__cinema__name']
                    for opt in cinema_options
                    if opt['hall__cinema_id'] == selected_cinema_id
                ),
                '',
            )

        filtered_showtimes = date_filtered_qs
        if selected_city:
            filtered_showtimes = filtered_showtimes.filter(hall__cinema__city=selected_city)
        if selected_cinema_id is not None:
            filtered_showtimes = filtered_showtimes.filter(hall__cinema_id=selected_cinema_id)

        ctx['showtimes'] = filtered_showtimes.order_by('start_time')
        ctx['date_options'] = date_options
        ctx['city_options'] = city_options
        ctx['cinema_options'] = cinema_options
        ctx['selected_date'] = selected_date
        ctx['selected_city'] = selected_city
        ctx['selected_cinema_id'] = selected_cinema_id
        ctx['selected_cinema_name'] = selected_cinema_name
        ctx['showtime_section_only'] = self._is_ajax()

        if ctx['showtime_section_only']:
            return ctx

        ctx['star_range'] = range(1, 6)
        if self.request.user.is_authenticated:
            ctx['is_favorite'] = MovieFavorite.objects.filter(
                user=self.request.user,
                movie=self.object,
            ).exists()
            ctx['my_review'] = MovieReview.objects.filter(
                user=self.request.user,
                movie=self.object,
            ).first()
        else:
            ctx['is_favorite'] = False
            ctx['my_review'] = None

        stars_filter = _parse_star_filter(self.request.GET)
        page_number = _parse_positive_int(self.request.GET.get('page'), default=1)
        fragment = _render_reviews_fragment(
            self.object,
            self.request,
            stars_filter=stars_filter,
            page_number=page_number,
        )

        ctx['stars_filter'] = stars_filter
        ctx['reviews_page_number'] = fragment['page_number']
        ctx['reviews_html'] = fragment['reviews_html']
        ctx['review_avg_rating'] = float(fragment['avg_rating'] or 0)
        ctx['review_count'] = int(fragment['review_count'] or 0)
        return ctx


@login_required
@require_POST
def toggle_movie_favorite(request, slug):
    movie = get_object_or_404(Movie, slug=slug, is_active=True)

    favorite, created = MovieFavorite.objects.get_or_create(
        user=request.user,
        movie=movie,
    )
    if not created:
        favorite.delete()
        is_favorite = False
    else:
        is_favorite = True

    return JsonResponse({'ok': True, 'is_favorite': is_favorite})


@login_required
@require_POST
def submit_movie_review(request, slug):
    movie = get_object_or_404(Movie, slug=slug, is_active=True)

    rating_raw = (request.POST.get('rating') or '').strip()
    comment = (request.POST.get('comment') or '').strip()

    try:
        rating = int(rating_raw)
    except (TypeError, ValueError):
        return JsonResponse({'ok': False, 'error': 'Rating không hợp lệ.'}, status=400)

    if rating < 1 or rating > 5:
        return JsonResponse({'ok': False, 'error': 'Rating phải từ 1 đến 5.'}, status=400)

    if len(comment) > 2000:
        return JsonResponse({'ok': False, 'error': 'Bình luận tối đa 2000 ký tự.'}, status=400)

    review, _ = MovieReview.objects.update_or_create(
        user=request.user,
        movie=movie,
        defaults={'rating': rating, 'comment': comment},
    )

    stars_filter = _parse_star_filter(request.POST)
    page_number = _parse_positive_int(request.POST.get('page'), default=1)
    fragment = _render_reviews_fragment(
        movie,
        request,
        stars_filter=stars_filter,
        page_number=page_number,
    )

    return JsonResponse(
        {
            'ok': True,
            'has_my_review': True,
            'avg_rating': fragment['avg_rating'],
            'review_count': fragment['review_count'],
            'latest_updated': fragment['latest_updated'],
            'reviews_html': fragment['reviews_html'],
            'page': fragment['page_number'],
            'stars': str(fragment['stars_filter'] or ''),
        }
    )


@require_GET
def movie_reviews_fragment(request, slug):
    movie = get_object_or_404(Movie, slug=slug, is_active=True)

    stars_filter = _parse_star_filter(request.GET)
    page_number = _parse_positive_int(request.GET.get('page'), default=1)
    fragment = _render_reviews_fragment(
        movie,
        request,
        stars_filter=stars_filter,
        page_number=page_number,
    )

    return JsonResponse(
        {
            'ok': True,
            'avg_rating': fragment['avg_rating'],
            'review_count': fragment['review_count'],
            'latest_updated': fragment['latest_updated'],
            'reviews_html': fragment['reviews_html'],
            'page': fragment['page_number'],
            'stars': str(fragment['stars_filter'] or ''),
        }
    )


@login_required
@require_POST
def delete_movie_review(request, slug):
    movie = get_object_or_404(Movie, slug=slug, is_active=True)

    MovieReview.objects.filter(user=request.user, movie=movie).delete()

    stars_filter = _parse_star_filter(request.POST)
    page_number = _parse_positive_int(request.POST.get('page'), default=1)
    fragment = _render_reviews_fragment(
        movie,
        request,
        stars_filter=stars_filter,
        page_number=page_number,
    )

    return JsonResponse(
        {
            'ok': True,
            'has_my_review': False,
            'avg_rating': fragment['avg_rating'],
            'review_count': fragment['review_count'],
            'latest_updated': fragment['latest_updated'],
            'reviews_html': fragment['reviews_html'],
            'page': fragment['page_number'],
            'stars': str(fragment['stars_filter'] or ''),
        }
    )
