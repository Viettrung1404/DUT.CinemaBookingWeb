# CinemaXVN - Django Cinema Booking System

Ứng dụng web đặt vé xem phim viết bằng Django, hỗ trợ:

- Quản lý phim, rạp, phòng chiếu, ghế, suất chiếu
- Đăng ký/đăng nhập người dùng với CustomUser
- Quy trình đặt vé nhiều bước (chọn ghế -> loại vé -> review -> thanh toán -> xác nhận)
- Sinh QR code cho từng vé
- Gửi email xác nhận đặt vé
- Trang thống kê nhanh cho nhân viên rạp
- AI chatbot tư vấn phim, lịch chiếu và đặt vé nhanh theo hội thoại

## 1) Tính năng chính

- Quản lý người dùng theo vai trò: CUSTOMER, STAFF, ADMIN
- Danh sách phim có lọc theo trạng thái, thể loại, từ khóa
- Chi tiết phim và lịch chiếu theo ngày
- Giữ chỗ tạm thời (hold) khi người dùng đang thanh toán
- Giá vé linh hoạt theo:
  - Loại ghế (Thường, VIP, Sweetbox)
  - Loại vé (người lớn, học sinh, ...)
- Thanh toán online qua PayPal, VNPay (sandbox/live)
- Xác nhận vé + lịch sử đặt vé
- Dashboard cho nhân viên (suất chiếu hôm nay, booking gần đây, doanh thu trong ngày)

## 2) Công nghệ sử dụng

- Python + Django 5
- PostgreSQL (hỗ trợ kết nối bằng DATABASE_URL, ví dụ Neon)
- django-widget-tweaks
- Pillow (xử lý ảnh)
- qrcode[pil] (tạo QR cho vé)
- python-decouple (đọc biến môi trường)

## 3) Cấu trúc dự án

```text
accounts/        # auth, profile, custom user
bookings/        # luồng đặt vé, thanh toán, vé, email xác nhận
cinema/          # phim, rạp, suất chiếu, lệnh seed/fetch dữ liệu
cinema_project/  # cấu hình project (settings, urls)
templates/       # giao diện HTML
static/          # static files
media/           # ảnh phim, QR code vé, avatar...
```

## 4) Cài đặt nhanh

### Bước 1: Tạo môi trường ảo và cài thư viện

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### Bước 2: Cấu hình biến môi trường

Tạo file .env từ mẫu:

```bash
copy .env.example .env
```

Thiết lập tối thiểu:

```env
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Khuyến nghị: dùng DATABASE_URL (ví dụ Neon)
DATABASE_URL=postgresql://USER:PASSWORD@HOST/DB_NAME?sslmode=require&channel_binding=require

# Tùy chọn: dùng kiểu cấu hình tách rời (fallback)
DB_NAME=cinema_db
DB_USER=postgres
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=5432

# Tùy chọn: dùng để fetch phim từ TMDB
TMDB_API_KEY=your_tmdb_api_key

# Public base URL cho callback thanh toán (khi test local với ngrok)
PAYMENT_PUBLIC_BASE_URL=

# PayPal
PAYPAL_MODE=sandbox
PAYPAL_CLIENT_ID=
PAYPAL_CLIENT_SECRET=
PAYPAL_CURRENCY=USD

# VNPay
VNPAY_ENDPOINT=https://sandbox.vnpayment.vn/paymentv2/vpcpay.html
VNPAY_TMN_CODE=
VNPAY_HASH_SECRET=
VNPAY_LOCALE=vn
VNPAY_BANK_CODE=

# AI Chatbot (Ollama)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3
OLLAMA_INTENT_MODEL=llama3
OLLAMA_RESPONSE_MODEL=llama3
OLLAMA_INTENT_TIMEOUT_SECONDS=12
OLLAMA_RESPONSE_TIMEOUT_SECONDS=30
OLLAMA_KEEP_ALIVE=10m
OLLAMA_INTENT_NUM_PREDICT=96
OLLAMA_RESPONSE_NUM_PREDICT=180
OLLAMA_INTENT_NUM_CTX=1024
OLLAMA_RESPONSE_NUM_CTX=2048
CHATBOT_USE_LLM_INTENT=True
CHATBOT_USE_LLM_RESPONSE=True
CHATBOT_LLM_MAX_INPUT_CHARS=360
CHATBOT_LLM_MAX_SHOWTIMES=5
CHATBOT_LLM_FALLBACK_MIN_MESSAGE_CHARS=16
CHATBOT_LLM_COOLDOWN_SECONDS=30
```

Lưu ý:

