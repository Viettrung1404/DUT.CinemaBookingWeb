# 🤖 Kế hoạch AI Chatbot — DUT.CinemaBookingWeb

## Bối cảnh hệ thống

Project là **hệ thống đặt vé xem phim** Django với các model chính:

| Domain | Model | Dữ liệu có thể khai thác |
|---|---|---|
| `cinema` | Movie, Showtime, Cinema, CinemaHall, Seat, SeatCategory | Phim, lịch chiếu, rạp, phòng, ghế, loại ghế, giá |
| `bookings` | Booking, Ticket, TicketType | Lịch sử đặt vé, trạng thái, phương thức thanh toán |
| `accounts` | CustomUser | Tên, email, role |

---

## 🎯 Danh sách tính năng đề xuất (phân loại theo độ khó)

### 🟢 Dễ — Không cần LLM, chỉ cần query DB + template trả lời

| # | Tính năng | Mô tả | Ghi chú kỹ thuật |
|---|---|---|---|
| 1 | **Xem phim đang chiếu** | "Có phim gì đang chiếu không?" | Query `Movie.objects.filter(status='NOW_SHOWING')` |
| 2 | **Xem phim sắp chiếu** | "Phim gì sắp ra mắt?" | Filter `status='COMING_SOON'` |
| 3 | **Tìm phim theo tên** | "Cho tôi biết về phim Avengers" | Filter `title__icontains` |
| 4 | **Xem lịch chiếu theo phim** | "Avengers chiếu lúc mấy giờ?" | Query `Showtime` → `movie__title__icontains` + lọc ngày |
| 5 | **FAQ tĩnh** | Giờ mở cửa, giá vé, chính sách huỷ vé | Hardcode hoặc LLM với context prompt |

---

### 🟡 Trung bình — Cần LLM để hiểu ý định (intent parsing) + query DB

| # | Tính năng | Mô tả | Độ khó chi tiết |
|---|---|---|---|
| 6 | **Gợi ý phim theo thể loại/mood** | "Tôi muốn xem gì hành động?" / "Phim lãng mạn nào hay?" | LLM extract genre → query `genre__icontains` |
| 7 | **Tra lịch chiếu theo ngày + rạp** | "Phim X ngày mai ở rạp Y chiếu lúc mấy giờ?" | LLM extract (movie, date, cinema) → join Showtime + CinemaHall + Cinema |
| 8 | **Xem booking của tôi** | "Đơn đặt vé của tôi như thế nào?" | Yêu cầu user đã login → query `Booking.objects.filter(user=request.user)` |
| 9 | **Kiểm tra còn ghế không** | "Suất 7h tối còn ghế VIP không?" | Query `Showtime.get_available_seats()` + filter SeatCategory |
| 10 | **Hỏi giá vé** | "Vé xem phim X hết bao nhiêu?" | Query `Showtime.base_price` + `SeatCategory.price_modifier` |

---

### 🔴 Khó — Multi-turn conversation, session memory, business logic phức tạp

| # | Tính năng | Mô tả | Độ khó chi tiết |
|---|---|---|---|
| 11 | **Gợi ý cá nhân hoá** | Gợi ý dựa trên lịch sử booking của user | Analyse `Booking` history → extract genre preference → recommend movies |
| 12 | **Hướng dẫn đặt vé qua chat** | Bot dẫn user qua flow: chọn phim → chọn suất → chọn ghế → link tới trang đặt vé | Multi-turn state machine, session memory, link redirect |
| 13 | **Hỏi đáp ngữ cảnh tự do** | Trả lời mọi câu hỏi liên quan cinema theo ngữ cảnh hội thoại nhiều lượt | RAG hoặc function calling với full context |
| 14 | **Chatbot widget nổi (floating)** | Widget chat nổi góc màn hình, xuất hiện trên mọi trang | Frontend + WebSocket hoặc polling AJAX |
| 15 | **Streaming response** | Trả lời chữ xuất hiện dần như ChatGPT | Server-Sent Events (SSE) hoặc WebSocket + LLM streaming API |

---

## 🏗️ Kiến trúc đề xuất

```
User Browser
    │
    ▼
[Django View] ──► POST /chatbot/api/chat/
    │
    ▼
[ChatService]  ←── Session memory (Django session)
    │
    ├── [IntentClassifier]  ──── LLM call (llm ollama(gemma3:4b))
    │        │ parse intent + entities
    │        ▼
    ├── [QueryService]  ──── Django ORM → DB
    │        │ fetch data
    │        ▼
    └── [ResponseFormatter]  ──── Template hoặc LLM
             │
             ▼
         JSON response → Frontend
```

**Stack đề xuất:**
- **Backend**: Django app thuần (không cần FastAPI riêng)
- **LLM**: Google Gemini Flash (miễn phí, nhanh) hoặc OpenAI
- **Memory**: Django session (đơn giản) hoặc DB model (persistent)
- **Frontend**: AJAX polling + floating widget

---

## 📋 Đề xuất xây theo giai đoạn (MVP → Full)

### Phase 1 — MVP (2-3 ngày)
> Chatbot đơn giản, không cần LLM cho phần lớn tính năng

- [ ] Tính năng 1-5 (query DB + template response)
- [ ] Floating widget UI
- [ ] Django app skeleton (`ai_chatbot/`)

### Phase 2 — Intent Parsing (3-5 ngày)
> Thêm LLM để hiểu câu hỏi tự nhiên

- [ ] Tính năng 6-10
- [ ] Session memory
- [ ] Intent + Entity extraction qua LLM

### Phase 3 — Smart Features (5-7 ngày)
> Tính năng nâng cao, cá nhân hoá

- [ ] Tính năng 11-13
- [ ] Streaming response
- [ ] Cá nhân hoá theo lịch sử user

---

## ❓ Câu hỏi cần bạn trả lời trước khi bắt đầu

1. **LLM nào bạn muốn dùng?** Gemini (có sẵn API key free) / OpenAI / Groq?
2. **Phase nào muốn làm trước?** MVP đơn giản hay nhảy thẳng vào intent parsing?
3. **Kiến trúc**: Django app thuần hay vẫn muốn FastAPI riêng như cũ?
4. **Floating widget**: Giữ nguyên UI cũ hay thiết kế mới?
5. **Memory**: Session (reset khi đóng trình duyệt) hay lưu vào DB (persistent history)?
