"""
Cinema views: Home, Movie list/detail, Showtime.
"""

from datetime import datetime, timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, DetailView
from django.db.models import Q
from django.utils import timezone

from .models import Movie, Cinema, Showtime, SeatCategory


def home(request):
    featured = Movie.objects.filter(status=Movie.Status.NOW_SHOWING, is_featured=True, is_active=True)[:5]
    now_showing = Movie.objects.filter(status=Movie.Status.NOW_SHOWING, is_active=True).order_by('-release_date')[:8]
    coming_soon = Movie.objects.filter(status=Movie.Status.COMING_SOON, is_active=True).order_by('release_date')[:6]
    cinemas = Cinema.objects.filter(is_active=True)[:6]
    return render(request, 'cinema/home.html', {
        'featured': featured,
        'now_showing': now_showing,
        'coming_soon': coming_soon,
        'cinemas': cinemas,
    })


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
        return ctx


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
        return ctx
