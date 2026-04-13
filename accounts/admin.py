"""
Admin configuration for accounts app.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.translation import gettext_lazy as _
from .models import CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'get_full_name', 'phone_number', 'role', 'is_active', 'date_joined']
    list_filter = ['role', 'is_active', 'is_staff']
    search_fields = ['username', 'email', 'first_name', 'last_name', 'phone_number']
    ordering = ['-date_joined']

    fieldsets = UserAdmin.fieldsets + (
        (_('Thông tin thêm'), {
            'fields': ('phone_number', 'date_of_birth', 'avatar', 'role')
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (_('Thông tin thêm'), {
            'fields': ('email', 'first_name', 'last_name', 'phone_number', 'role')
        }),
    )
