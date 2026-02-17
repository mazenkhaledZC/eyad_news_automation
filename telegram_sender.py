"""
telegram_sender.py
------------------
Sends the generated news-card images to a Telegram contact using YOUR
own Telegram account (via the MTProto client API – not a bot).

First-run setup
───────────────
1. Go to  https://my.telegram.org  and sign in.
2. Click "API development tools" and create an app (any name/platform).
3. Copy the  api_id  (integer) and  api_hash  (string) into the fields below.
4. Fill in YOUR_PHONE with your own number (used to log in the first time).

On the very first run the script will ask for your phone's OTP (and your
2-FA password if you have one set).  After that a  telegram_session.session
file is saved in the project folder and all future runs are fully automatic.
"""

import asyncio
import threading

from telethon import TelegramClient

# ── Fill these in once ────────────────────────────────────────────────────────
API_ID          = 31643523            # integer  – from my.telegram.org
API_HASH        = '486b0e6faa2b3c392cfe600547ca8744'            # string   – from my.telegram.org
YOUR_PHONE      = '+201274390992'            # your Telegram phone, e.g. '+201XXXXXXXXX'
# ─────────────────────────────────────────────────────────────────────────────

RECIPIENT_PHONE = '+201205349682'
SESSION_FILE    = 'telegram_session'   # .session file saved after first auth


async def _send_async(image_paths: list[str], caption: str) -> None:
    async with TelegramClient(SESSION_FILE, API_ID, API_HASH) as client:
        await client.start(phone=YOUR_PHONE)
        await client.send_file(
            RECIPIENT_PHONE,
            image_paths if len(image_paths) > 1 else image_paths[0],
            caption=caption,
        )
    print(f"  [TELEGRAM] Sent {len(image_paths)} card(s) to {RECIPIENT_PHONE}")


def send_news_cards(image_paths: list[str], caption: str = '') -> None:
    """
    Send one or more image files to RECIPIENT_PHONE.

    Runs Telethon in a dedicated thread with its own event loop so it
    doesn't conflict with Playwright's already-running event loop.
    """
    if API_ID == 0 or not API_HASH or not YOUR_PHONE:
        print("  [TELEGRAM] Credentials not configured in telegram_sender.py – skipping.")
        return

    errors: list[Exception] = []

    def _run() -> None:
        try:
            asyncio.run(_send_async(image_paths, caption))
        except Exception as exc:
            errors.append(exc)

    t = threading.Thread(target=_run)
    t.start()
    t.join()

    if errors:
        raise errors[0]
