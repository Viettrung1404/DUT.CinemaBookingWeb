"""
Views for accounts app.
"""

from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.generic import CreateView
from django.urls import reverse_lazy

from .forms import RegisterForm, LoginForm, ProfileUpdateForm
from .models import CustomUser
from cinema.models import MovieFavorite


def register_view(request):
    if request.user.is_authenticated:
        return redirect('cinema:home')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Chào mừng {user.display_name}! Đăng ký thành công.')
            return redirect('cinema:home')
    else:
        form = RegisterForm()
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('cinema:home')
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            next_url = request.GET.get('next')
            messages.success(request, f'Chào mừng trở lại, {user.display_name}!')
            return redirect(next_url) if next_url else redirect('cinema:home')
    else:
        form = LoginForm()
    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'Đã đăng xuất thành công.')
    return redirect('cinema:home')


@login_required
def profile_view(request):
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Hồ sơ đã được cập nhật.')
            return redirect('accounts:profile')
    else:
        form = ProfileUpdateForm(instance=request.user)

    favorite_items = (
        MovieFavorite.objects.filter(user=request.user)
        .select_related('movie')
        .order_by('-created_at')
    )

    return render(
        request,
        'accounts/profile.html',
        {
            'form': form,
            'favorite_items': favorite_items,
        },
    )


@login_required
def favorites_view(request):
    favorite_items = (
        MovieFavorite.objects.filter(user=request.user)
        .select_related('movie')
        .order_by('-created_at')
    )
    return render(
        request,
        'accounts/favorites.html',
        {
            'favorite_items': favorite_items,
        },
    )
