import os
import re
import urllib.request
import urllib.parse
import json

BOT_TOKEN = os.environ["BOT_TOKEN"]
SOURCE_CHANNEL = os.environ["SOURCE_CHANNEL"].lstrip("@")
TARGET_CHANNEL = os.environ["TARGET_CHANNEL"]
FOOTER = os.environ.get("FOOTER", "")
BLOCK_WORDS = [w.strip().lower() for w in os.environ.get("BLOCK_WORDS", "").split(",") if w.strip()]
REPLACE_OLD = os.environ.get("REPLACE_OLD", "")
REPLACE_NEW = os.environ.get("REPLACE_NEW", "")

STATE_FILE = "last_post_id.txt"

def load_last_id():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return int(f.read().strip() or "0")
    return 0

def save_last_id(post_id):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        f.write(str(post_id))

def clean_text(text):
    if REPLACE_OLD:
        text = text.replace(REPLACE_OLD, REPLACE_NEW)
    text = re.sub(r"https?://t\.me/\S+", "", text)
    text = re.sub(r"@\w+", "", text).strip()
    if FOOTER:
        text = f"{text}\n\n{FOOTER}".strip()
    return text

def fetch_public_posts():
    url = f"https://t.me/s/{SOURCE_CHANNEL}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

    blocks = re.findall(
        r'data-post="' + re.escape(SOURCE_CHANNEL) + r'/(\d+)".*?class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
        html,
        flags=re.S,
    )
    parsed = []
    for pid_str, raw_html in blocks:
        pid = int(pid_str)
        text = re.sub(r"<br\s*/?>", "\n", raw_html)
        text = re.sub(r"<[^>]+>", "", text)
        text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').strip()
        if text:
            parsed.append((pid, text))
    parsed.sort(key=lambda x: x[0])
    return parsed

def send_telegram_message(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": TARGET_CHANNEL,
        "text": text,
        "disable_web_page_preview": "true",
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def main():
    last_id = load_last_id()
    posts = fetch_public_posts()
    new_posts = [p for p in posts if p[0] > last_id]

    if not new_posts:
        print("No new posts.")
        return

    if last_id == 0:
        save_last_id(new_posts[-1][0])
        print(f"Initialized at post {new_posts[-1][0]}")
        return

    for pid, text in new_posts[-3:]:
        lower_text = text.lower()
        if any(word in lower_text for word in BLOCK_WORDS):
            print(f"Skipped post {pid} (blacklist)")
            save_last_id(pid)
            continue

        cleaned = clean_text(text)
        if cleaned:
            res = send_telegram_message(cleaned)
            print(f"Posted {pid}: {res.get('ok')}")
        save_last_id(pid)

if __name__ == "__main__":
    main()
    