- Nếu có DATABASE_URL, ứng dụng sẽ ưu tiên DATABASE_URL.
- Khi dùng Neon/PostgreSQL cloud, nên giữ sslmode=require trong URL.

### Hướng dẫn lấy env cổng thanh toán

PayPal:

1. Vào https://developer.paypal.com/ và đăng nhập.
2. Chọn Dashboard -> Apps & Credentials.
3. Tạo REST app ở Sandbox (hoặc Live khi production).
4. Lấy Client ID và Secret gán vào PAYPAL_CLIENT_ID, PAYPAL_CLIENT_SECRET.
5. Set PAYPAL_MODE=sandbox để test.

VNPay:

1. Đăng ký tài khoản merchant sandbox VNPay.
2. Lấy TMN Code và Hash Secret từ trang quản trị merchant.
3. Gán vào VNPAY_TMN_CODE và VNPAY_HASH_SECRET.
4. Dùng endpoint sandbox: https://sandbox.vnpayment.vn/paymentv2/vpcpay.html.

Lưu ý callback khi chạy local:

- Các cổng cần callback URL public để trả kết quả về app của bạn.
- Nếu chạy local, dùng ngrok (hoặc cloudflared) để expose cổng local.
- Gán URL public vào PAYMENT_PUBLIC_BASE_URL, ví dụ:

```env
PAYMENT_PUBLIC_BASE_URL=https://abcd1234.ngrok-free.app
```

### Bước 3: Migrate DB

```bash
python manage.py makemigrations
python manage.py migrate
```

### Bước 4: Tạo tài khoản admin (khuyến nghị)

```bash
python manage.py createsuperuser
```

### Bước 5: Seed dữ liệu mẫu

```bash
python manage.py seed_data
```

Xóa toàn bộ dữ liệu cũ rồi seed lại:

```bash
python manage.py seed_data --clear
```

### Bước 6: Chạy server

```bash
python manage.py runserver
```

Truy cập: http://127.0.0.1:8000

### Tối ưu chatbot LLM (giảm chậm, tăng chất lượng)

- Dùng model nhẹ hơn cho intent để giảm 1 bước phân tích: ví dụ `OLLAMA_INTENT_MODEL=llama3.2:3b`.
- Giữ model nóng bằng `OLLAMA_KEEP_ALIVE=10m` để tránh lần gọi đầu bị chậm do load model.
- Tránh timeout dài: `OLLAMA_INTENT_TIMEOUT_SECONDS=12`, `OLLAMA_RESPONSE_TIMEOUT_SECONDS=30`.
- Giới hạn output token để model không trả lời quá dài: `OLLAMA_RESPONSE_NUM_PREDICT=180`.
- Bật cooldown: `CHATBOT_LLM_COOLDOWN_SECONDS=30` để tránh request nào cũng bị timeout khi Ollama đang lỗi/chưa warm-up.
- Nếu máy yếu CPU/RAM, ưu tiên model 3B-4B cho response trước, sau đó tăng dần khi cần chất lượng cao hơn.

## 5) Management commands hữu ích

### Seed dữ liệu rạp/phim/suất chiếu

```bash
python manage.py seed_data
python manage.py seed_data --clear
```

### Lấy phim Việt từ TMDB (kèm ảnh poster/backdrop)

```bash
python manage.py fetch_tmdb_movies
python manage.py fetch_tmdb_movies --year-from 2020 --year-to 2026
python manage.py fetch_tmdb_movies --overwrite
python manage.py fetch_tmdb_movies --no-images
```

### Tạo poster/backdrop bằng Pillow

```bash
python manage.py generate_posters
python manage.py generate_posters --overwrite
```

### Tự tạo suất chiếu theo ngày (idempotent)

Lưu ý: Command này hiện sẽ dọn showtime hiện có trong phạm vi ngày target trước khi tạo lại.
Các suất chiếu đã có booking sẽ được giữ lại để tránh mất dữ liệu.
`--dry-run` nghĩa là chạy thử để xem thống kê thay đổi, không ghi dữ liệu vào DB.

```bash
python manage.py generate_showtimes --days-ahead 3 --dry-run
python manage.py generate_showtimes
python manage.py generate_showtimes --days-ahead 14
python manage.py generate_showtimes --hours 9,12,15,18,21
python manage.py generate_showtimes --dry-run
```

### Dọn showtime bằng lệnh riêng (không generate)

```bash
python manage.py clean_showtimes
python manage.py clean_showtimes --days-ahead 3
python manage.py clean_showtimes --cinema-id 1
python manage.py clean_showtimes --include-booked
python manage.py clean_showtimes --dry-run
```

