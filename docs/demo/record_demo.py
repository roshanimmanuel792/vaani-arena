"""Record ≤60s dashboard walkthrough for M4. Requires dashboard on BASE_URL."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3456"
OUT_DIR = Path(__file__).resolve().parent
RAW = OUT_DIR / "raw"
FINAL = OUT_DIR / "vaani-arena-m4-demo.webm"

RUN = "20261204-024138-6b8d"
CALL = "g01_tanglish_investor-00"
BASELINE = "20261118-145304-fdf4"
# Prefer a call that has audio; fall back to transcript-only if the wav stalls the server.
AUDIO_RUN = "20261204-233555-6c96"


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for p in RAW.glob("*"):
        p.unlink()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(RAW),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()
        page.set_default_navigation_timeout(60_000)

        def go(url: str, dwell_ms: int) -> None:
            page.goto(url, wait_until="commit")
            page.wait_for_selector("main", timeout=20_000)
            page.wait_for_timeout(dwell_ms)

        go(f"{BASE}/", 1800)
        go(f"{BASE}/runs/{RUN}", 2200)
        # transcript-only first (reliable); then audio call if reachable
        go(f"{BASE}/runs/{RUN}/calls/{CALL}", 2500)
        try:
            go(f"{BASE}/runs/{AUDIO_RUN}/calls/{CALL}", 2000)
        except Exception as e:  # noqa: BLE001 - demo must finish even if wav page is slow
            print(f"skip audio call page: {e}", file=sys.stderr)
        go(f"{BASE}/repair/{BASELINE}", 2500)
        go(f"{BASE}/", 1000)
        context.close()
        browser.close()

    videos = list(RAW.glob("*.webm"))
    if not videos:
        raise SystemExit("no video recorded")
    src = videos[0]
    # Cap at 60s; quiet re-encode for a small demo artifact.
    ffmpeg = "ffmpeg"
    cmd = [
        ffmpeg, "-y", "-i", str(src), "-t", "60",
        "-c:v", "libvpx-vp9", "-b:v", "1M", "-an", str(FINAL),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True)
    except FileNotFoundError:
        FINAL.write_bytes(src.read_bytes())
    except subprocess.CalledProcessError as e:
        print(e.stderr.decode(errors="replace"), file=sys.stderr)
        FINAL.write_bytes(src.read_bytes())
    print(f"wrote {FINAL} ({FINAL.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
