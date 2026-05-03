from django.urls import path
from . import views

app_name = 'cinema'

urlpatterns = [
    path('', views.home, name='home'),
    path('movies/', views.MovieListView.as_view(), name='movie_list'),
    path('movies/<slug:slug>/', views.MovieDetailView.as_view(), name='movie_detail'),
    path('movies/<slug:slug>/favorite/', views.toggle_movie_favorite, name='movie_toggle_favorite'),
    path('movies/<slug:slug>/review/', views.submit_movie_review, name='movie_submit_review'),
    path('movies/<slug:slug>/review/delete/', views.delete_movie_review, name='movie_delete_review'),
    path('movies/<slug:slug>/reviews/', views.movie_reviews_fragment, name='movie_reviews_fragment'),
]
