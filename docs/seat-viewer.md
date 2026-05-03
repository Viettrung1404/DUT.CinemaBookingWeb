# Tính năng “Góc nhìn thực tế” (Seat Viewer 3D)

Ngày triển khai: 2026-04-30  
Phạm vi: Trang **Chọn ghế** (`templates/bookings/select_seats.html`) trong flow đặt vé.

---

## 1) Mục tiêu & yêu cầu

### UX yêu cầu

- Có nút **“Góc nhìn thực tế”** trên trang chọn ghế.
- Khi bấm nút sẽ mở **modal**.
- Trong modal có:
  1. **Mô phỏng 3D rạp chiếu** với **góc nhìn FPS** như người ngồi ở ghế đang chọn, có thể nhìn phía trước khoảng **180°**.
  2. **Đánh giá ghế** (nhận xét/điểm cho vị trí ngồi).
  3. **Box chọn ghế** để chuyển góc nhìn sang ghế khác.

### Giới hạn hiện tại (từ dữ liệu hệ thống)

Hệ thống hiện có `Seat.grid_x/grid_y` (tọa độ lưới), `SeatCategory.color_code` (màu loại ghế), và trạng thái booked theo `Ticket/Booking`. Không có dữ liệu kích thước thật của phòng (khoảng cách ghế, độ dốc sàn, kích thước/độ cao màn hình...).

Vì vậy mô phỏng 3D đang là **mô phỏng hình học dựa trên lưới ghế** + các tham số giả định (có thể tinh chỉnh), nhằm:

- Cho người dùng “cảm giác” tương đối về **độ gần/xa** và **lệch tâm** so với màn hình.
- Cho phép xoay nhìn phía trước ~180° để quan sát.

---

## 2) Tổng quan giải pháp

### Dòng chảy dữ liệu (data flow)

1. Backend view `select_seats()` lấy toàn bộ ghế của hall và build một list JSON-friendly `seat_view_data`.
2. Template nhúng JSON này bằng `json_script`.
3. Frontend JS trong trang:
   - Mở modal.
   - Khởi tạo Three.js scene (floor, screen, seats).

- Khi chọn ghế trong box chọn ghế (lưới hàng/cột), camera được đặt vào “eye position” của ghế đó và hướng về màn hình.
- Người dùng kéo chuột/touch để xoay view trong giới hạn yaw ±90° (tương đương ~180° phía trước).
- Hiển thị “đánh giá ghế” dựa trên khoảng cách tới màn hình và độ lệch tâm.

### Công nghệ

- Three.js (UMD build) load bằng CDN:
  - `https://cdn.jsdelivr.net/npm/three@0.149.0/build/three.min.js`

> Lý do chọn 0.149.0: phù hợp UMD `build/three.min.js` (không yêu cầu bundler/ESM), tránh cảnh báo deprecate ở r160 với build UMD.

---

## 3) Thay đổi backend (Django)

### File: `bookings/views.py`

Trong `select_seats()` mình thêm 2 biến context:

- `seat_view_data`: list ghế cho viewer
- `hall_view_meta`: meta về hall (rows/columns/screen_type)

#### Code đã thêm (trích đoạn)

```python
hall_seats = list(
    Seat.objects.filter(hall=showtime.hall, is_active=True)
    .select_related('category')
    .order_by('grid_y', 'grid_x', 'id')
)
seat_view_data = [
    {
        'id': seat.id,
        'name': seat.display_name,
        'row_label': seat.row_label,
        'seat_number': seat.seat_number,
        'grid_x': seat.grid_x,
        'grid_y': seat.grid_y,
        'is_aisle': seat.is_aisle,
        'is_wheelchair': seat.is_wheelchair,
        'category': seat.category.name,
        'color': seat.category.color_code,
        'is_booked': seat.id in booked_ids,
    }
    for seat in hall_seats
]
hall_view_meta = {
    'rows': showtime.hall.rows,
    'columns': showtime.hall.columns,
    'screen_type': showtime.hall.screen_type,
}
```

Và thêm vào context render:

```python
return render(request, 'bookings/select_seats.html', {
    ...
    'seat_view_data': seat_view_data,
    'hall_view_meta': hall_view_meta,
})
```

#### Schema `seat_view_data`

Mỗi seat object có dạng:

```json
{
  "id": 66,
  "name": "F6",
  "row_label": "F",
  "seat_number": 6,
  "grid_x": 5,
  "grid_y": 5,
  "is_aisle": false,
  "is_wheelchair": false,
  "category": "Thường",
  "color": "#3B82F6",
  "is_booked": false
}
```

---

## 4) Thay đổi frontend (Template + JS)

### File: `templates/bookings/select_seats.html`

#### 4.1. Nút mở modal

Thêm một button:

```html
<button type="button" id="open-seat-viewer-btn" ...>Góc nhìn thực tế</button>
```

#### 4.2. Modal layout

Thêm modal với các phần tử quan trọng:

- `#seat-viewer-modal`: wrapper overlay
- `[data-seat-viewer-close]`: lớp nền click để đóng
- `#close-seat-viewer-btn`: nút đóng
- `#seat-viewer-canvas`: vùng chứa canvas Three.js
- `#seat-viewer-seat-grid`: lưới chọn ghế (hàng/cột)
- `#seat-viewer-seat-title`, `#seat-viewer-rating`, `#seat-viewer-metrics`: vùng hiển thị đánh giá

#### 4.3. Nhúng dữ liệu JSON vào trang

Thêm:

```django
{{ seat_view_data|json_script:"seat-view-data" }}
{{ hall_view_meta|json_script:"hall-view-meta-data" }}
```

#### 4.4. Load Three.js

```html
<script src="https://cdn.jsdelivr.net/npm/three@0.149.0/build/three.min.js"></script>
```

