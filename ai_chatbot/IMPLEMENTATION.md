# AI Chatbot Implementation (CinemaX)

## 1. Tong quan kien truc

```mermaid
flowchart LR
  U[User Chat UI] --> FE[/templates/ai_chatbot/chat.html/]
  FE --> SSE[GET /chat/stream]
  FE --> API[POST /chat fallback]
  SSE --> API
  API --> CS[ChatService]
  CS --> IS[IntentService\nLLM + Rule Fallback]
  CS --> PS[PersonalizationService]
  CS --> RS[RecommendationService]
  CS --> SS[ShowtimeService]
  CS --> BS[BookingService]
  PS --> DB[(PostgreSQL)]
  RS --> DB[(PostgreSQL)]
  SS --> DB
  BS --> DB
  CS --> RESP[ResponseService]
  RESP --> API
  API --> FE
```

### Module

- `ai_chatbot/views.py`: API + chat page endpoint.
- `ai_chatbot/memory.py`: session memory theo nguoi dung.
- `ai_chatbot/services/intent_service.py`: parse intent/entity.
- `ai_chatbot/services/personalization_service.py`: phan tich thoi quen dat ve cua user.
- `ai_chatbot/services/recommendation_service.py`: goi y phim.
- `ai_chatbot/services/showtime_service.py`: truy van lich chieu.
- `ai_chatbot/services/booking_service.py`: de xuat dat ve theo hoi thoai.
- `ai_chatbot/services/response_service.py`: format cau tra loi.
- `ai_chatbot/services/chat_service.py`: orchestration trung tam.

## 2. Data flow

1. User gui message tu trang `/chatbot/`.
2. Frontend uu tien goi SSE `/chat/stream` de nhan chunk text realtime.
3. `IntentService` phan tich intent + entity.
4. `PersonalizationService` lay profile tu lich su booking CONFIRMED (genre/rap/khung gio).
5. `ChatService` goi cac service nghiep vu de lay du lieu that tu DB va sap xep theo profile.
6. `ResponseService` tao cau tra loi than thien + action.
7. Frontend nhan chunk stream de render text muot, sau do nhan payload day du de render cards + showtimes.

## 3. Prompt system

### System prompt parser

Su dung trong `ai_chatbot/prompts.py` (`INTENT_PARSER_SYSTEM_PROMPT`):

- Bat buoc JSON output
- Intent enum: recommend_movie, movie_info, showtime_query, book_ticket, fallback
- Entity: genre, mood, movie_title, datetime, time, ticket_quantity, max_duration

### Response prompt

`RESPONSE_SYSTEM_PROMPT`:

- Tra loi tieng Viet
- Ngan gon, de hanh dong
- Uu tien buoc tiep theo

## 4. API contracts

### Django API

- `GET /chatbot/`: UI chat page
- `POST /chat`: endpoint chat
- `GET /chat/stream`: endpoint SSE realtime
- `POST /chat/reset`: reset context

Request:

```json
{
  "message": "Dat cho toi 2 ve phim Batman luc 7h toi nay"
}
```

Response:

```json
{
  "reply": "Minh da chuan bi cac suat chieu de ban dat ve...",
  "intent": "book_ticket",
  "confidence": 0.9,
  "entities": {
    "movie_title": "Batman",
    "ticket_quantity": 2,
    "time": "7h",
    "datetime": "tonight"
  },
  "movies": [],
  "showtimes": [
    {
      "id": 12,
      "movie_title": "Batman",
      "start_time_text": "11/04 19:00",
      "cinema_name": "CinemaX Quan 1",
      "booking_url": "/bookings/book/12/seats/"
    }
  ],
  "actions": [
    {
      "type": "book",
      "label": "Dat ve 11/04 19:00",
      "url": "/bookings/book/12/seats/"
    }
  ],
  "needs_clarification": false
}
```

### FastAPI adapter

File `ai_chatbot/main.py` cung cap:

- `POST /chat`: JSON response
- `WS /ws/chat`: streaming qua WebSocket (chunk -> payload -> done)

Run:

```bash
uvicorn ai_chatbot.main:app --reload --port 8010
```

## 5. Query mau

### ORM

- Goi y phim:
  - `Movie.objects.filter(is_active=True, status=Movie.Status.NOW_SHOWING, genre__icontains='kinh di')[:5]`
- Lich chieu theo phim/ngay:
  - `Showtime.objects.filter(movie=movie, is_active=True, start_time__date=target_date).order_by('start_time')`

### SQL (tham khao)

```sql
SELECT m.id, m.title, m.genre, m.duration_minutes, m.rating
FROM cinema_movie m
WHERE m.is_active = true
  AND m.status = 'NOW_SHOWING'
  AND m.genre ILIKE '%kinh di%'
ORDER BY m.is_featured DESC, m.release_date DESC
LIMIT 5;
```

## 6. Context memory

Session key: `ai_chatbot_state`

Luu:

- `history`: cap user/assistant gan nhat
- `context.last_movie_title`: de xu ly cau "phim nay", "phim do"

## 7. Personalization

Nguon du lieu:

- `bookings_booking` voi `status = CONFIRMED`
- join sang `cinema_showtime -> cinema_movie -> cinema_cinemahall -> cinema_cinema`

Tinh toan profile:

- `preferred_genres`: top 3 the loai user dat nhieu nhat
- `preferred_cinemas`: top 2 rap user dat nhieu nhat
- `preferred_hour`: gio user dat ve thuong xuyen nhat

Ung dung profile:

- RecommendationService: tang diem phim trung genre quen thuoc
- ShowtimeService: uu tien suat o rap quen thuoc, gio gan preferred_hour
- ResponseService: them thong diep "da uu tien theo thoi quen"

## 8. Fallback va mo rong

- Neu khong bat Ollama: parser fallback rule-based van hoat dong.
- Neu parser khong hieu: tra huong dan cau hoi mau.
- Co the nang cap:
  - RAG tren noi dung review phim
