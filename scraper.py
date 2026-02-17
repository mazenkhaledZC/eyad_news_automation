import html as _html
import json
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup

# Main page – new posts appear inside div#tdi_78
MAIN_URL      = "https://abi-arab.com/"
BLOCK_ID      = "tdi_78"
REST_API_URL  = "https://abi-arab.com/wp-json/wp/v2/posts"
POSTS_PER_PAGE = 9   # matches the block's "limit" setting

CHECKPOINT_FILE = "scraped_articles.json"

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

TIMEOUT = 60  # seconds per attempt


def make_session() -> requests.Session:
    """Return a requests session with automatic retry on transient failures."""
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=3,          # waits 3, 6, 12 s between retries
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def load_checkpoint() -> str:
    """Return the URL of the last known (most recent) article, or '' if none saved."""
    try:
        with open(CHECKPOINT_FILE, encoding="utf-8") as f:
            data = json.load(f)
        if data and isinstance(data, list):
            return data[0].get("url", "").strip()
    except (FileNotFoundError, json.JSONDecodeError, IndexError, KeyError):
        pass
    return ""


def scrape_tdi_78(session: requests.Session) -> list[dict]:
    """
    Fetch the main page, find div#tdi_78, and return all posts on it
    as a list of {"url", "title"} dicts (newest first).
    """
    print(f"Fetching main page: {MAIN_URL}")
    try:
        response = session.get(MAIN_URL, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")
    except Exception as exc:
        print(f"Error fetching main page: {exc}")
        return []

    block = soup.find(id=BLOCK_ID)
    if not block:
        print(f"Could not find div#{BLOCK_ID} on the page.")
        return []

    posts = block.find_all("div", class_=lambda c: c and "td_module_wrap" in c)
    print(f"Found {len(posts)} posts in #{BLOCK_ID}")

    articles = []
    for post in posts:
        title_tag = post.find("h3", class_=lambda c: c and "entry-title" in c)
        if not title_tag:
            continue
        a = title_tag.find("a", href=True)
        if not a:
            continue
        articles.append({
            "url":   a["href"].strip(),
            "title": a.get_text(strip=True),
        })

    return articles


def paginate_via_rest_api(
    session: requests.Session,
    checkpoint: str,
    start_page: int = 2,
) -> list[dict]:
    """
    When the checkpoint was not found in the first HTML page, continue
    searching using the WordPress REST API (newest-first, same order).
    Returns all articles found before the checkpoint.
    """
    print(f"Checkpoint not on first page – paginating via REST API (from page {start_page})…")
    articles: list[dict] = []
    page = start_page

    while True:
        params = {
            "per_page": POSTS_PER_PAGE,
            "page":     page,
            "_fields":  "link,title",
        }
        try:
            r = session.get(REST_API_URL, params=params, headers=HEADERS, timeout=TIMEOUT)
            if r.status_code == 400:   # WP returns 400 when page > max_num_pages
                print("No more REST API pages – checkpoint not found.")
                break
            r.raise_for_status()
            posts = r.json()
        except Exception as exc:
            print(f"Error fetching REST API page {page}: {exc}")
            break

        if not posts:
            print("Empty REST API response – stopping pagination.")
            break

        print(f"  REST API page {page}: {len(posts)} posts")
        checkpoint_found = False

        for post in posts:
            href  = post["link"].strip()
            # The REST API returns HTML-encoded titles – decode entities
            raw_title = post["title"]["rendered"]
            title = _html.unescape(raw_title).strip()

            if checkpoint and href == checkpoint:
                print(f"  Checkpoint reached on REST API page {page}: {href}")
                checkpoint_found = True
                break

            articles.append({"url": href, "title": title})

        if checkpoint_found:
            break

        page += 1

    return articles


def get_new_articles(session: requests.Session, checkpoint: str) -> list[dict]:
    """
    Collect every article published after the checkpoint URL.
    Strategy:
      1. Scrape div#tdi_78 on the main page (first ~9 posts).
      2. If checkpoint found there, return those newer posts.
      3. Otherwise, continue paginating via the WP REST API.
    If no checkpoint exists, return only the single latest post.
    """
    # ── Step 1: scrape the first page ────────────────────────────────────────
    html_posts = scrape_tdi_78(session)
    if not html_posts:
        return []

    # No checkpoint: just return the latest article
    if not checkpoint:
        return html_posts[:1]

    new_articles: list[dict] = []
    checkpoint_found = False

    for art in html_posts:
        if art["url"] == checkpoint:
            print(f"Checkpoint reached in #{BLOCK_ID}: {art['url']}")
            checkpoint_found = True
            break
        new_articles.append(art)

    # ── Step 2: paginate if checkpoint wasn't on the first page ───────────────
    if not checkpoint_found:
        more = paginate_via_rest_api(session, checkpoint, start_page=2)
        new_articles.extend(more)

    return new_articles


def main() -> None:
    print("Starting web scraping…")
    print("=" * 60)

    checkpoint = load_checkpoint()
    if checkpoint:
        print(f"Checkpoint URL : {checkpoint}")
    else:
        print("No checkpoint found – will collect the latest article only.")

    session      = make_session()
    new_articles = get_new_articles(session, checkpoint)

    if not new_articles:
        print("No new articles found since the last checkpoint.")
        return

    print(f"\nNew article(s) found: {len(new_articles)}")
    for art in new_articles:
        print(f"  • {art['title']}")
        print(f"    {art['url']}")

    output = [
        {
            "url":     art["url"],
            "title":   art.get("title", ""),
            "content": "",
            "author":  "",
            "date":    "",
            "images":  [],
        }
        for art in new_articles
    ]

    with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\nSaved {len(output)} article(s) to {CHECKPOINT_FILE}")
    print("=" * 60)


if __name__ == "__main__":
    main()
