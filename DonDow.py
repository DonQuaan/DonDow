#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DonDow — giao diện tiếng Việt cho yt-dlp. Một file duy nhất.

Chạy:  python DonDow.py
Build: python build.py

Giấy phép: Unlicense (public domain), giống yt-dlp.
"""

import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import zipfile
from pathlib import Path

APP_NAME = "DonDow"
APP_VERSION = "0.2.1"
APP_URL = "https://github.com/DonQuaan/DonDow"

# Console Windows mặc định là cp1252/cp437, không encode nổi tiếng Việt lẫn tên
# file CJK. Không ép UTF-8 ở đây thì mọi print() có dấu sẽ ném UnicodeEncodeError.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass   # stdout bị nuốt (bản .exe --windowed) thì bỏ qua

FROZEN = getattr(sys, "frozen", False)
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
APP_DIR = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent

if sys.platform == "win32":
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / APP_NAME
else:
    DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / APP_NAME

BIN_DIR = DATA_DIR / "bin"
LIB_DIR = DATA_DIR / "lib"          # yt-dlp bản tự cập nhật, ưu tiên hơn bản đóng gói
CONFIG_FILE = DATA_DIR / "config.json"
EXE_SUFFIX = ".exe" if sys.platform == "win32" else ""

for d in (DATA_DIR, BIN_DIR, LIB_DIR):
    d.mkdir(parents=True, exist_ok=True)

# yt-dlp trong LIB_DIR phải được ưu tiên hơn bản đóng gói trong .exe, nếu không
# nút "Cập nhật yt-dlp" sẽ vô nghĩa với bản .exe.
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


# ---------------------------------------------------------------- khởi động

def _pip_install(args, log=print):
    """Chạy pip. Chỉ dùng được khi chạy từ mã nguồn, không dùng được trong .exe."""
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q"] + args
    log("$ " + " ".join(cmd))
    return subprocess.run(cmd, creationflags=CREATE_NO_WINDOW).returncode == 0


def ensure_ytdlp(log=print):
    """Bảo đảm import được yt_dlp. Trả về module hoặc None."""
    try:
        import yt_dlp
        return yt_dlp
    except ImportError:
        pass

    if FROZEN:
        log("LỖI: bản .exe thiếu yt-dlp trong gói. Cần build lại.")
        return None

    log("Không tìm thấy yt-dlp, đang cài đặt...")
    if not _pip_install(["yt-dlp"], log):
        return None
    try:
        import yt_dlp
        return yt_dlp
    except ImportError:
        return None


def pypi_latest(package):
    """Trả về (phiên_bản, url_wheel) của bản mới nhất trên PyPI."""
    with urllib.request.urlopen(f"https://pypi.org/pypi/{package}/json", timeout=20) as r:
        data = json.load(r)
    version = data["info"]["version"]
    for f in data["urls"]:
        if f["packagetype"] == "bdist_wheel" and f["filename"].endswith("-none-any.whl"):
            return version, f["url"]
    raise RuntimeError("Không tìm thấy wheel phù hợp trên PyPI")


def update_ytdlp(log=print):
    """
    Cập nhật yt-dlp KHÔNG cần pip: tải wheel từ PyPI rồi giải nén vào LIB_DIR.
    Wheel chỉ là file zip, nên cách này chạy được cả trong bản .exe đóng băng.
    """
    try:
        import yt_dlp
        current = yt_dlp.version.__version__
    except Exception:
        current = "(không rõ)"

    log(f"yt-dlp hiện tại: {current}")
    log("Đang hỏi PyPI bản mới nhất...")
    latest, wheel_url = pypi_latest("yt-dlp")
    log(f"Bản mới nhất: {latest}")

    if latest == current:
        log("Đã là bản mới nhất rồi. Không cần làm gì.")
        return False

    log(f"Đang tải {wheel_url}")
    with urllib.request.urlopen(wheel_url, timeout=120) as r:
        blob = r.read()

    log(f"Đang giải nén vào {LIB_DIR}")
    old = LIB_DIR / "yt_dlp"
    if old.exists():
        shutil.rmtree(old, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name in z.namelist():
            if name.startswith("yt_dlp/") or name.startswith("yt_dlp-"):
                z.extract(name, LIB_DIR)

    log(f"Xong: {current} → {latest}. KHỞI ĐỘNG LẠI DonDow để áp dụng.")
    return True


# ---------------------------------------------------------------- ffmpeg

FFMPEG_ZIP_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"

# yt-dlp bản 2025 trở đi đã ngừng hỗ trợ trích xuất YouTube khi không có JS runtime
# (dùng để giải mã signature). Chỉ 'deno' được bật mặc định, còn lại phải khai báo rõ.
JS_RUNTIMES = ("deno", "node", "bun", "qjs")


def find_js_runtime():
    """Trả về tên JS runtime đầu tiên tìm thấy trên PATH, hoặc None."""
    for rt in JS_RUNTIMES:
        if shutil.which(rt):
            return rt
    return None


def find_ffmpeg():
    """
    Tìm thư mục chứa ffmpeg theo thứ tự ưu tiên:
      1. Gói trong .exe   2. BIN_DIR (đã tải trước đó)   3. PATH hệ thống
    Trả về Path thư mục, hoặc None.
    """
    for d in (BUNDLE_DIR, BIN_DIR, APP_DIR):
        if (d / f"ffmpeg{EXE_SUFFIX}").exists():
            return d
    found = shutil.which("ffmpeg")
    return Path(found).parent if found else None


def download_ffmpeg(log=print, progress=None):
    """Tải ffmpeg về BIN_DIR. Chỉ cần khi bản build không kèm sẵn ffmpeg."""
    if sys.platform != "win32":
        log("Tự tải ffmpeg chỉ hỗ trợ Windows. Hãy cài bằng trình quản lý gói của hệ điều hành.")
        return False

    log(f"Đang tải ffmpeg từ {FFMPEG_ZIP_URL}")
    log("(khoảng 90MB, tuỳ mạng có thể mất vài phút)")
    tmp = BIN_DIR / "ffmpeg-tam.zip"
    try:
        with urllib.request.urlopen(FFMPEG_ZIP_URL, timeout=60) as r:
            total = int(r.headers.get("Content-Length", 0))
            done = 0
            with open(tmp, "wb") as f:
                while True:
                    chunk = r.read(262144)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    if progress and total:
                        progress(done / total * 100)

        log("Đang giải nén...")
        with zipfile.ZipFile(tmp) as z:
            for member in z.namelist():
                base = os.path.basename(member)
                if base in (f"ffmpeg{EXE_SUFFIX}", f"ffprobe{EXE_SUFFIX}"):
                    with z.open(member) as src, open(BIN_DIR / base, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    log(f"  → {BIN_DIR / base}")
        return (BIN_DIR / f"ffmpeg{EXE_SUFFIX}").exists()
    except Exception as e:
        log(f"LỖI khi tải ffmpeg: {e}")
        return False
    finally:
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------- cấu hình

DEFAULT_CONFIG = {
    "outdir": str(Path.home() / "Downloads" / APP_NAME),
    "mode": "video",
    "quality": "best",
    "container": "mp4",
    "audio_codec": "mp3",
    "audio_quality": "0",
    "ratelimit_kbps": 0,          # 0 = không giới hạn
    "concurrency": 16,
    "playlist": False,
    "subs": False,
    "sub_langs": "vi,en",
    "embed_subs": True,
    "thumbnail": True,
    "metadata": True,
    "chapters": True,
    "sponsorblock": False,
    "cookies_browser": "(không dùng)",
    "retries": 10,
    "outtmpl": "%(title).200B [%(id)s].%(ext)s",
    "extra_args": "",
    "autofix": True,
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        if CONFIG_FILE.exists():
            cfg.update(json.loads(CONFIG_FILE.read_text("utf-8")))
    except Exception:
        pass
    return cfg


def save_config(cfg):
    try:
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), "utf-8")
    except Exception:
        pass


# ---------------------------------------------------------------- lõi

QUALITY_PRESETS = [
    ("Tốt nhất (tự động)", "best"),
    ("4K — 2160p", "2160"),
    ("2K — 1440p", "1440"),
    ("Full HD — 1080p", "1080"),
    ("HD — 720p", "720"),
    ("SD — 480p", "480"),
    ("Thấp — 360p", "360"),
    ("Nhỏ nhất (tiết kiệm dung lượng)", "worst"),
]

AUDIO_CODECS = ["mp3", "m4a", "opus", "flac", "wav", "vorbis", "(giữ nguyên gốc)"]
CONTAINERS = ["mp4", "mkv", "webm", "(tự động)"]
BROWSERS = ["(không dùng)", "chrome", "edge", "firefox", "brave", "opera",
            "vivaldi", "chromium", "safari"]
NO_COOKIES = "(không dùng)"

SPOTIFY_RE = re.compile(r"(open\.)?spotify\.com", re.I)

SPOTIFY_MSG = (
    "Spotify không tải được bằng yt-dlp.\n\n"
    "Lý do: Spotify mã hoá toàn bộ audio bằng DRM Widevine. yt-dlp không có "
    "trình trích xuất cho Spotify và sẽ không bao giờ có — đây là giới hạn kỹ "
    "thuật và pháp lý, không phải lỗi của DonDow.\n\n"
    "Cách làm được: mở bài hát đó trên YouTube / SoundCloud / Bandcamp rồi dán "
    "link vào đây. DonDow sẽ tải audio chất lượng cao nhất có sẵn.\n\n"
    "(Mọi app quảng cáo \"tải được Spotify\" thực chất đều đang làm điều này — "
    "đọc tên bài rồi tải lại từ YouTube.)"
)


def build_format_selector(cfg):
    """Dịch lựa chọn trên giao diện thành chuỗi chọn định dạng của yt-dlp."""
    if cfg["mode"] == "audio":
        return "bestaudio/best"

    q = cfg["quality"]
    if q == "best":
        return "bestvideo*+bestaudio/best"
    if q == "worst":
        return "worstvideo*+worstaudio/worst"
    h = int(q)
    return (
        f"bestvideo[height<={h}]+bestaudio/"
        f"best[height<={h}]/"
        f"bestvideo*+bestaudio/best"
    )


def build_opts(cfg, hooks=None, override=None):
    """Dựng dict tuỳ chọn cho yt_dlp.YoutubeDL từ cấu hình giao diện."""
    outdir = Path(cfg["outdir"])
    outdir.mkdir(parents=True, exist_ok=True)

    tmpl = cfg["outtmpl"] or DEFAULT_CONFIG["outtmpl"]
    if cfg["playlist"]:
        tmpl = "%(playlist_title)s/%(playlist_index)03d - " + tmpl

    opts = {
        "format": build_format_selector(cfg),
        "outtmpl": {"default": str(outdir / tmpl)},
        "noplaylist": not cfg["playlist"],
        "concurrent_fragment_downloads": max(1, int(cfg["concurrency"])),
        "retries": int(cfg["retries"]),
        "fragment_retries": int(cfg["retries"]),
        "extractor_retries": 3,
        "continuedl": True,
        "ignoreerrors": "only_download",
        "noprogress": True,          # tiến độ đi qua hook, không in ra stdout
        "quiet": True,
        "no_warnings": False,
        "postprocessors": [],
        "windowsfilenames": sys.platform == "win32",
        "trim_file_name": 180,
    }

    if hooks:
        opts["progress_hooks"] = [hooks]

    ff = find_ffmpeg()
    if ff:
        opts["ffmpeg_location"] = str(ff)

    rt = find_js_runtime()
    if rt and rt != "deno":          # deno đã là mặc định của yt-dlp
        opts["js_runtimes"] = {rt: {}}

    if cfg["ratelimit_kbps"]:
        opts["ratelimit"] = int(cfg["ratelimit_kbps"]) * 1024

    # aria2c cho tốc độ tối đa với link không chia mảnh
    if shutil.which("aria2c") and not cfg["ratelimit_kbps"]:
        opts["external_downloader"] = {"default": "aria2c"}
        opts["external_downloader_args"] = {
            "aria2c": ["-x", "16", "-s", "16", "-k", "1M", "--file-allocation=none"]
        }

    if cfg["cookies_browser"] != NO_COOKIES:
        opts["cookiesfrombrowser"] = (cfg["cookies_browser"],)

    # --- audio ---
    if cfg["mode"] == "audio":
        if cfg["audio_codec"] != "(giữ nguyên gốc)":
            opts["postprocessors"].append({
                "key": "FFmpegExtractAudio",
                "preferredcodec": cfg["audio_codec"],
                "preferredquality": cfg["audio_quality"],
            })
    else:
        if cfg["container"] != "(tự động)":
            opts["merge_output_format"] = cfg["container"]

    # --- phụ đề ---
    if cfg["subs"]:
        opts["writesubtitles"] = True
        opts["writeautomaticsub"] = True
        opts["subtitleslangs"] = [s.strip() for s in cfg["sub_langs"].split(",") if s.strip()]
        if cfg["embed_subs"] and cfg["mode"] == "video":
            opts["postprocessors"].append({"key": "FFmpegEmbedSubtitle"})

    # --- ảnh bìa / thông tin / chương ---
    if cfg["thumbnail"]:
        opts["writethumbnail"] = True
        # Chuỗi rỗng = KHÔNG giữ ảnh bìa của playlist thành file riêng. Bản CLI của
        # yt-dlp tự đặt cái này khi thấy --embed-thumbnail; dùng thư viện thì phải tự đặt.
        opts["outtmpl"]["pl_thumbnail"] = ""
        # YouTube trả ảnh bìa .webp — nhiều máy nghe nhạc không đọc được webp nhúng
        # trong thẻ mp3, nên ép về jpg cho chắc.
        opts["postprocessors"].append({"key": "FFmpegThumbnailsConvertor",
                                       "format": "jpg", "when": "before_dl"})
        # already_have_thumbnail=False ⇒ xoá file ảnh sau khi nhúng xong.
        opts["postprocessors"].append({"key": "EmbedThumbnail",
                                       "already_have_thumbnail": False})
    if cfg["metadata"]:
        opts["postprocessors"].append({
            "key": "FFmpegMetadata",
            "add_metadata": True,
            "add_chapters": cfg["chapters"],
        })
    if cfg["sponsorblock"]:
        opts["postprocessors"].insert(0, {
            "key": "SponsorBlock",
            "categories": ["sponsor", "selfpromo", "interaction"],
            "when": "after_filter",
        })
        opts["postprocessors"].append({
            "key": "ModifyChapters",
            "remove_sponsor_segments": ["sponsor", "selfpromo", "interaction"],
        })

    # --- tham số thô của người dùng (ưu tiên cao nhất) ---
    if cfg["extra_args"].strip():
        opts.update(parse_extra_args(cfg["extra_args"]))

    if override:
        opts.update(override)
    return opts


def parse_extra_args(text):
    """
    Dịch tham số dòng lệnh yt-dlp thành dict tuỳ chọn của thư viện.
    Dùng chính bộ phân tích của yt-dlp nên hỗ trợ ĐÚNG mọi cờ thật.
    """
    try:
        import shlex
        from yt_dlp.__init__ import parse_options
        parsed = parse_options(shlex.split(text))
        base = parse_options([])
        # Chỉ lấy tuỳ chọn KHÁC mặc định, tránh đè bẹp lựa chọn trên giao diện
        return {k: v for k, v in parsed.ydl_opts.items()
                if k in base.ydl_opts and base.ydl_opts[k] != v}
    except Exception:
        return {}


def fix_strategies(cfg):
    """Chuỗi chiến lược tự sửa lỗi, leo thang từ nhẹ đến nặng."""
    s = [
        ("Thử lại nguyên trạng", {}),
        ("Đổi trình phát YouTube sang android/ios/tv",
         {"extractor_args": {"youtube": {"player_client": ["android", "ios", "tv", "web"]}}}),
        ("Hạ chuỗi chọn định dạng xuống bestvideo+bestaudio/best",
         {"format": "bestvideo+bestaudio/best"}),
    ]
    if cfg["cookies_browser"] == NO_COOKIES:
        for b in ("chrome", "edge", "firefox"):
            s.append((f"Nạp cookies từ {b} (cho link cần đăng nhập)",
                      {"cookiesfrombrowser": (b,)}))
    s += [
        ("Dùng định dạng an toàn nhất (best, không ghép)",
         {"format": "best", "merge_output_format": None}),
        ("Bỏ kiểm tra chứng chỉ TLS + bật kết nối kiểu cũ",
         {"nocheckcertificate": True, "legacyserverconnect": True}),
        ("Ép dùng trình trích xuất tổng quát", {"force_generic_extractor": True}),
    ]
    return s


class Downloader:
    """Chạy yt-dlp trong luồng riêng, đẩy sự kiện về giao diện qua hàng đợi."""

    def __init__(self, ui_queue):
        self.q = ui_queue
        self.cancel = threading.Event()
        self.thread = None
        self.produced = set()   # file yt-dlp đã tạo ra cho link đang chạy

    def emit(self, kind, **kw):
        self.q.put({"kind": kind, **kw})

    def log(self, msg):
        self.emit("log", msg=msg)

    def is_running(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self, urls, cfg):
        self.cancel.clear()
        self.thread = threading.Thread(target=self._run, args=(urls, cfg), daemon=True)
        self.thread.start()

    def stop(self):
        self.cancel.set()

    def _hook(self, d):
        if self.cancel.is_set():
            raise KeyboardInterrupt("Người dùng huỷ")
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes") or 0
            self.emit("progress",
                      pct=(done / total * 100) if total else 0,
                      speed=d.get("speed") or 0,
                      eta=d.get("eta") or 0,
                      done=done, total=total,
                      name=os.path.basename(d.get("filename") or ""))
        elif d["status"] == "finished":
            if d.get("filename"):
                self.produced.add(d["filename"])
            self.emit("progress", pct=100, speed=0, eta=0, done=0, total=0,
                      name=os.path.basename(d.get("filename") or ""))
            self.log("  Tải xong. Đang xử lý hậu kỳ (ghép/chuyển định dạng)...")
            self.log("  File dài vài tiếng có thể mất vài phút — trong lúc này thư mục")
            self.log("  sẽ tạm thời có thêm file .webm/.webp, xong là chúng tự biến mất.")

    def _sweep(self, cfg):
        """
        Dọn nguyên liệu thô còn sót khi tải/hậu kỳ hỏng (.webm audio gốc, .webp ảnh bìa).
        Không có ffmpeg nuốt vào thì chúng vô dụng; để lại chỉ làm người dùng tưởng
        là file tải được. Chỉ động tới file trùng gốc tên với cái yt-dlp vừa tạo ra.
        """
        # yt-dlp đặt tên luồng riêng là "<tên>.f251.webm" — bỏ luôn đuôi .fNNN để gom
        # cả ảnh bìa (<tên>.webp) lẫn các luồng rời về cùng một gốc tên.
        def base(name):
            return re.sub(r"\.f\d+$", "", Path(name).with_suffix("").name)

        stems = {base(f) for f in self.produced}
        if not stems:
            return
        for f in list(Path(cfg["outdir"]).rglob("*")):
            if f.is_file() and base(f.name) in stems:
                try:
                    f.unlink()
                    self.log(f"  Đã dọn rác: {f.name}")
                except OSError:
                    pass

    def _run(self, urls, cfg):
        import yt_dlp

        ok = fail = 0
        for i, url in enumerate(urls, 1):
            if self.cancel.is_set():
                break
            self.emit("item", index=i, total=len(urls), url=url, status="Đang tải")
            self.log("")
            self.log(f"═══ [{i}/{len(urls)}] {url}")

            if SPOTIFY_RE.search(url):
                self.log("BỎ QUA: link Spotify — xem giải thích trong hộp thoại.")
                self.emit("spotify")
                self.emit("item", index=i, total=len(urls), url=url, status="Bỏ qua (Spotify)")
                fail += 1
                continue

            if self._download_with_fixes(url, cfg, yt_dlp):
                ok += 1
                self.emit("item", index=i, total=len(urls), url=url, status="Xong")
            else:
                fail += 1
                self.emit("item", index=i, total=len(urls), url=url, status="Thất bại")

        self.emit("done", ok=ok, fail=fail, cancelled=self.cancel.is_set())

    def _download_with_fixes(self, url, cfg, yt_dlp):
        strategies = fix_strategies(cfg) if cfg["autofix"] else [("Tải", {})]
        # Nhớ theo LINK, không theo từng lần thử: mỗi chiến lược có thể để lại rác
        # riêng (vd .f251.webm của bestvideo+bestaudio). Xoá sổ sau mỗi lần thử thì
        # lúc dọn chỉ còn nhớ rác của lần cuối.
        self.produced.clear()

        for n, (label, override) in enumerate(strategies):
            if self.cancel.is_set():
                return False
            if n > 0:
                self.log(f"  [Tự sửa lỗi {n}/{len(strategies)-1}] {label}")

            try:
                opts = build_opts(cfg, hooks=self._hook, override=override)
                with yt_dlp.YoutubeDL(opts) as ydl:
                    code = ydl.download([url])

                # ignoreerrors='only_download' khiến yt-dlp NUỐT lỗi thay vì ném
                # exception — lỗi tải/hậu kỳ chỉ lộ ra qua mã trả về. Không đọc mã
                # này thì app báo "OK" trong khi thất bại, và chuỗi tự sửa lỗi dưới
                # đây không bao giờ chạy.
                if code != 0:
                    raise RuntimeError(
                        f"yt-dlp báo thất bại (mã {code}) — thường là hậu kỳ hỏng "
                        f"hoặc video không truy cập được")

                self.log(f"  OK — cứu được nhờ: {label}" if n > 0 else "  OK")
                return True

            except KeyboardInterrupt:
                self._sweep(cfg)
                self.log("  Đã huỷ.")
                return False
            except Exception as e:
                msg = str(e).strip().splitlines()[0] if str(e).strip() else repr(e)
                self.log(f"  Lỗi: {msg}")
                if not cfg["autofix"]:
                    self._sweep(cfg)
                    return False
                if n == len(strategies) - 1:
                    self._sweep(cfg)
                    self.log("  Đã thử hết cách. Gợi ý: mở tab Nâng cao, chọn trình duyệt ở")
                    self.log("  mục Cookies (nếu link cần đăng nhập), hoặc bấm Cập nhật yt-dlp.")
                    return False
        return False


def scan_formats(url, cfg):
    """Lấy danh sách mọi định dạng của một link. Chạy trong luồng gọi."""
    import yt_dlp
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "skip_download": True}
    ff = find_ffmpeg()
    if ff:
        opts["ffmpeg_location"] = str(ff)
    rt = find_js_runtime()
    if rt and rt != "deno":
        opts["js_runtimes"] = {rt: {}}
    if cfg["cookies_browser"] != NO_COOKIES:
        opts["cookiesfrombrowser"] = (cfg["cookies_browser"],)
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if "entries" in info:
        info = next((e for e in info["entries"] if e), info)
    return info


def diagnose(log):
    """Kiểm tra mọi phụ thuộc. Trả về True nếu không có vấn đề chặn đường."""
    blocking = []

    log("═" * 62)
    log(f"CHẨN ĐOÁN HỆ THỐNG — {APP_NAME} v{APP_VERSION}")
    log("═" * 62)

    log(f"[ TỐT ] Python {sys.version.split()[0]} "
        f"({'bản .exe' if FROZEN else 'chạy từ mã nguồn'})")
    log(f"        Thư mục dữ liệu: {DATA_DIR}")

    try:
        import yt_dlp
        log(f"[ TỐT ] yt-dlp {yt_dlp.version.__version__}")
        if str(LIB_DIR) in str(Path(yt_dlp.__file__).parent):
            log("        (đang dùng bản tự cập nhật trong LOCALAPPDATA)")
    except ImportError:
        log("[ LỖI ] yt-dlp: KHÔNG import được — đây là lỗi chặn đường")
        blocking.append("yt-dlp")

    ff = find_ffmpeg()
    if ff:
        try:
            out = subprocess.run([str(ff / f"ffmpeg{EXE_SUFFIX}"), "-version"],
                                 capture_output=True, text=True, timeout=15,
                                 encoding="utf-8", errors="replace",
                                 creationflags=CREATE_NO_WINDOW)
            log(f"[ TỐT ] ffmpeg: {out.stdout.splitlines()[0] if out.stdout else '?'}")
            log(f"        Vị trí: {ff}")
        except Exception as e:
            log(f"[ CẢNH ] ffmpeg thấy ở {ff} nhưng không chạy được: {e}")
            blocking.append("ffmpeg")
    else:
        log("[ LỖI ] ffmpeg: KHÔNG tìm thấy.")
        log("        Hậu quả: không ghép được video+audio (chỉ tải được 1 luồng),")
        log("        không chuyển sang mp3, không gắn ảnh bìa/thông tin.")
        log("        Bấm nút 'Tải ffmpeg' để sửa.")
        blocking.append("ffmpeg")

    rt = find_js_runtime()
    if rt:
        log(f"[ TỐT ] JS runtime: {rt} ({shutil.which(rt)})")
    else:
        log("[ CẢNH ] JS runtime: không có (deno/node/bun/qjs).")
        log("        yt-dlp đã ngừng hỗ trợ trích xuất YouTube khi thiếu JS runtime;")
        log("        một số định dạng có thể bị thiếu. Cài node hoặc deno cho chắc.")

    if shutil.which("aria2c"):
        log("[ TỐT ] aria2c: có — sẽ dùng để tăng tốc link không chia mảnh")
    else:
        log("[ THÔNG TIN ] aria2c: không có (không bắt buộc). Cài thêm để tải nhanh")
        log("        hơn với một số trang. yt-dlp vẫn dùng 16 mảnh song song.")

    try:
        t0 = time.time()
        urllib.request.urlopen("https://www.youtube.com", timeout=10).read(1)
        log(f"[ TỐT ] Mạng: kết nối được ({(time.time()-t0)*1000:.0f} ms tới youtube.com)")
    except Exception as e:
        log(f"[ CẢNH ] Mạng: không tới được youtube.com ({e})")

    cfg = load_config()
    out = Path(cfg["outdir"])
    try:
        out.mkdir(parents=True, exist_ok=True)
        probe = out / ".dondow_thu_ghi"
        probe.write_text("x")
        probe.unlink()
        free = shutil.disk_usage(out).free / 1024**3
        log(f"[ TỐT ] Thư mục lưu: ghi được, còn trống {free:.1f} GB")
        log(f"        {out}")
        if free < 5:
            log("[ CẢNH ] Ổ đĩa gần đầy — video dài có thể tải hỏng giữa chừng.")
    except Exception as e:
        log(f"[ LỖI ] Thư mục lưu không ghi được: {e}")
        blocking.append("thư mục lưu")

    log("─" * 62)
    if blocking:
        log(f"KẾT LUẬN: có {len(blocking)} vấn đề CHẶN ĐƯỜNG → {', '.join(blocking)}")
    else:
        log("KẾT LUẬN: mọi thứ sẵn sàng.")
    log("═" * 62)
    return not blocking


# ---------------------------------------------------------------- giao diện

def human_bytes(n):
    if not n:
        return "0 B"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def human_time(s):
    if not s:
        return "--:--"
    s = int(s)
    return f"{s//3600}:{s%3600//60:02d}:{s%60:02d}" if s >= 3600 else f"{s//60}:{s%60:02d}"


def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk, scrolledtext

    cfg = load_config()
    ui_q = queue.Queue()
    dl = Downloader(ui_q)

    root = tk.Tk()
    root.title(f"{APP_NAME} v{APP_VERSION} — tải video/audio từ mọi nền tảng")
    root.geometry("1020x740")
    root.minsize(880, 640)

    style = ttk.Style()
    try:
        style.theme_use("vista" if sys.platform == "win32" else "clam")
    except tk.TclError:
        pass
    # Segoe UI hiển thị đủ dấu tiếng Việt trên Windows.
    style.configure("Go.TButton", font=("Segoe UI", 12, "bold"))
    style.configure("Hint.TLabel", foreground="#666")
    style.configure("Head.TLabel", font=("Segoe UI", 9, "bold"))

    V = {}   # biến tkinter, khớp 1-1 với khoá trong cfg

    def var(key, kind=tk.StringVar):
        v = kind(value=cfg[key])
        V[key] = v
        return v

    def collect():
        """Đọc mọi widget về dict cấu hình."""
        c = dict(cfg)
        for k, v in V.items():
            c[k] = v.get()
        c["quality"] = dict(QUALITY_PRESETS).get(V["quality"].get(), V["quality"].get())
        return c

    # ================= khu vực link =================
    top = ttk.Frame(root, padding=(10, 10, 10, 4))
    top.pack(fill="x")
    ttk.Label(top, text="Dán link vào đây (mỗi dòng một link — dán bao nhiêu cũng được):",
              style="Head.TLabel").pack(anchor="w")

    url_box = scrolledtext.ScrolledText(top, height=4, font=("Consolas", 9), wrap="none")
    url_box.pack(fill="x", pady=(3, 4))

    urlbar = ttk.Frame(top)
    urlbar.pack(fill="x")

    def paste_url():
        try:
            txt = root.clipboard_get().strip()
            if txt:
                cur = url_box.get("1.0", "end").strip()
                url_box.insert("end", ("\n" + txt) if cur else txt)
        except tk.TclError:
            pass

    def get_urls():
        return [u.strip() for u in url_box.get("1.0", "end").splitlines()
                if u.strip() and not u.strip().startswith("#")]

    ttk.Button(urlbar, text="Dán từ clipboard", command=paste_url).pack(side="left")
    ttk.Button(urlbar, text="Xoá hết",
               command=lambda: url_box.delete("1.0", "end")).pack(side="left", padx=4)
    ttk.Button(urlbar, text="Xem mọi định dạng của link đầu tiên",
               command=lambda: open_format_scanner()).pack(side="left", padx=4)

    # ================= các tab =================
    nb = ttk.Notebook(root)
    nb.pack(fill="both", expand=True, padx=10, pady=6)

    tab_main = ttk.Frame(nb, padding=12)
    tab_adv = ttk.Frame(nb, padding=12)
    tab_log = ttk.Frame(nb, padding=6)
    nb.add(tab_main, text="  Tải xuống  ")
    nb.add(tab_adv, text="  Nâng cao  ")
    nb.add(tab_log, text="  Nhật ký  ")

    # ---------- TAB TẢI XUỐNG ----------
    r = 0
    ttk.Label(tab_main, text="Kiểu tải:").grid(row=r, column=0, sticky="w", pady=5)
    mode_f = ttk.Frame(tab_main)
    mode_f.grid(row=r, column=1, sticky="w", columnspan=3)
    var("mode")
    ttk.Radiobutton(mode_f, text="Video (kèm tiếng)", variable=V["mode"],
                    value="video", command=lambda: sync_mode()).pack(side="left")
    ttk.Radiobutton(mode_f, text="Chỉ audio", variable=V["mode"],
                    value="audio", command=lambda: sync_mode()).pack(side="left", padx=14)

    r += 1
    lbl_q = ttk.Label(tab_main, text="Chất lượng video:")
    lbl_q.grid(row=r, column=0, sticky="w", pady=5)
    q_label = next((n for n, v in QUALITY_PRESETS if v == cfg["quality"]), QUALITY_PRESETS[0][0])
    V["quality"] = tk.StringVar(value=q_label)
    cb_q = ttk.Combobox(tab_main, textvariable=V["quality"], state="readonly", width=28,
                        values=[n for n, _ in QUALITY_PRESETS])
    cb_q.grid(row=r, column=1, sticky="w")

    lbl_c = ttk.Label(tab_main, text="Định dạng file:")
    lbl_c.grid(row=r, column=2, sticky="e", padx=(20, 6))
    var("container")
    cb_c = ttk.Combobox(tab_main, textvariable=V["container"], state="readonly",
                        width=14, values=CONTAINERS)
    cb_c.grid(row=r, column=3, sticky="w")

    r += 1
    lbl_ac = ttk.Label(tab_main, text="Định dạng audio:")
    lbl_ac.grid(row=r, column=0, sticky="w", pady=5)
    var("audio_codec")
    cb_ac = ttk.Combobox(tab_main, textvariable=V["audio_codec"], state="readonly",
                         width=28, values=AUDIO_CODECS)
    cb_ac.grid(row=r, column=1, sticky="w")
    ttk.Label(tab_main, text="(mp3 320kbps — hợp nhất cho máy nghe nhạc)",
              style="Hint.TLabel").grid(row=r, column=2, columnspan=2, sticky="w", padx=(20, 0))

    r += 1
    ttk.Separator(tab_main, orient="horizontal").grid(row=r, column=0, columnspan=4,
                                                      sticky="ew", pady=10)

    r += 1
    ttk.Label(tab_main, text="Lưu vào thư mục:").grid(row=r, column=0, sticky="w", pady=5)
    var("outdir")
    ttk.Entry(tab_main, textvariable=V["outdir"]).grid(row=r, column=1, columnspan=2,
                                                       sticky="ew", padx=(0, 6))

    def pick_dir():
        d = filedialog.askdirectory(initialdir=V["outdir"].get(), title="Chọn thư mục lưu")
        if d:
            V["outdir"].set(d)

    def open_dir():
        p = Path(V["outdir"].get())
        p.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(p)
        else:
            subprocess.Popen(["xdg-open" if sys.platform.startswith("linux") else "open", str(p)])

    df = ttk.Frame(tab_main)
    df.grid(row=r, column=3, sticky="w")
    ttk.Button(df, text="Chọn...", width=9, command=pick_dir).pack(side="left")
    ttk.Button(df, text="Mở", width=5, command=open_dir).pack(side="left", padx=3)

    r += 1
    ttk.Label(tab_main, text="Giới hạn băng thông:").grid(row=r, column=0, sticky="w", pady=5)
    bw_f = ttk.Frame(tab_main)
    bw_f.grid(row=r, column=1, columnspan=3, sticky="ew")
    V["ratelimit_kbps"] = tk.IntVar(value=cfg["ratelimit_kbps"])
    bw_lbl = ttk.Label(bw_f, text="", width=30, font=("Segoe UI", 9, "bold"))

    def on_bw(_=None):
        v = V["ratelimit_kbps"].get()
        bw_lbl.config(text="TỐI ĐA (không giới hạn)" if v == 0
                      else f"{v/1024:.1f} MB/s ({v} KB/s)")

    tk.Scale(bw_f, from_=0, to=51200, resolution=256, orient="horizontal",
             variable=V["ratelimit_kbps"], showvalue=False, command=on_bw,
             length=380).pack(side="left")
    bw_lbl.pack(side="left", padx=10)
    on_bw()

    r += 1
    ttk.Label(tab_main, text="Kéo hết sang trái = dùng toàn bộ băng thông mạng của bạn.",
              style="Hint.TLabel").grid(row=r, column=1, columnspan=3, sticky="w")

    r += 1
    ttk.Separator(tab_main, orient="horizontal").grid(row=r, column=0, columnspan=4,
                                                      sticky="ew", pady=10)

    r += 1
    go_f = ttk.Frame(tab_main)
    go_f.grid(row=r, column=0, columnspan=4, sticky="ew")
    btn_go = ttk.Button(go_f, text="TẢI XUỐNG", style="Go.TButton",
                        command=lambda: start_download())
    btn_go.pack(side="left", ipadx=30, ipady=8)
    btn_stop = ttk.Button(go_f, text="Dừng", state="disabled", command=lambda: dl.stop())
    btn_stop.pack(side="left", padx=8, ipady=8)

    r += 1
    pb = ttk.Progressbar(tab_main, mode="determinate", maximum=100)
    pb.grid(row=r, column=0, columnspan=4, sticky="ew", pady=(12, 3))

    r += 1
    status = ttk.Label(tab_main, text="Sẵn sàng. Dán link vào ô trên rồi bấm TẢI XUỐNG.")
    status.grid(row=r, column=0, columnspan=4, sticky="w")

    r += 1
    tree = ttk.Treeview(tab_main, columns=("st",), show="tree headings", height=6)
    tree.heading("#0", text="Link")
    tree.heading("st", text="Trạng thái")
    tree.column("#0", width=640)
    tree.column("st", width=150, anchor="center")
    tree.grid(row=r, column=0, columnspan=4, sticky="nsew", pady=(10, 0))

    tab_main.columnconfigure(1, weight=1)
    tab_main.rowconfigure(r, weight=1)

    def sync_mode():
        audio = V["mode"].get() == "audio"
        for w in (cb_q, cb_c):
            w.config(state="disabled" if audio else "readonly")
        for w in (lbl_q, lbl_c):
            w.config(foreground="#999" if audio else "")
        cb_ac.config(state="readonly" if audio else "disabled")
        lbl_ac.config(foreground="" if audio else "#999")

    sync_mode()

    # ---------- TAB NÂNG CAO ----------
    a = 0
    ttk.Label(tab_adv, text="Nội dung kèm theo", style="Head.TLabel") \
        .grid(row=a, column=0, columnspan=4, sticky="w", pady=(0, 4))
    a += 1
    for key, text in (("playlist", "Tải cả playlist / kênh (mặc định chỉ tải một video)"),
                      ("thumbnail", "Nhúng ảnh bìa vào file"),
                      ("metadata", "Nhúng thông tin (tiêu đề, tác giả, ngày đăng)"),
                      ("chapters", "Giữ chương (mốc thời gian)"),
                      ("sponsorblock", "SponsorBlock: cắt đoạn quảng cáo trong video YouTube")):
        var(key, tk.BooleanVar)
        ttk.Checkbutton(tab_adv, text=text, variable=V[key]) \
            .grid(row=a, column=0, columnspan=4, sticky="w")
        a += 1

    ttk.Separator(tab_adv, orient="horizontal").grid(row=a, column=0, columnspan=4,
                                                     sticky="ew", pady=8)
    a += 1
    ttk.Label(tab_adv, text="Phụ đề", style="Head.TLabel") \
        .grid(row=a, column=0, columnspan=4, sticky="w")
    a += 1
    var("subs", tk.BooleanVar)
    ttk.Checkbutton(tab_adv, text="Tải phụ đề", variable=V["subs"]) \
        .grid(row=a, column=0, sticky="w")
    var("embed_subs", tk.BooleanVar)
    ttk.Checkbutton(tab_adv, text="Nhúng thẳng vào video", variable=V["embed_subs"]) \
        .grid(row=a, column=1, sticky="w")
    ttk.Label(tab_adv, text="Ngôn ngữ:").grid(row=a, column=2, sticky="e", padx=(20, 4))
    var("sub_langs")
    ttk.Entry(tab_adv, textvariable=V["sub_langs"], width=18).grid(row=a, column=3, sticky="w")
    a += 1

    ttk.Separator(tab_adv, orient="horizontal").grid(row=a, column=0, columnspan=4,
                                                     sticky="ew", pady=8)
    a += 1
    ttk.Label(tab_adv, text="Đăng nhập & độ tin cậy", style="Head.TLabel") \
        .grid(row=a, column=0, columnspan=4, sticky="w")
    a += 1
    ttk.Label(tab_adv, text="Cookies từ trình duyệt:").grid(row=a, column=0, sticky="w", pady=3)
    var("cookies_browser")
    ttk.Combobox(tab_adv, textvariable=V["cookies_browser"], state="readonly",
                 width=16, values=BROWSERS).grid(row=a, column=1, sticky="w")
    ttk.Label(tab_adv, text="Bắt buộc cho Facebook / X / Instagram / video riêng tư.",
              style="Hint.TLabel").grid(row=a, column=2, columnspan=2, sticky="w")
    a += 1
    var("autofix", tk.BooleanVar)
    ttk.Checkbutton(tab_adv, text="Tự động sửa lỗi khi tải thất bại (thử các cách leo thang)",
                    variable=V["autofix"]).grid(row=a, column=0, columnspan=4, sticky="w")
    a += 1

    ttk.Separator(tab_adv, orient="horizontal").grid(row=a, column=0, columnspan=4,
                                                     sticky="ew", pady=8)
    a += 1
    ttk.Label(tab_adv, text="Tốc độ & kỹ thuật", style="Head.TLabel") \
        .grid(row=a, column=0, columnspan=4, sticky="w")
    a += 1
    ttk.Label(tab_adv, text="Số mảnh tải song song:").grid(row=a, column=0, sticky="w", pady=3)
    V["concurrency"] = tk.IntVar(value=cfg["concurrency"])
    ttk.Spinbox(tab_adv, from_=1, to=64, textvariable=V["concurrency"], width=6) \
        .grid(row=a, column=1, sticky="w")
    ttk.Label(tab_adv, text="Càng cao càng nhanh (16 là điểm ngọt). Quá cao có thể bị chặn.",
              style="Hint.TLabel").grid(row=a, column=2, columnspan=2, sticky="w")
    a += 1
    ttk.Label(tab_adv, text="Số lần thử lại:").grid(row=a, column=0, sticky="w", pady=3)
    V["retries"] = tk.IntVar(value=cfg["retries"])
    ttk.Spinbox(tab_adv, from_=0, to=100, textvariable=V["retries"], width=6) \
        .grid(row=a, column=1, sticky="w")
    a += 1
    ttk.Label(tab_adv, text="Mẫu đặt tên file:").grid(row=a, column=0, sticky="w", pady=3)
    var("outtmpl")
    ttk.Entry(tab_adv, textvariable=V["outtmpl"]).grid(row=a, column=1, columnspan=3, sticky="ew")
    a += 1
    ttk.Label(tab_adv, text="Tham số yt-dlp thô:").grid(row=a, column=0, sticky="w", pady=3)
    var("extra_args")
    ttk.Entry(tab_adv, textvariable=V["extra_args"], font=("Consolas", 9)) \
        .grid(row=a, column=1, columnspan=3, sticky="ew")
    a += 1
    ttk.Label(tab_adv, text='Ví dụ: --format "bv*[vcodec^=av01]+ba" --download-sections "*30-90"'
                            '  — để trống nếu không rành. Gõ gì ở đây sẽ đè lên lựa chọn ở trên.',
              style="Hint.TLabel").grid(row=a, column=1, columnspan=3, sticky="w")
    a += 1

    ttk.Separator(tab_adv, orient="horizontal").grid(row=a, column=0, columnspan=4,
                                                     sticky="ew", pady=8)
    a += 1
    ttk.Label(tab_adv, text="Bảo trì (tự kiểm tra & tự sửa)", style="Head.TLabel") \
        .grid(row=a, column=0, columnspan=4, sticky="w")
    a += 1
    maint = ttk.Frame(tab_adv)
    maint.grid(row=a, column=0, columnspan=4, sticky="w", pady=4)
    ttk.Button(maint, text="Chẩn đoán hệ thống",
               command=lambda: run_bg(lambda: diagnose(logmsg), "Đang chẩn đoán...")) \
        .pack(side="left")
    ttk.Button(maint, text="Cập nhật yt-dlp",
               command=lambda: run_bg(lambda: update_ytdlp(logmsg), "Đang cập nhật yt-dlp...")) \
        .pack(side="left", padx=5)
    ttk.Button(maint, text="Tải ffmpeg",
               command=lambda: run_bg(lambda: download_ffmpeg(logmsg), "Đang tải ffmpeg...")) \
        .pack(side="left", padx=5)
    ttk.Button(maint, text="Mở thư mục dữ liệu",
               command=lambda: os.startfile(DATA_DIR) if sys.platform == "win32" else None) \
        .pack(side="left", padx=5)

    def show_about():
        messagebox.showinfo(
            f"Giới thiệu {APP_NAME}",
            f"{APP_NAME} v{APP_VERSION}\n\n"
            "Ứng dụng tải video/audio miễn phí, mã nguồn mở, dựa trên yt-dlp.\n\n"
            f"Mã nguồn: {APP_URL}\n"
            "Giấy phép: Unlicense (phạm vi công cộng)\n\n"
            "Không thu thập dữ liệu, không quảng cáo, không máy chủ trung gian. "
            "Mọi tệp tải về nằm trên máy của bạn.")

    ttk.Button(maint, text="Giới thiệu", command=show_about).pack(side="left", padx=5)

    tab_adv.columnconfigure(3, weight=1)

    # ---------- TAB NHẬT KÝ ----------
    log_txt = scrolledtext.ScrolledText(tab_log, font=("Consolas", 9), wrap="word")
    log_txt.pack(fill="both", expand=True)
    logbar = ttk.Frame(tab_log)
    logbar.pack(fill="x", pady=4)

    def save_log():
        f = filedialog.asksaveasfilename(defaultextension=".txt",
                                         initialfile=f"{APP_NAME}-nhat-ky.txt")
        if f:
            Path(f).write_text(log_txt.get("1.0", "end"), "utf-8")
            logmsg(f"Đã lưu nhật ký: {f}")

    ttk.Button(logbar, text="Xoá nhật ký",
               command=lambda: log_txt.delete("1.0", "end")).pack(side="left")
    ttk.Button(logbar, text="Lưu ra file", command=save_log).pack(side="left", padx=4)

    def logmsg(msg):
        log_txt.insert("end", f"{msg}\n")
        log_txt.see("end")

    # ================= hành vi =================

    def run_bg(fn, busy_text):
        """Chạy tác vụ bảo trì ở luồng nền, không đóng băng giao diện."""
        nb.select(tab_log)
        status.config(text=busy_text)

        def work():
            try:
                fn()
            except Exception as e:
                ui_q.put({"kind": "log", "msg": f"LỖI: {e}"})
                ui_q.put({"kind": "log", "msg": traceback.format_exc()})
            ui_q.put({"kind": "status", "msg": "Sẵn sàng."})

        threading.Thread(target=work, daemon=True).start()

    def show_spotify_dialog():
        messagebox.showwarning(f"{APP_NAME} — Spotify không hỗ trợ được", SPOTIFY_MSG)

    def open_format_scanner():
        urls = get_urls()
        if not urls:
            messagebox.showinfo(APP_NAME, "Chưa có link nào. Dán link vào ô trên trước.")
            return
        if SPOTIFY_RE.search(urls[0]):
            show_spotify_dialog()
            return

        win = tk.Toplevel(root)
        win.title(f"Các định dạng có sẵn — {urls[0][:70]}")
        win.geometry("960x540")
        info_lbl = ttk.Label(win, text="Đang quét...", padding=8)
        info_lbl.pack(anchor="w")

        cols = ("id", "ext", "res", "fps", "vcodec", "acodec", "size", "note")
        heads = ("Mã định dạng", "Đuôi", "Độ phân giải", "FPS", "Mã hoá video",
                 "Mã hoá audio", "Dung lượng", "Ghi chú")
        tv = ttk.Treeview(win, columns=cols, show="headings")
        for c, h in zip(cols, heads):
            tv.heading(c, text=h)
            tv.column(c, width=110 if c != "note" else 190, anchor="w")
        tv.column("id", width=100)
        tv.pack(fill="both", expand=True, padx=8)

        bar = ttk.Frame(win, padding=8)
        bar.pack(fill="x")

        def use_selected():
            sel = tv.selection()
            if not sel:
                messagebox.showinfo(APP_NAME, "Chọn một dòng trước đã.", parent=win)
                return
            fid = tv.item(sel[0])["values"][0]
            V["extra_args"].set(f'--format "{fid}+bestaudio/{fid}"')
            nb.select(tab_adv)
            logmsg(f"Đã đặt định dạng thủ công: {fid}+bestaudio/{fid} "
                   f"(xem ô Tham số yt-dlp thô)")
            win.destroy()

        ttk.Button(bar, text="Dùng định dạng này", command=use_selected).pack(side="left")
        ttk.Label(bar, text="  Chọn dòng rồi bấm — DonDow sẽ ghi định dạng đó vào tab Nâng cao.",
                  style="Hint.TLabel").pack(side="left")

        def work():
            try:
                info = scan_formats(urls[0], collect())
            except Exception as e:
                win.after(0, lambda: info_lbl.config(text=f"Quét thất bại: {e}"))
                return

            rows = []
            for f in info.get("formats", []):
                size = f.get("filesize") or f.get("filesize_approx")
                rows.append((
                    f.get("format_id", "?"),
                    f.get("ext", "?"),
                    f.get("resolution") or f"{f.get('width','?')}×{f.get('height','?')}",
                    f.get("fps") or "",
                    (f.get("vcodec") or "không")[:18],
                    (f.get("acodec") or "không")[:18],
                    human_bytes(size) if size else "?",
                    (f.get("format_note") or "")[:28],
                ))

            def fill():
                title = info.get("title") or "(không có tiêu đề)"
                # Tiêu đề có thể toàn ký tự vô hình (vd Hangul Filler U+3164) — người
                # đăng cố tình. Nói rõ ra, đừng để người dùng tưởng app lỗi.
                if title.strip() and not title.strip(" ㅤ⠀​"):
                    title = f"(tiêu đề gồm {len(title)} ký tự vô hình)"
                info_lbl.config(text=f"{title}  —  {len(rows)} định dạng có sẵn")
                for row in reversed(rows):
                    tv.insert("", "end", values=row)
            win.after(0, fill)

        threading.Thread(target=work, daemon=True).start()

    def start_download():
        if dl.is_running():
            messagebox.showinfo(APP_NAME, "Đang tải rồi. Bấm Dừng nếu muốn huỷ.")
            return
        urls = get_urls()
        if not urls:
            messagebox.showinfo(APP_NAME, "Chưa có link nào. Dán link vào ô trên.")
            return

        c = collect()
        cfg.update(c)
        save_config(cfg)

        if not find_ffmpeg():
            if messagebox.askyesno(
                APP_NAME,
                "Không tìm thấy ffmpeg.\n\n"
                "Thiếu nó thì không ghép được video+audio (chất lượng cao sẽ hỏng), "
                "không chuyển được sang mp3, không gắn được ảnh bìa.\n\n"
                "Tải ffmpeg ngay bây giờ? (khoảng 90MB, chỉ một lần duy nhất)"):
                run_bg(lambda: download_ffmpeg(logmsg), "Đang tải ffmpeg...")
                return

        tree.delete(*tree.get_children())
        for u in urls:
            tree.insert("", "end", iid=u, text=u, values=("Đang chờ",))

        log_txt.delete("1.0", "end")
        logmsg(f"{APP_NAME} v{APP_VERSION} — bắt đầu {len(urls)} link")
        logmsg(f"Thư mục lưu : {c['outdir']}")
        logmsg("Kiểu        : " + (f"Audio {c['audio_codec']}" if c["mode"] == "audio"
                                   else f"Video {c['quality']}"))
        logmsg(f"Băng thông  : {'TỐI ĐA' if not c['ratelimit_kbps'] else str(c['ratelimit_kbps']) + ' KB/s'}"
               f"  |  {c['concurrency']} mảnh song song")
        logmsg(f"Tự sửa lỗi  : {'BẬT' if c['autofix'] else 'TẮT'}")

        btn_go.config(state="disabled")
        btn_stop.config(state="normal")
        pb.config(value=0)
        dl.start(urls, c)

    def pump():
        """Bơm sự kiện từ luồng tải về giao diện. Chỉ luồng chính được đụng vào tkinter."""
        try:
            while True:
                m = ui_q.get_nowait()
                k = m["kind"]
                if k == "log":
                    logmsg(m["msg"])
                elif k == "status":
                    status.config(text=m["msg"])
                elif k == "progress":
                    pb.config(value=m["pct"])
                    bits = [f"{m['pct']:.1f}%"]
                    if m["speed"]:
                        bits.append(f"{human_bytes(m['speed'])}/s")
                    if m["total"]:
                        bits.append(f"{human_bytes(m['done'])} / {human_bytes(m['total'])}")
                    if m["eta"]:
                        bits.append(f"còn {human_time(m['eta'])}")
                    if m["name"]:
                        bits.append(m["name"][:52])
                    status.config(text="   ".join(bits))
                elif k == "item":
                    if tree.exists(m["url"]):
                        tree.item(m["url"], values=(m["status"],))
                        tree.see(m["url"])
                elif k == "spotify":
                    show_spotify_dialog()
                elif k == "done":
                    btn_go.config(state="normal")
                    btn_stop.config(state="disabled")
                    pb.config(value=0)
                    if m["cancelled"]:
                        txt = f"Đã huỷ. Xong {m['ok']}, thất bại {m['fail']}."
                    else:
                        txt = f"Hoàn tất: {m['ok']} thành công, {m['fail']} thất bại."
                    status.config(text=txt)
                    logmsg("")
                    logmsg(txt)
                    if m["fail"] and not m["cancelled"]:
                        logmsg("Link thất bại: xem lý do ở trên. Thử bật Cookies ở tab Nâng cao.")
        except queue.Empty:
            pass
        root.after(120, pump)

    def on_close():
        if dl.is_running():
            if not messagebox.askyesno(APP_NAME, "Đang tải dở. Thoát thật không?"):
                return
            dl.stop()
        cfg.update(collect())
        save_config(cfg)
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.after(120, pump)

    def boot_check():
        """Kiểm tra phụ thuộc lúc khởi động, không làm nghẽn cửa sổ."""
        if not find_ffmpeg():
            logmsg("CẢNH BÁO: chưa có ffmpeg. Vào tab Nâng cao → 'Tải ffmpeg'.")
            status.config(text="Thiếu ffmpeg — vào tab Nâng cao để tải (chỉ một lần).")
        try:
            import yt_dlp
            logmsg(f"{APP_NAME} v{APP_VERSION} sẵn sàng | yt-dlp {yt_dlp.version.__version__} "
                   f"| ffmpeg {'có' if find_ffmpeg() else 'THIẾU'} "
                   f"| JS runtime {find_js_runtime() or 'không có'}")
        except ImportError:
            pass

    root.after(300, boot_check)
    root.mainloop()


# ---------------------------------------------------------------- điểm vào

def main():
    if "--diagnose" in sys.argv:
        ensure_ytdlp()
        sys.exit(0 if diagnose(print) else 1)
    if "--update" in sys.argv:
        update_ytdlp(print)
        sys.exit(0)

    if ensure_ytdlp() is None:
        msg = ("Không cài được yt-dlp — DonDow không thể chạy.\n\n"
               "Sửa bằng lệnh: pip install yt-dlp")
        try:
            import tkinter as tk
            from tkinter import messagebox
            tk.Tk().withdraw()
            messagebox.showerror(APP_NAME, msg)
        except Exception:
            print(msg)
        sys.exit(1)

    run_gui()


if __name__ == "__main__":
    main()
