import json
import time

from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_http_methods

from .memory import ConversationMemory
from .services import ChatService


def _serialize_payload(payload):
    return {
        'reply': payload.reply,
        'intent': payload.intent,
        'confidence': payload.confidence,
        'entities': payload.entities,
        'movies': payload.movies,
        'showtimes': payload.showtimes,
        'actions': payload.actions,
        'llm_debug': payload.llm_debug,
        'needs_clarification': payload.needs_clarification,
    }


def _sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@require_GET
def chat_page(request):
    return render(request, 'ai_chatbot/chat.html')


@require_http_methods(['POST'])
def chat_api(request):
    try:
        body = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)

    message = (body.get('message') or '').strip()
    if not message:
        return JsonResponse({'error': 'Message is required'}, status=400)

    memory = ConversationMemory(request)
    state = memory.load()

    service = ChatService()
    payload = service.handle(
        message=message,
        state=state,
        user=request.user if request.user.is_authenticated else None,
    )

    memory.save(payload.state)
    return JsonResponse(_serialize_payload(payload))


@require_GET
def chat_stream_api(request):
    message = (request.GET.get('message') or '').strip()
    if not message:
        return JsonResponse({'error': 'Message is required'}, status=400)

    memory = ConversationMemory(request)
    state = memory.load()

    service = ChatService()
    payload = service.handle(
        message=message,
        state=state,
        user=request.user if request.user.is_authenticated else None,
    )
    memory.save(payload.state)
    serialized = _serialize_payload(payload)

    def stream_events():
        yield _sse_event('status', {'state': 'started'})

        words = (payload.reply or '').split()
        if not words:
            yield _sse_event('chunk', {'text': ''})
        else:
            chunk_words: list[str] = []
            for word in words:
                chunk_words.append(word)
                if len(chunk_words) >= 3:
                    yield _sse_event('chunk', {'text': ' '.join(chunk_words) + ' '})
                    chunk_words = []
                    time.sleep(0.03)
            if chunk_words:
                yield _sse_event('chunk', {'text': ' '.join(chunk_words)})

        yield _sse_event('payload', serialized)
        yield _sse_event('done', {'ok': True})

    response = StreamingHttpResponse(stream_events(), content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response


@require_http_methods(['POST'])
def reset_chat_memory(request):
    ConversationMemory(request).reset()
    return JsonResponse({'status': 'ok'})
