"""
Custom User model for Cinema Booking System.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class CustomUser(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = 'CUSTOMER', _('Khách hàng')
        STAFF = 'STAFF', _('Nhân viên rạp')
        ADMIN = 'ADMIN', _('Quản trị viên')

    email = models.EmailField(_('Địa chỉ email'), unique=True)
    phone_number = models.CharField(_('Số điện thoại'), max_length=15, blank=True)
    date_of_birth = models.DateField(_('Ngày sinh'), null=True, blank=True)
    avatar = models.ImageField(
        _('Ảnh đại diện'), upload_to='users/avatars/', null=True, blank=True
    )
    role = models.CharField(
        _('Vai trò'), max_length=10, choices=Role.choices, default=Role.CUSTOMER
    )
    created_at = models.DateTimeField(_('Ngày tạo'), auto_now_add=True)
    updated_at = models.DateTimeField(_('Cập nhật'), auto_now=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    class Meta:
        verbose_name = _('Người dùng')
        verbose_name_plural = _('Người dùng')

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.email})"

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_staff_member(self):
        return self.role in [self.Role.STAFF, self.Role.ADMIN] or self.is_superuser

    @property
    def display_name(self):
        return self.get_full_name() or self.username
