<div align="center">

# DonDow

**Trình tải video & audio miễn phí, mã nguồn mở — giao diện tiếng Việt cho [yt-dlp](https://github.com/yt-dlp/yt-dlp).**

*A free, open-source video & audio downloader with a Vietnamese GUI, powered by yt-dlp.*

[![License: Unlicense](https://img.shields.io/badge/license-Unlicense-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/nền_tảng-Windows-0078D6.svg)](#tải-về)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776AB.svg)](https://www.python.org/)
[![Release](https://img.shields.io/github/v/release/DonQuaan/DonDow?label=phiên%20bản)](https://github.com/DonQuaan/DonDow/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/DonQuaan/DonDow/total?label=lượt%20tải)](https://github.com/DonQuaan/DonDow/releases)

</div>

---

Dán link, chọn nơi lưu, bấm **Tải xuống**. Hỗ trợ hơn 1800 nền tảng (YouTube, Facebook, X, TikTok, Instagram, SoundCloud…) qua yt-dlp, đóng gói thành **một file `.exe` bấm đúp là chạy** — không cần cài Python, không cần cài ffmpeg.

## Tải về

Vào **[trang Releases](https://github.com/DonQuaan/DonDow/releases/latest)** và tải một trong hai bản:

| File | Dung lượng | Dùng khi |
|---|---|---|
| **`DonDow.exe`** | ~98 MB | Khuyến nghị. Kèm sẵn ffmpeg, tải về là chạy được ngay. |
| `DonDow-lite.exe` | ~28 MB | Bản nhẹ. Lần đầu chạy sẽ tự tải ffmpeg (~90 MB) về máy. |

Bấm đúp để mở. Không cần cài đặt gì thêm.

> ⚠️ Windows SmartScreen có thể cảnh báo "Unknown publisher" vì file chưa mua chứng chỉ ký số. Đây là hiện tượng bình thường với phần mềm mã nguồn mở miễn phí — bấm **More info → Run anyway**. Bạn có thể tự kiểm chứng bằng cách đọc mã nguồn và tự build (xem [bên dưới](#build-từ-mã-nguồn)).

## Tính năng

**Màn hình chính** — chỉ những gì dùng hằng ngày
- Tải **video** (360p → 4K, mp4/mkv/webm) hoặc chỉ **audio** (mp3/m4a/opus/flac/wav/vorbis)
- Dán **nhiều link cùng lúc**, **tải song song** (1–4 link), mỗi link có tiến độ riêng
- Nút **Tải lại link lỗi** — chỉ thử lại cái thất bại
- **Báo khi xong** (âm thanh) + tuỳ chọn tự mở thư mục
- Thanh trượt **băng thông**: kéo hết sang trái để dùng tối đa đường truyền
- Nút **Xem trước** (tiêu đề/thời lượng/kênh/dung lượng) và **Xem mọi định dạng**

**Tab Nâng cao** — toàn bộ sức mạnh của yt-dlp
- Playlist / kênh · phụ đề (tải + nhúng) · ảnh bìa · thông tin · chương · SponsorBlock
- **Lịch sử tải**: tự bỏ qua video đã tải · **cắt đoạn** làm clip · **chọn item playlist**
- **Cookies từ trình duyệt hoặc file** · **Proxy** vượt chặn địa lý
- Số link song song, số mảnh mỗi link, số lần thử lại, mẫu đặt tên file
- Ô nhập **tham số yt-dlp thô** — mọi cờ thật của yt-dlp đều dùng được
- Nút **Chẩn đoán hệ thống**, **Cập nhật yt-dlp**, **Tải ffmpeg**, **Giới thiệu**

**Tự sửa lỗi.** Khi tải thất bại, app tự thử một chuỗi chiến lược leo thang (đổi trình phát YouTube, hạ định dạng, nạp cookies, bỏ kiểm tra chứng chỉ, dùng trình trích xuất tổng quát) và ghi rõ bước nào cứu được.

**Tự cập nhật.** YouTube đổi cơ chế liên tục khiến yt-dlp cần cập nhật thường xuyên. Nút **Cập nhật yt-dlp** tải bản mới thẳng từ PyPI mà không cần pip — nên bản `.exe` tự sửa được chính nó, không cần build lại.

## Về Spotify

Spotify **không tải được** bằng yt-dlp vì toàn bộ audio được mã hoá DRM (Widevine). yt-dlp không có trình trích xuất cho Spotify và sẽ không bao giờ có. Dán link Spotify vào, DonDow sẽ báo lỗi giải thích rõ thay vì giả vờ làm được. Cách thay thế: mở bài hát trên YouTube / SoundCloud / Bandcamp rồi tải từ đó.

## Build từ mã nguồn

Cần **Python 3.9+** (Windows). Chạy trực tiếp không cần build:

```bash
git clone https://github.com/DonQuaan/DonDow.git
cd DonDow
pip install -r requirements.txt
python DonDow.py
```

Đóng gói thành `.exe`:

```bash
pip install pyinstaller
python build.py              # kèm ffmpeg  → ~98 MB, chạy offline ngay
python build.py --no-ffmpeg  # không kèm    → ~28 MB, tự tải ffmpeg lần đầu
```

Kết quả nằm ở `dist/DonDow.exe`. Chẩn đoán không cần giao diện: `python DonDow.py --diagnose`.

## Kiến trúc

| File | Vai trò |
|---|---|
| [`DonDow.py`](DonDow.py) | Toàn bộ ứng dụng — một file, chỉ dùng thư viện chuẩn Python + `yt_dlp` |
| [`build.py`](build.py) | Đóng gói ra `.exe` bằng PyInstaller |
| [`.github/workflows/`](.github/workflows) | CI kiểm tra + tự build & phát hành khi tạo tag |

Giao diện dùng **tkinter** (có sẵn trong Python) nên khởi động nhanh và không thêm phụ thuộc. yt-dlp được gọi **như thư viện** chứ không phải chạy tiến trình con, để lấy tiến độ và danh sách định dạng trực tiếp.

## Quyền riêng tư

Không thu thập dữ liệu, không quảng cáo, không máy chủ trung gian, không telemetry. Ứng dụng chỉ kết nối mạng tới: trang bạn dán link để tải · PyPI (khi bấm cập nhật yt-dlp) · gyan.dev (khi tải ffmpeg). Mọi tệp tải về nằm trên máy của bạn.

## Đóng góp

Rất hoan nghênh. Xem [CONTRIBUTING.md](CONTRIBUTING.md). Báo lỗi hoặc đề xuất tính năng qua [Issues](https://github.com/DonQuaan/DonDow/issues).

## Giấy phép

[Unlicense](LICENSE) — phạm vi công cộng, giống yt-dlp. Tự do dùng, sửa, phân phối cho mọi mục đích. Mã nguồn mở 100%.

DonDow chỉ là lớp giao diện; công sức tải nằm ở [yt-dlp](https://github.com/yt-dlp/yt-dlp) và [FFmpeg](https://ffmpeg.org). Xin cảm ơn hai dự án này.
