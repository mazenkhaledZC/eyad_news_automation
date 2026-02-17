"""
prepare_web.py
--------------
Reads article_data.json, downloads the article image to news_app/public/,
and writes article_data.json there so the web app can auto-load them.
"""

import json
import os
import urllib.request
import urllib.parse

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
DATA_FILE  = os.path.join(BASE_DIR, 'article_data.json')
PUBLIC_DIR = os.path.join(BASE_DIR, 'news_app', 'public')

HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/120.0.0.0 Safari/537.36'
    )
}


def main():
    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        articles = json.load(f)

    if not articles:
        print("[WARN] No articles found in article_data.json – skipping.")
        return

    article   = articles[0]
    image_url = article['image_url']
    title     = article['title']

    # ── Download the image ────────────────────────────────────────────────────
    image_dest = os.path.join(PUBLIC_DIR, 'article_image.jpg')
    print(f"  Downloading image: {image_url}")

    # Encode non-ASCII characters in the URL path (e.g. Arabic filenames)
    parsed    = urllib.parse.urlsplit(image_url)
    safe_path = urllib.parse.quote(parsed.path, safe='/')
    safe_url  = urllib.parse.urlunsplit(parsed._replace(path=safe_path))

    req = urllib.request.Request(safe_url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp, \
         open(image_dest, 'wb') as out:
        out.write(resp.read())
    print(f"  Saved image  → {image_dest}")

    # ── Write article_data.json to public dir ─────────────────────────────────
    # Use the local path so the browser never needs external CORS access.
    public_data = [{'title': title, 'image_url': '/article_image.jpg'}]
    data_dest   = os.path.join(PUBLIC_DIR, 'article_data.json')
    with open(data_dest, 'w', encoding='utf-8') as f:
        json.dump(public_data, f, ensure_ascii=False, indent=2)
    print(f"  Saved data   → {data_dest}")


if __name__ == '__main__':
    main()
