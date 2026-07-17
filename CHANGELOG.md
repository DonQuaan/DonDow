# Nhật ký thay đổi

Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.0.0/); dự án dùng
[Semantic Versioning](https://semver.org/lang/vi/).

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
