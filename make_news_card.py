"""
make_news_card.py
-----------------
Continuous watcher that turns new website posts into Telegram news cards.

Flow on every poll cycle:
  1. Open https://abi-arab.com/ and walk the "جميع المقالات" block (div#tdi_78)
     from newest post downward until the checkpoint post is found.
  2. If the checkpoint has scrolled past the first page, paginate automatically
     using the WordPress REST API until it is located.
  3. Every post found between the top and the checkpoint is a new post.
  4. Process each new post oldest-first:
       • write its URL to scraped_articles.json
       • run fetch_article_data.py  →  article_data.json
       • run prepare_web.py         →  news_app/public/
       • render news-card images via Playwright
       • send images to Telegram
       • advance the checkpoint
  5. After catching up, wait 5 seconds and repeat.

Press Ctrl-C to stop.

Usage:
    python make_news_card.py
"""

import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

from scraper import get_new_articles, make_session
from telegram_sender import send_news_cards

BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
NEWS_APP_DIR = os.path.join(BASE_DIR, 'news_app')
DEV_URL      = 'http://localhost:3000'

# Persists the URL of the last post that was successfully turned into a card.
# Delete this file to reset the checkpoint and reprocess from the latest post.
LAST_POST_FILE = os.path.join(BASE_DIR, '.last_post_url')

POLL_INTERVAL = 5  # seconds between checks

SIZES = [
    ('square',   '1080x1080',  os.path.join(BASE_DIR, 'news-card-1080x1080.png')),
    ('portrait', '1080x1350',  os.path.join(BASE_DIR, 'news-card-1080x1350.png')),
]


# ── Checkpoint helpers ─────────────────────────────────────────────────────────

def load_last_post_url() -> str:
    """Return the checkpoint URL, or '' if no checkpoint exists yet."""
    if os.path.exists(LAST_POST_FILE):
        with open(LAST_POST_FILE, encoding='utf-8') as f:
            return f.read().strip()
    return ''


def save_last_post_url(url: str) -> None:
    """Persist the checkpoint URL to disk."""
    with open(LAST_POST_FILE, 'w', encoding='utf-8') as f:
        f.write(url)


# ── Data pipeline ──────────────────────────────────────────────────────────────

def run_data_pipeline() -> bool:
    """Run fetch_article_data.py then prepare_web.py. Returns True on success."""
    for script in ['fetch_article_data.py', 'prepare_web.py']:
        result = subprocess.run(
            [sys.executable, os.path.join(BASE_DIR, script)],
            cwd=BASE_DIR,
        )
        if result.returncode != 0:
            print(f"  [ERROR] {script} failed (exit code {result.returncode}).")
            return False
    return True


def process_single_article(url: str, page) -> bool:
    """
    Run the full pipeline for one article URL.
    Returns True on success; Telegram errors are logged but do not fail the call.
    """
    # Point the downstream scripts at this one article
    scraped_path = os.path.join(BASE_DIR, 'scraped_articles.json')
    with open(scraped_path, 'w', encoding='utf-8') as f:
        json.dump(
            [{"url": url, "title": "", "content": "",
              "author": "", "date": "", "images": []}],
            f, ensure_ascii=False, indent=2,
        )

    if not run_data_pipeline():
        return False

    # Read back the cleaned title for the Telegram caption
    title = ''
    try:
        with open(os.path.join(BASE_DIR, 'article_data.json'), encoding='utf-8') as f:
            data = json.load(f)
        if data:
            title = data[0].get('title', '')
            print(f"  Title : {title}")
    except Exception:
        pass

    print("  Generating cards …")
    generate_cards(page)

    print("  Sending via Telegram …")
    try:
        card_paths = [out_path for _, _, out_path in SIZES]
        send_news_cards(card_paths, caption=title)
    except Exception as exc:
        print(f"  [TELEGRAM ERROR] {exc}")

    return True


# ── Vite dev server ────────────────────────────────────────────────────────────

def start_dev_server():
    return subprocess.Popen(
        ['npm', 'run', 'dev'],
        cwd=NEWS_APP_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def wait_for_server(timeout: int = 30) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(DEV_URL, timeout=1)
            return True
        except Exception:
            time.sleep(0.5)
    return False


# ── Playwright capture ─────────────────────────────────────────────────────────

def capture_one(page, size_param: str) -> str:
    url = DEV_URL if size_param == 'square' else f'{DEV_URL}/?size={size_param}'
    page.goto(url, wait_until='networkidle')
    page.wait_for_function(
        """() => {
            const c = document.querySelector('canvas');
            if (!c) return false;
            const ctx = c.getContext('2d');
            const px  = ctx.getImageData(Math.round(c.width  * 0.54),
                                          Math.round(c.height * 0.45),
                                          1, 1).data;
            return px[3] > 0 && (px[0] + px[1] + px[2]) > 10;
        }""",
        timeout=15_000,
    )
    page.wait_for_timeout(800)
    return page.evaluate(
        "() => document.querySelector('canvas').toDataURL('image/png')"
    )


def generate_cards(page) -> None:
    for size_param, label, out_path in SIZES:
        print(f"  Rendering {label} …")
        data_url  = capture_one(page, size_param)
        img_bytes = base64.b64decode(data_url.split(',')[1])
        with open(out_path, 'wb') as f:
            f.write(img_bytes)
        print(f"  Saved → {out_path}")


# ── Main loop ──────────────────────────────────────────────────────────────────

def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("\n[ERROR] Playwright not installed. Run:")
        print("  pip install playwright && playwright install chromium\n")
        sys.exit(1)

    print("=" * 60)
    print("  News Card Watcher  (Ctrl-C to stop)")
    print("=" * 60)

    session       = make_session()
    last_post_url = load_last_post_url()

    if last_post_url:
        print(f"\n  Checkpoint : {last_post_url}")
    else:
        print("\n  No checkpoint – will start from the latest post.")

    print("\n  Starting Vite dev server …")
    server = start_dev_server()
    if not wait_for_server():
        print("[ERROR] Dev server did not start within 30 s.")
        server.terminate()
        sys.exit(1)
    print("  Dev server ready.\n")

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page    = browser.new_page()

            print(f"  Polling every {POLL_INTERVAL}s …\n")

            while True:
                ts = datetime.now().strftime('%H:%M:%S')

                # Walk div#tdi_78 (and paginate if needed) to find new articles
                new_articles = get_new_articles(session, last_post_url)

                if not new_articles:
                    print(f"[{ts}] No new posts.")
                    time.sleep(POLL_INTERVAL)
                    continue

                # new_articles is newest-first; process oldest-first
                to_process = list(reversed(new_articles))
                count = len(to_process)
                print(f"[{ts}] {count} new post(s) found.\n")

                for i, article in enumerate(to_process, 1):
                    url = article['url']
                    print(f"  [{i}/{count}] {url}")

                    success = process_single_article(url, page)

                    if success:
                        last_post_url = url
                        save_last_post_url(url)
                        print(f"  Checkpoint → {url[:80]}\n")
                    else:
                        print("  [WARN] Pipeline failed – will retry next cycle.\n")
                        break   # keep checkpoint where it is; retry next poll

                time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        print("\n\nStopped by user.")
    finally:
        try:
            browser.close()
        except Exception:
            pass
        server.terminate()
        print("Dev server stopped.")


if __name__ == '__main__':
    main()
