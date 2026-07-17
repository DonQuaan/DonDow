#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build DonDow.py thành MỘT file .exe duy nhất.

    python build.py                  # kèm ffmpeg  → ~98MB, chạy offline ngay
    python build.py --no-ffmpeg      # không kèm   → ~28MB, app tự tải ffmpeg lần đầu
    python build.py --upx            # nén bằng UPX nếu máy có

Kết quả: dist/DonDow.exe
"""

import shutil
import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

sys.path.insert(0, str(Path(__file__).parent))
from DonDow import APP_NAME, APP_VERSION, BIN_DIR, EXE_SUFFIX, find_ffmpeg  # noqa: E402

HERE = Path(__file__).resolve().parent


def need(pkg, imp=None):
    try:
        __import__(imp or pkg)
        return True
    except ImportError:
        print(f"Đang cài {pkg}...")
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", pkg])
        return r.returncode == 0


def main():
    bundle_ffmpeg = "--no-ffmpeg" not in sys.argv
    use_upx = "--upx" in sys.argv

    if not need("pyinstaller", "PyInstaller"):
        sys.exit("Không cài được PyInstaller.")
    if not need("yt-dlp", "yt_dlp"):
        sys.exit("Không cài được yt-dlp.")

    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--onefile",
        "--windowed",                      # không hiện cửa sổ console đen
        "--name", APP_NAME,
        # yt-dlp nạp trình trích xuất bằng lazy import → PyInstaller không tự thấy
        "--collect-all", "yt_dlp",
        "--exclude-module", "PyQt5",
        "--exclude-module", "PyQt6",
        "--exclude-module", "PySide6",
        "--exclude-module", "matplotlib",
        "--exclude-module", "numpy",
        "--exclude-module", "pandas",
        "--exclude-module", "test",
    ]

    icon = HERE / "icon.ico"
    if icon.exists():
        args += ["--icon", str(icon)]

    if bundle_ffmpeg:
        ff = find_ffmpeg()
        if not ff:
            print("Chưa có ffmpeg để đóng gói. Đang tải về...")
            from DonDow import download_ffmpeg
            if not download_ffmpeg():
                sys.exit("Tải ffmpeg thất bại. Dùng --no-ffmpeg để build bản nhẹ.")
            ff = find_ffmpeg()
        total = 0
        for exe in (f"ffmpeg{EXE_SUFFIX}", f"ffprobe{EXE_SUFFIX}"):
            p = ff / exe
            if p.exists():
                args += ["--add-binary", f"{p}{';' if sys.platform == 'win32' else ':'}."]
                total += p.stat().st_size
                print(f"  đóng gói: {p.name} ({p.stat().st_size/1024**2:.0f} MB)")
        print(f"  → ffmpeg tổng {total/1024**2:.0f} MB trước khi nén")
    else:
        print("  bỏ qua ffmpeg (app sẽ tự tải lần đầu chạy)")

    args += ["--upx-dir", shutil.which("upx") or ""] if use_upx and shutil.which("upx") else ["--noupx"]
    args.append(str(HERE / "DonDow.py"))

    print(f"\nĐang build {APP_NAME} v{APP_VERSION}...\n")
    r = subprocess.run(args, cwd=HERE)
    if r.returncode != 0:
        sys.exit("Build thất bại — xem nhật ký PyInstaller ở trên.")

    out = HERE / "dist" / f"{APP_NAME}{EXE_SUFFIX}"
    if not out.exists():
        sys.exit(f"Build xong nhưng không thấy {out}")

    print("\n" + "=" * 58)
    print(f"XONG: {out}")
    print(f"Kích thước: {out.stat().st_size/1024**2:.1f} MB")
    print(f"ffmpeg kèm theo: {'CÓ' if bundle_ffmpeg else 'KHÔNG'}")
    print("=" * 58)
    print("Bấm đúp vào file .exe là app mở lên. Không cần cài Python.")


if __name__ == "__main__":
    main()
