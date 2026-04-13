import asyncio

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from ai_chatbot.django_bridge import setup_django

setup_django()

from ai_chatbot.services import ChatService

app = FastAPI(title='CinemaX AI Chatbot API', version='1.0.0')
service = ChatService()


class ChatRequest(BaseModel):
    message: str
    state: dict | None = None


def _stream_chunks(text: str, words_per_chunk: int = 3) -> list[str]:
    words = (text or '').split()
    if not words:
        return ['']

    chunks: list[str] = []
    bucket: list[str] = []
    for word in words:
        bucket.append(word)
        if len(bucket) >= words_per_chunk:
            chunks.append(' '.join(bucket) + ' ')
            bucket = []
    if bucket:
        chunks.append(' '.join(bucket))
    return chunks


@app.post('/chat')
def chat_endpoint(payload: ChatRequest):
    if not payload.message or not payload.message.strip():
        raise HTTPException(status_code=400, detail='message is required')

    result = service.handle(
        message=payload.message.strip(),
        state=payload.state or {'history': [], 'context': {}},
        user=None,
    )
    return {
        'reply': result.reply,
        'intent': result.intent,
        'confidence': result.confidence,
        'entities': result.entities,
        'movies': result.movies,
        'showtimes': result.showtimes,
        'actions': result.actions,
        'llm_debug': result.llm_debug,
        'needs_clarification': result.needs_clarification,
        'state': result.state,
    }


@app.websocket('/ws/chat')
async def chat_websocket(websocket: WebSocket):
    await websocket.accept()

    try:
        state = {'history': [], 'context': {}}
        while True:
            packet = await websocket.receive_json()
            message = (packet.get('message') or '').strip()
            if not message:
                await websocket.send_json({'type': 'error', 'message': 'message is required'})
                continue

            incoming_state = packet.get('state') if isinstance(packet.get('state'), dict) else None
            if incoming_state:
                state = incoming_state

            result = service.handle(message=message, state=state, user=None)
            state = result.state

            for chunk in _stream_chunks(result.reply):
                await websocket.send_json({'type': 'chunk', 'text': chunk})
                await asyncio.sleep(0.03)

            await websocket.send_json({
                'type': 'payload',
                'reply': result.reply,
                'intent': result.intent,
                'confidence': result.confidence,
                'entities': result.entities,
                'movies': result.movies,
                'showtimes': result.showtimes,
                'actions': result.actions,
                'llm_debug': result.llm_debug,
                'needs_clarification': result.needs_clarification,
                'state': result.state,
            })
            await websocket.send_json({'type': 'done'})
    except WebSocketDisconnect:
        return
