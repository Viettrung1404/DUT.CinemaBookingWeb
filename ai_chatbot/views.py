"""
AI Chatbot views — API endpoints cho chat widget.
"""

import json
import uuid

from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from .models import ChatSession
from .services.chat_service import ChatService
from cinema.models import Showtime


@method_decorator(csrf_exempt, name='dispatch')
class ChatAPIView(View):
    """POST /chatbot/api/chat/ — xử lý tin nhắn chat."""

    def post(self, request):
        try:
            body = json.loads(request.body)
        except (json.JSONDecodeError, ValueError):
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        message = body.get("message", "").strip()
        if not message:
            return JsonResponse({"error": "Message is required"}, status=400)

        if len(message) > 500:
            return JsonResponse({"error": "Message too long (max 500 chars)"}, status=400)

        session_key = body.get("session_key", "")

        # Tìm hoặc tạo session
        session = self._get_or_create_session(request, session_key)

        # Xử lý message
        user = request.user if request.user.is_authenticated else None
        service = ChatService(session=session, user=user)
        result = service.handle(message)

        result["session_key"] = str(session.session_key)
        return JsonResponse(result)

    def _get_or_create_session(self, request, session_key: str) -> ChatSession:
        """Tìm session hiện có hoặc tạo mới."""
        user = request.user if request.user.is_authenticated else None

        if session_key:
            try:
                session = ChatSession.objects.get(session_key=session_key)
                # Cập nhật user nếu đã đăng nhập
                if user and not session.user:
                    session.user = user
                    session.save(update_fields=['user'])
                return session
            except ChatSession.DoesNotExist:
                pass

        # Tạo session mới
        return ChatSession.objects.create(
            session_key=str(uuid.uuid4()),
            user=user,
        )


class ChatHistoryView(View):
    """GET /chatbot/api/history/?session_key=... — lấy lịch sử chat."""

    def get(self, request):
        session_key = request.GET.get("session_key", "")
        if not session_key:
            return JsonResponse({"messages": []})

        try:
            session = ChatSession.objects.get(session_key=session_key)
        except ChatSession.DoesNotExist:
            return JsonResponse({"messages": []})

        messages = list(session.messages.order_by('created_at').values(
            'role', 'content', 'intent', 'created_at', 'entities'
        )[:50])

        showtime_ids = []
        for message in messages:
            entities = message.get('entities') or {}
            showtimes = entities.get('showtimes') or []
            for item in showtimes:
                sid = item.get('id')
                if sid:
                    showtime_ids.append(sid)

        showtime_map = {}
        if showtime_ids:
            showtime_map = {
                s.id: s
                for s in Showtime.objects.filter(id__in=set(showtime_ids))
            }

        return JsonResponse({
            "messages": [
                {
                    "role": m['role'],
                    "content": m['content'],
                    "intent": m['intent'],
                    "time": m['created_at'].strftime('%H:%M'),
                    "showtimes": self._format_history_showtimes(
                        m.get('entities') or {},
                        showtime_map,
                    ),
                }
                for m in messages
            ]
        })

    @staticmethod
    def _format_history_showtimes(entities: dict, showtime_map: dict) -> list[dict] | None:
        showtimes = entities.get('showtimes') or []
        if not showtimes:
            return None

        result = []
        for item in showtimes:
            sid = item.get('id')
            showtime = showtime_map.get(sid)
            if not showtime or not showtime.is_bookable:
                continue
            available_seats = item.get('available_seats')
            if available_seats is None or available_seats <= 0:
                continue
            updated = dict(item)
            updated['is_bookable'] = True
            result.append(updated)
        return result
