"""
Forms for accounts app.
"""

from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.utils.translation import gettext_lazy as _
from .models import CustomUser


class RegisterForm(UserCreationForm):
    email = forms.EmailField(
        label=_('Email'),
        widget=forms.EmailInput(attrs={'placeholder': 'email@example.com'})
    )
    first_name = forms.CharField(
        label=_('Họ'), max_length=100,
        widget=forms.TextInput(attrs={'placeholder': 'Nguyễn'})
    )
    last_name = forms.CharField(
        label=_('Tên'), max_length=100,
        widget=forms.TextInput(attrs={'placeholder': 'Văn A'})
    )
    phone_number = forms.CharField(
        label=_('Số điện thoại'), max_length=15, required=False,
        widget=forms.TextInput(attrs={'placeholder': '09xxxxxxxx'})
    )

    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name', 'username', 'email', 'phone_number', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({
                'class': 'w-full bg-gray-800 border border-gray-600 rounded-lg px-4 py-3 '
                         'text-white placeholder-gray-400 focus:outline-none focus:border-amber-500 '
                         'focus:ring-1 focus:ring-amber-500 transition'
            })


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label=_('Email hoặc tên đăng nhập'),
        widget=forms.TextInput(attrs={
            'placeholder': 'email@example.com',
            'class': 'w-full bg-gray-800 border border-gray-600 rounded-lg px-4 py-3 '
                     'text-white placeholder-gray-400 focus:outline-none focus:border-amber-500 '
                     'focus:ring-1 focus:ring-amber-500 transition',
            'autofocus': True,
        })
    )
    password = forms.CharField(
        label=_('Mật khẩu'),
        widget=forms.PasswordInput(attrs={
            'placeholder': '••••••••',
            'class': 'w-full bg-gray-800 border border-gray-600 rounded-lg px-4 py-3 '
                     'text-white placeholder-gray-400 focus:outline-none focus:border-amber-500 '
                     'focus:ring-1 focus:ring-amber-500 transition',
        })
    )


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name', 'email', 'phone_number', 'date_of_birth', 'avatar']
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({
                'class': 'w-full bg-gray-800 border border-gray-600 rounded-lg px-4 py-3 '
                         'text-white placeholder-gray-400 focus:outline-none focus:border-amber-500 '
                         'focus:ring-1 focus:ring-amber-500 transition'
            })
