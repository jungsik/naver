import os, re, sqlite3, hashlib, html, logging, json
from datetime import datetime, timezone
from urllib.parse import quote_plus
import feedparser
import requests

DB = os.getenv("DB_PATH", "data/points.db")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
NAVER_CLIENT_ID = os.getenv("NAVER_CLIENT_ID", "")
NAVER_CLIENT_SECRET = os.getenv("NAVER_CLIENT_SECRET", "")

SEARCH_TERMS = [
    "네이버페이 포인트 출석체크",
    "네이버페이 포인트 적립 이벤트",
    "네이버페이 무료 포인트 이벤트",
    "네이버페이 쇼핑 추가 적립",
    "Npay 포인트 이벤트",
]
KEYWORDS = {
    "출석체크": ["출석", "출석체크", "매일 출석"],
    "이벤트": ["이벤트", "포인트 지급", "무료 포인트", "응모", "미션"],
    "쇼핑": ["쇼핑", "구매 적립", "추가 적립", "적립률", "네이버플러스"],
}
BLOCK = ["불법", "우회", "매크로", "계정 대여", "작업장", "부정 적립"]

def connect():
    os.makedirs(os.path.dirname(DB) or ".", exist_ok=True)
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS items(
        fingerprint TEXT PRIMARY KEY, title TEXT, url TEXT, category TEXT,
        source TEXT, published TEXT, first_seen TEXT, notified INTEGER DEFAULT 0
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS manual_points(
        id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, points INTEGER,
        note TEXT, created_at TEXT
    )""")
    return con

def classify(text):
    t = text.lower()
    if any(x in t for x in BLOCK):
        return None
    for category, words in KEYWORDS.items():
        if any(w.lower() in t for w in words):
            return category
    return None

def google_news_rss(term):
    return "https://news.google.com/rss/search?q=" + quote_plus(term + " when:30d") + "&hl=ko&gl=KR&ceid=KR:ko"

def collect_google_news():
    found = []
    for term in SEARCH_TERMS:
        url = google_news_rss(term)
        try:
            response = requests.get(url, timeout=20, headers={"User-Agent": "NpayPointHunter/1.0"})
            response.raise_for_status()
            feed = feedparser.parse(response.content)
        except requests.RequestException as e:
            logging.warning("Google News RSS failed for %s: %s", term, e)
            continue
        for entry in feed.entries[:30]:
            title = html.unescape(getattr(entry, "title", "")).strip()
            link = getattr(entry, "link", "")
            summary = re.sub("<[^>]+>", " ", getattr(entry, "summary", ""))
            category = classify(title + " " + summary)
            if title and link and category:
                found.append({
                    "title": title, "url": link, "summary": re.sub(r"\s+", " ", summary)[:500],
                    "category": category, "source": "Google 뉴스 RSS",
                    "published": getattr(entry, "published", "")
                })
    return found

def collect_naver_search():
    # 선택 기능: 네이버 검색 API 키가 있을 때만 사용합니다.
    if not (NAVER_CLIENT_ID and NAVER_CLIENT_SECRET):
        return []
    headers = {
        "X-Naver-Client-Id": NAVER_CLIENT_ID,
        "X-Naver-Client-Secret": NAVER_CLIENT_SECRET,
    }
    found = []
    for term in SEARCH_TERMS:
        try:
            r = requests.get(
                "https://openapi.naver.com/v1/search/news.json",
                headers=headers, params={"query": term, "display": 30, "sort": "date"},
                timeout=20
            )
            r.raise_for_status()
            for item in r.json().get("items", []):
                title = re.sub("<[^>]+>", "", html.unescape(item.get("title", "")))
                desc = re.sub("<[^>]+>", "", html.unescape(item.get("description", "")))
                url = item.get("originallink") or item.get("link", "")
                category = classify(title + " " + desc)
                if title and url and category:
                    found.append({"title": title, "url": url, "summary": desc[:500],
                                  "category": category, "source": "네이버 뉴스 검색",
                                  "published": item.get("pubDate", "")})
        except Exception as e:
            logging.warning("Naver search failed for %s: %s", term, e)
    return found

def fingerprint(item):
    return hashlib.sha256((item["url"] or item["title"]).encode("utf-8")).hexdigest()

def save_new(items):
    con = connect()
    fresh = []
    now = datetime.now(timezone.utc).isoformat()
    for item in items:
        fp = fingerprint(item)
        cur = con.execute(
            "INSERT OR IGNORE INTO items(fingerprint,title,url,category,source,published,first_seen) VALUES(?,?,?,?,?,?,?)",
            (fp, item["title"], item["url"], item["category"], item["source"], item["published"], now)
        )
        if cur.rowcount:
            fresh.append(item)
    con.commit()
    con.close()
    return fresh

def telegram_send(message):
    if not BOT_TOKEN or not CHAT_ID:
        logging.info("Telegram secrets missing; output follows:\n%s", message)
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    chunks, current = [], ""
    for line in message.splitlines():
        if len(current) + len(line) + 1 > 3800:
            chunks.append(current); current = ""
        current += line + "\n"
    if current.strip():
        chunks.append(current)
    for chunk in chunks:
        r = requests.post(url, json={
            "chat_id": CHAT_ID, "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }, timeout=20)
        r.raise_for_status()

def build_message(items):
    today = datetime.now().strftime("%Y-%m-%d")
    lines = [f"🟢 <b>Npay 포인트 헌터 | {today}</b>",
             f"새로 발견한 정보: <b>{len(items)}건</b>",
             "※ 검색 결과이며 실제 적립 가능 여부는 원문 조건을 확인하세요."]
    if not items:
        lines += ["", "오늘 새로 발견된 항목이 없습니다."]
    for item in items[:25]:
        lines += ["", f"▪️ <b>[{html.escape(item['category'])}] {html.escape(item['title'])}</b>",
                  f"출처: {html.escape(item['source'])}"]
        if item["summary"]:
            lines.append(html.escape(item["summary"][:260]))
        lines.append(item["url"])
    lines += ["", "⚠️ 자동 구매·자동 응모는 하지 않습니다. 공식 페이지에서 조건과 대상 여부를 확인하세요."]
    return "\n".join(lines)

def report_summary():
    con = connect()
    rows = con.execute("""SELECT category, COUNT(*) FROM items
                          WHERE substr(first_seen, 1, 10) >= date('now','-30 days')
                          GROUP BY category""").fetchall()
    points = con.execute("""SELECT COALESCE(SUM(points),0) FROM manual_points
                            WHERE date >= date('now','-30 days')""").fetchone()[0]
    con.close()
    cats = "\n".join([f"• {c}: {n}건" for c, n in rows]) or "• 신규 항목 없음"
    return f"📊 최근 30일 탐색 요약\n{cats}\n\n직접 기록한 적립 포인트: {points:,}P"

def export_dashboard():
    """최근 90일 수집 항목을 GitHub Pages 대시보드용 JSON으로 내보냅니다."""
    os.makedirs("site", exist_ok=True)
    con = connect()
    rows = con.execute("""SELECT title, url, category, source, published, first_seen
                          FROM items
                          WHERE substr(first_seen, 1, 10) >= date('now','-90 days')
                          ORDER BY first_seen DESC LIMIT 500""").fetchall()
    con.close()
    items = [{"title": r[0], "url": r[1], "category": r[2], "source": r[3],
              "published": r[4], "first_seen": r[5]} for r in rows]
    payload = {"updated_at": datetime.now(timezone.utc).isoformat(),
               "count": len(items), "items": items}
    with open("site/data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

def main():
    logging.basicConfig(level=logging.INFO)
    items = collect_google_news() + collect_naver_search()
    fresh = save_new(items)
    export_dashboard()
    telegram_send(build_message(fresh))
    telegram_send(report_summary())
    logging.info("collected=%d new=%d", len(items), len(fresh))

if __name__ == "__main__":
    main()
