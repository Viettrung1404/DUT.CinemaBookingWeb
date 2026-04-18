"""
AI Chatbot models: ChatSession, ChatMessage.
"""

import uuid

from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _


class ChatSession(models.Model):
    """Phiên hội thoại — liên kết với session key hoặc user."""

    session_key = models.CharField(
        _('Session Key'), max_length=64, unique=True, default=uuid.uuid4
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='chat_sessions',
        verbose_name=_('Người dùng'),
    )
    started_at = models.DateTimeField(_('Bắt đầu'), auto_now_add=True)
    last_active = models.DateTimeField(_('Hoạt động cuối'), auto_now=True)
    context = models.JSONField(_('Context'), default=dict, blank=True)

    class Meta:
        verbose_name = _('Phiên chat')
        verbose_name_plural = _('Phiên chat')
        ordering = ['-last_active']
        indexes = [
            models.Index(fields=['session_key']),
            models.Index(fields=['last_active']),
        ]

    def __str__(self):
        user_str = self.user.display_name if self.user else 'Guest'
        return f"Chat #{self.pk} — {user_str}"


class ChatMessage(models.Model):
    """Một tin nhắn trong phiên hội thoại."""

    class Role(models.TextChoices):
        USER = 'user', _('User')
        BOT = 'bot', _('Bot')

    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name=_('Phiên chat'),
    )
    role = models.CharField(
        _('Vai trò'), max_length=4, choices=Role.choices
    )
    content = models.TextField(_('Nội dung'))
    intent = models.CharField(_('Intent'), max_length=50, blank=True)
    entities = models.JSONField(_('Entities'), default=dict, blank=True)
    created_at = models.DateTimeField(_('Thời gian'), auto_now_add=True)

    class Meta:
        verbose_name = _('Tin nhắn chat')
        verbose_name_plural = _('Tin nhắn chat')
        ordering = ['created_at']

    def __str__(self):
        preview = self.content[:50]
        return f"[{self.role}] {preview}"
