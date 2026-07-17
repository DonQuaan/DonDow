# Đóng góp cho DonDow

Cảm ơn bạn đã quan tâm. DonDow cố tình giữ nhỏ gọn và dễ hiểu — vui lòng tôn trọng
các ràng buộc dưới đây khi gửi thay đổi.

## Nguyên tắc thiết kế (xin đừng phá)

1. **Một file duy nhất.** Toàn bộ ứng dụng nằm trong [`DonDow.py`](DonDow.py). Không tách module.
2. **Chỉ thư viện chuẩn + `yt_dlp`.** Không thêm phụ thuộc runtime nào khác. Giao diện dùng
   `tkinter` (có sẵn trong Python) để khởi động nhanh và giữ file `.exe` nhỏ.
3. **yt-dlp là thư viện, không phải tiến trình con.** Gọi `yt_dlp.YoutubeDL(opts)` trực tiếp.
4. **Trung thực với người dùng.** Không hứa cái không làm được (ví dụ Spotify có DRM).
   Khi tải hỏng phải báo hỏng, không báo thành công giả.
5. **Tiếng Việt có dấu** cho mọi chuỗi hiển thị. Xưng hô trung lập ("bạn"), giọng dịch vụ.

## Chạy thử

```bash
pip install -r requirements.txt
python DonDow.py            # mở giao diện
python DonDow.py --diagnose # kiểm tra phụ thuộc, không cần giao diện
```

## Trước khi gửi Pull Request

- **Chạy thật, không chỉ đọc code.** Kiểm tra ít nhất một link video và một link audio.
- **Test cả đường thất bại**, không chỉ đường thành công (đây là nơi bug hay ẩn).
- Kiểm tra cú pháp: `python -c "import ast; ast.parse(open('DonDow.py',encoding='utf-8').read())"`
- Nếu đổi hành vi hiển thị, cập nhật [`CHANGELOG.md`](CHANGELOG.md).
- Giữ diff tối thiểu; đừng định dạng lại code không liên quan.

## Phiên bản & phát hành

- Scheme: `MAJOR.MINOR.PATCH`, sửa ở `APP_VERSION` trong `DonDow.py`.
- Người bảo trì tạo tag `vX.Y.Z` → CI tự build và phát hành `.exe`. Đừng tự tăng MAJOR trong PR.

## Báo lỗi

Mở [Issue](https://github.com/DonQuaan/DonDow/issues) kèm: link (hoặc loại nền tảng), thao tác
đã làm, và nội dung tab **Nhật ký** trong app (bấm "Lưu ra file" để xuất).
