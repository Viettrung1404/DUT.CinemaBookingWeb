from django.contrib import admin
from .models import ChatSession, ChatMessage


class ChatMessageInline(admin.TabularInline):
    model = ChatMessage
    extra = 0
    readonly_fields = ('role', 'content', 'intent', 'entities', 'created_at')
    ordering = ['created_at']


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'session_key_short', 'message_count', 'started_at', 'last_active')
    list_filter = ('started_at', 'last_active')
    search_fields = ('session_key', 'user__email', 'user__username')
    readonly_fields = ('session_key', 'started_at', 'last_active', 'context')
    inlines = [ChatMessageInline]

    def session_key_short(self, obj):
        return str(obj.session_key)[:12] + '...'
    session_key_short.short_description = 'Session'

    def message_count(self, obj):
        return obj.messages.count()
    message_count.short_description = 'Tin nhắn'


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'session', 'role', 'content_preview', 'intent', 'created_at')
    list_filter = ('role', 'intent', 'created_at')
    search_fields = ('content',)
    readonly_fields = ('session', 'role', 'content', 'intent', 'entities', 'created_at')

    def content_preview(self, obj):
        return obj.content[:80] + ('...' if len(obj.content) > 80 else '')
    content_preview.short_description = 'Nội dung'