### Xóa rạp theo IDs (xóa luôn dữ liệu liên quan)

Lệnh này sẽ xóa luôn dữ liệu liên quan đến rạp: phòng chiếu, ghế, suất chiếu, booking và ticket.
Khuyến nghị chạy `--dry-run` trước để xem thống kê.

```bash
python manage.py delete_cinemas --ids 1 --dry-run
python manage.py delete_cinemas --ids 1,2,3 --dry-run
python manage.py delete_cinemas --ids 1,2,3
python manage.py delete_cinemas --ids 1,2,3 --strict
```

### Xóa phim theo IDs — hoặc xóa tất cả phim

Lệnh này xóa phim cùng toàn bộ dữ liệu liên quan: suất chiếu, booking và ticket.
Mặc định, phim đang có booking `HELD` / `CONFIRMED` **sẽ được bảo vệ** (bỏ qua) để tránh mất dữ liệu khách.
Dùng `--include-booked` nếu muốn xóa cả phim đó.
**Nếu không truyền `--ids`, lệnh sẽ nhắm đến toàn bộ phim trong DB.**
Khuyến nghị chạy `--dry-run` trước để xem thống kê.

```bash
# --- Xóa theo IDs cụ thể ---

# Xem trước không ghi DB
python manage.py delete_movies --ids 1 --dry-run
python manage.py delete_movies --ids 1,2,3 --dry-run

# Xóa phim (bỏ qua phim còn booking đang active)
python manage.py delete_movies --ids 1,2,3

# Xóa phim kể cả phim đã có booking (HELD / CONFIRMED)
python manage.py delete_movies --ids 1,2,3 --include-booked

# --strict: báo lỗi nếu bất kỳ ID nào không tồn tại
python manage.py delete_movies --ids 1,2,3 --strict

# --- Xóa toàn bộ phim (không truyền --ids) ---

# Xem trước: sẽ xóa những phim nào (bỏ qua phim còn booking)
python manage.py delete_movies --dry-run

# Xóa tất cả phim không có booking active
python manage.py delete_movies

# Xóa tất cả phim kể cả phim đã được đặt
python manage.py delete_movies --include-booked --dry-run
python manage.py delete_movies --include-booked
```

### Tự expire booking giữ chỗ quá hạn

```bash
python manage.py expire_held_bookings
python manage.py expire_held_bookings --grace-minutes 2
python manage.py expire_held_bookings --expire-created-minutes 30
python manage.py expire_held_bookings --dry-run
```

## 6) Luồng đặt vé

1. Chọn ghế theo suất chiếu
2. Chọn loại vé cho từng ghế
3. Review đơn, tạo booking và giữ chỗ
4. Thanh toán online qua PayPal / VNPay
5. Xác nhận vé + hiển thị QR code

## 7) Routes chính

- /admin/
- /accounts/register/
- /accounts/login/
- /accounts/profile/
- /movies/
- /movies/<slug>/
- /bookings/book/<showtime_id>/seats/
- /bookings/my-bookings/
- /bookings/staff/
- /chatbot/ (UI chat)
- /chat (API JSON)

## 8) Email xác nhận

Khi booking chuyển sang trạng thái CONFIRMED, hệ thống gửi email xác nhận.
Mặc định môi trường dev dùng console email backend nên email sẽ in ra terminal.

## 9) Kiểm tra nhanh sau cài đặt

```bash
python manage.py check
```

Nếu thành công, bạn có thể:

- vào trang chủ để xem phim và lịch chiếu
- thử đặt vé end-to-end
- đăng nhập tài khoản staff/admin để vào dashboard

Regression test cho intent chatbot (27 câu tiếng Việt phổ biến):

```bash
python manage.py test ai_chatbot.tests.test_intent_regression -v 2
```

## 10) Gợi ý phát triển tiếp

- Thêm API REST (DRF) cho mobile app
- Bổ sung unit/integration tests
- Triển khai CI/CD và collectstatic cho production

## 11) Chạy local ngắt quãng (khuyến nghị)

Nếu bạn không chạy máy 24/7, vẫn có thể tự động hóa bằng cách chạy command trước khi mở server:

```bash
python manage.py generate_showtimes --days-ahead 14
python manage.py expire_held_bookings --expire-created-minutes 30
python manage.py runserver
```

Task Run Django Server trong .vscode/tasks.json đã được cập nhật theo đúng flow trên.
Mỗi lần bấm chạy task, hệ thống sẽ catch-up suất chiếu và dọn booking quá hạn trước khi start server.