#### 4.5. FPS viewer logic (Three.js)

JS được viết trong `{% block extra_js %}` với các phần chính:

##### (0) Kết nối với luồng “chọn ghế” hiện có

Trang đã có logic chọn ghế bằng biến `selectedIds` (Set). Mình export ra global để modal có thể ưu tiên “ghế bạn đang chọn” khi mở:

```js
window.__cinemaxSelectedIds = selectedIds;
```

Khi mở modal:

- Nếu `__cinemaxSelectedIds` có phần tử, viewer lấy ghế đầu tiên trong set làm ghế mặc định.
- Nếu chưa chọn ghế, viewer dùng ghế đầu tiên theo thứ tự hàng/cột.

##### (A) Mapping từ grid -> world coordinates

```js
const VIEW = {
  seatSpacingX: 0.56,
  rowSpacingZ: 1.0,
  firstRowDistance: 4.0,
  rowRise: 0.12,
  eyeHeight: 1.15,
  screenCenterY: 3.0,
  screenHeight: 3.4,
};

function getSeatWorldPos(seat) {
  const x = (seat.grid_x - grid.centerX) * VIEW.seatSpacingX;
  const rowIndex = seat.grid_y - grid.minY;
  const z = VIEW.firstRowDistance + rowIndex * VIEW.rowSpacingZ;
  const y = rowIndex * VIEW.rowRise;
  return { x, y, z, rowIndex };
}
```

##### (B) Khởi tạo scene: floor + screen + seats

- `floor`: một plane tối
- `screen`: plane có `emissive` (giống màn hình phát sáng)
- `seats`: mỗi ghế là một group gồm cushion + backrest

```js
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(70, 1, 0.1, 200);

scene.add(new THREE.AmbientLight(0xffffff, 0.45));
const dir = new THREE.DirectionalLight(0xffffff, 0.65);
dir.position.set(8, 10, 8);
scene.add(dir);

// Screen emissive
const screenMat = new THREE.MeshStandardMaterial({
  color: 0xf9fafb,
  emissive: 0xf9fafb,
  emissiveIntensity: 0.9,
  roughness: 0.2,
});
```

Ghế có màu theo `SeatCategory.color_code` nếu ghế còn trống; ghế booked dùng material tối hơn.

##### (C) Camera “ngồi ở ghế” + giới hạn 180° phía trước

Khi chọn ghế, camera đặt tại:

- `x = seat.x`
- `y = seat.y + eyeHeight`
- `z = seat.z`

Và camera hướng về màn hình (target mặc định screen center). Sau đó clamp yaw:

- `yawMin = baseYaw - 90°`
- `yawMax = baseYaw + 90°`

=> Người dùng xoay nhìn trong khoảng 180°.

##### (D) Điều khiển FPS bằng drag (mouse/touch)

- `mousedown/touchstart`: bắt đầu kéo
- `mousemove/touchmove`: đổi yaw/pitch theo delta
- `mouseup/touchend`: kết thúc

##### (E) Render loop chỉ chạy khi modal mở

- `requestAnimationFrame` chạy khi modal mở
- Dừng loop khi modal đóng để tiết kiệm CPU/GPU

---

## 5) “Đánh giá ghế” hoạt động thế nào?

Mình tính 2 chỉ số chính:

- **Khoảng cách tới màn hình** (ước lượng) từ camera position đến screen center
- **Độ lệch tâm**: góc ngang giữa trục nhìn thẳng và lệch trái/phải

Sau đó tạo một **score 0..10** bằng heuristic:

- Trừ điểm nếu ghế quá lệch trái/phải
- Trừ điểm nếu quá gần màn hình (hàng đầu)
- Trừ điểm nếu quá xa (hàng cuối)
- Trừ điểm theo độ lệch so với “vùng tối ưu” ở khoảng giữa rạp

Kết quả hiển thị theo nhãn:

- `Rất tốt` (>= 8.5)
- `Tốt` (>= 7.0)
- `Tạm ổn` (>= 5.5)
- `Kém` (< 5.5)

> Lưu ý: đây là đánh giá theo hình học & vị trí tương đối, không thay thế trải nghiệm thực tế.

---

## 6) Cách test nhanh

1. Chạy server:

```bash
python manage.py runserver
```

2. Mở 1 showtime tương lai:
   `/bookings/book/<showtime_id>/seats/`
3. Bấm **Góc nhìn thực tế**.
4. Kéo chuột/touch để xoay góc nhìn.
5. Click ghế trong lưới hàng/cột để chuyển góc nhìn.

---

## 7) Tham số cần chỉnh để “giống rạp thật” hơn

Các tham số tập trung trong `VIEW`:

- `seatSpacingX`: khoảng cách ngang giữa ghế
- `rowSpacingZ`: khoảng cách giữa các hàng
- `firstRowDistance`: khoảng cách hàng đầu tới màn hình
- `rowRise`: độ nâng mỗi hàng (độ dốc)
- `eyeHeight`: độ cao mắt người so với mặt ghế
- `screenCenterY`, `screenHeight`: vị trí/kích thước màn hình

Nếu muốn 1:1 theo từng rạp/phòng:

- Nên lưu các tham số này theo `CinemaHall` (admin nhập).
- Khi render, đọc từ DB thay vì hard-code.

---

## 8) Ghi chú kỹ thuật

- Viewer **không tạo request backend mới**: mọi thứ chạy client-side bằng JSON nhúng.
- Nếu Three.js không tải được, UI vẫn mở modal và vẫn hiển thị đánh giá (canvas sẽ báo lỗi tải 3D).
- Performance: số ghế thường <= vài trăm; Three.js render ổn.

---

## 9) Các file đã sửa

- `bookings/views.py`
- `templates/bookings/select_seats.html`
