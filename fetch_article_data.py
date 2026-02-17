"""
fetch_article_data.py
---------------------
Reads URLs from scraped_articles.json, visits each article page,
extracts the title and main featured image, cleans the title,
and saves the results to article_data.json.

Title cleaning:
  - Removes "(فيديو)" (with or without surrounding spaces)
  - Strips the site suffix " - abi-arab.com" if present
"""

import json
import re
import sys
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup

INPUT_FILE  = "scraped_articles.json"
OUTPUT_FILE = "article_data.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

TIMEOUT = 60


def make_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=3,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


# ── Helpers ──────────────────────────────────────────────────────────────────

def clean_title(raw: str) -> str:
    """Remove '(فيديو)' and the site suffix from a raw title string."""
    # Strip " - abi-arab.com" (and any variant spacing / domain suffix)
    title = re.sub(r"\s*-\s*abi-arab\.com\s*$", "", raw, flags=re.IGNORECASE)
    # Remove (فيديو) with any surrounding whitespace
    title = re.sub(r"\s*\(\s*فيديو\s*\)\s*", " ", title)
    return title.strip()


_session = make_session()


def fetch_article(url: str) -> dict | None:
    """
    Fetch a single article page and return:
      { "url", "title", "image_url" }
    Returns None on network/parse error.
    """
    try:
        resp = _session.get(url, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
    except requests.RequestException as exc:
        print(f"  [ERROR] Could not fetch {url}: {exc}")
        return None

    soup = BeautifulSoup(resp.content, "html.parser")

    # ── Title ────────────────────────────────────────────────────────────────
    title = ""

    # 1. Prefer og:title (most complete, always present on this site)
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        title = clean_title(og_title["content"])

    # 2. Fallback: first <h1> on the page
    if not title:
        h1 = soup.find("h1")
        if h1:
            title = clean_title(h1.get_text(strip=True))

    # ── Main image ───────────────────────────────────────────────────────────
    image_url = ""

    # 1. og:image – always the featured / hero image
    og_image = soup.find("meta", property="og:image")
    if og_image and og_image.get("content"):
        image_url = og_image["content"].strip()

    # 2. Fallback: featured-image div
    if not image_url:
        feat_div = soup.find(
            "div", class_=lambda c: c and "featured-image" in c
        )
        if feat_div:
            img = feat_div.find("img")
            if img:
                image_url = img.get("data-src") or img.get("src") or ""

    # 3. Last resort: first <img> inside the article body
    if not image_url:
        body = soup.find("div", class_=lambda c: c and "entry-content" in c)
        if body:
            img = body.find("img")
            if img:
                image_url = img.get("data-src") or img.get("src") or ""

    return {"url": url, "title": title, "image_url": image_url}


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    # Load scraped_articles.json
    try:
        with open(INPUT_FILE, encoding="utf-8") as f:
            articles = json.load(f)
    except FileNotFoundError:
        print(f"[ERROR] {INPUT_FILE} not found. Run scraper.py first.")
        sys.exit(1)
    except json.JSONDecodeError as exc:
        print(f"[ERROR] Could not parse {INPUT_FILE}: {exc}")
        sys.exit(1)

    if not articles:
        print("[WARN] No articles found in input file.")
        sys.exit(0)

    print(f"Found {len(articles)} article(s) in {INPUT_FILE}")
    print("=" * 60)

    results = []
    for i, article in enumerate(articles, 1):
        url = article.get("url", "").strip()
        if not url:
            print(f"[{i}/{len(articles)}] Skipping entry with no URL")
            continue

        print(f"[{i}/{len(articles)}] {url}")
        data = fetch_article(url)
        if data:
            print(f"  title : {data['title']}")
            print(f"  image : {data['image_url']}")
            results.append(data)
        else:
            print("  Skipped (error).")

        # Polite delay between requests
        if i < len(articles):
            time.sleep(1)

    # Save results
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print(f"Done. {len(results)} article(s) saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
