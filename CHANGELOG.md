# Nhật ký thay đổi

Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.0.0/); dự án dùng
[Semantic Versioning](https://semver.org/lang/vi/).

## [0.3.0] — 2026-07-18

### Thêm — Gói A (Năng suất)
- **Tải song song** nhiều link cùng lúc (1–4, mặc định 3) — nhanh hơn hẳn khi tải hàng loạt;
  mỗi link hiển thị tiến độ riêng trong bảng.
- Nút **Tải lại link lỗi** — chỉ thử lại link thất bại/huỷ, không làm lại từ đầu.
- **Báo khi xong** (âm thanh) + tuỳ chọn **tự mở thư mục** khi hoàn tất.

### Thêm — Gói B (Thông minh)
- **Xem trước** tiêu đề / thời lượng / kênh / dung lượng ước tính trước khi tải.
- **Lịch sử tải**: tự bỏ qua video đã tải (ghi vào `da-tai.txt`), kèm nút xoá lịch sử.
- **Sửa tên file khi tiêu đề trống/vô hình** (ví dụ U+3164) → đổi thành `<mã video>.<đuôi>`.

### Thêm — Gói C (Nâng cao)
- **Cắt đoạn** làm clip (ví dụ `00:30-01:30`).
- **Chọn item playlist** (ví dụ `1-5,10`).
- **Cookies từ file** `.txt` (ngoài cookies từ trình duyệt).
- **Proxy** (ví dụ `socks5://127.0.0.1:1080`) để vượt chặn địa lý.

### Sửa
- Thêm thư mục ffmpeg vào `PATH` khi chạy — nếu không, tính năng "cắt đoạn"
  (dùng FFmpegFD) báo thiếu ffmpeg dù đã kèm sẵn, đặc biệt trong bản `.exe`.

## [0.2.1] — 2026-07-18

Bản phát hành công khai mã nguồn mở đầu tiên.

### Thay đổi
- Toàn bộ cách xưng hô trong ứng dụng chuyển sang **trung lập, hướng dịch vụ** (xưng "bạn"),
  bỏ mọi cách gọi mang tính cá nhân.
- Thêm hộp thoại **Giới thiệu** (phiên bản, link mã nguồn, giấy phép, cam kết riêng tư).
- Thêm hạ tầng dự án mã nguồn mở đầy đủ: `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`,
  `CHANGELOG.md`, mẫu Issue, và CI tự build & phát hành `.exe` khi tạo tag.

## [0.2.0] — 2026-07-16

### Thêm
- Giao diện **tiếng Việt có dấu 100%**; ép UTF-8 cho stdout để tránh lỗi bảng mã trên
  console Windows.
- Nhận diện tiêu đề video toàn ký tự vô hình (ví dụ U+3164) và hiển thị rõ ràng.

### Sửa
- **Ứng dụng từng báo "Hoàn tất" khi tải thất bại** vì không đọc mã trả về của yt-dlp
  (`ignoreerrors` nuốt lỗi). Nay đọc mã trả về nên chuỗi tự-sửa-lỗi thật sự chạy.
- **Dọn nguyên liệu thô còn sót** (`.webm`, `.webp`, `.fNNN`) khi hậu kỳ hỏng, thay vì
  để lại khiến người dùng tưởng là file lỗi.
- Ép ảnh bìa `.webp` → `.jpg` để tương thích với nhiều máy nghe nhạc.

## [0.1.0] — 2026-07-16

### Thêm
- Bản đầu tiên: tải video/audio đa định dạng, đa nền tảng qua yt-dlp.
- Giao diện hai lớp (Tải xuống đơn giản + Nâng cao đầy đủ).
- Tự chẩn đoán phụ thuộc, tự cập nhật yt-dlp không cần pip, đóng gói một file `.exe`.
