import os
import requests
import feedparser
import yfinance as yf
from datetime import datetime, timezone, timedelta

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# ── Flux RSS ──────────────────────────────────────────────────────────────────

ECO_FEEDS = [
    ("Reuters Biz",  "https://feeds.reuters.com/reuters/businessNews"),
    ("BBC Business", "http://feeds.bbci.co.uk/news/business/rss.xml"),
    ("CNBC Economy", "https://www.cnbc.com/id/20910258/device/rss/rss.html"),
    ("Les Echos",    "https://www.lesechos.fr/rss/rss_une.xml"),
    ("Le Monde Eco", "https://www.lemonde.fr/economie/rss_full.xml"),
]

CRYPTO_FEEDS = [
    ("CoinDesk",      "https://www.coindesk.com/arc/outboundfeeds/rss/"),
    ("CoinTelegraph", "https://cointelegraph.com/rss"),
]

GEO_FEEDS = [
    ("Reuters World", "https://feeds.reuters.com/Reuters/worldNews"),
    ("Al Jazeera",    "https://www.aljazeera.com/xml/rss/all.xml"),
]

VC_FEEDS = [
    ("TechCrunch",  "https://techcrunch.com/feed/"),
    ("VentureBeat", "https://venturebeat.com/feed/"),
]

CLIMATE_FEEDS = [
    ("Guardian Env.", "https://www.theguardian.com/environment/rss"),
]

AI_FEEDS = [
    ("OpenAI",          "https://openai.com/blog/rss.xml"),
    ("Anthropic",       "https://www.anthropic.com/rss.xml"),
    ("Google DeepMind", "https://deepmind.google/blog/rss/"),
    ("Meta AI",         "https://ai.meta.com/blog/feed/"),
    ("Mistral",         "https://mistral.ai/fr/news/rss/"),
]

EARNINGS_WATCHLIST = ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "NVDA", "JPM"]

# ── Helpers ───────────────────────────────────────────────────────────────────

def fetch_news(feeds, max_per_source=2, days_back=1):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days_back)
    items = []
    for source, url in feeds:
        try:
            feed = feedparser.parse(url)
            count = 0
            for entry in feed.entries:
                if count >= max_per_source:
                    break
                published = None
                if hasattr(entry, "published_parsed") and entry.published_parsed:
                    published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                if published and published < cutoff:
                    continue
                title = entry.get("title", "Sans titre").strip()
                link  = entry.get("link", "")
                items.append(f'  • <a href="{link}">{title}</a> <i>({source})</i>')
                count += 1
        except Exception as e:
            items.append(f"  • {source}: erreur ({e})")
    return "\n".join(items) if items else "  Aucune actu récente."


def fetch_fear_greed():
    try:
        url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
        r = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        data = r.json()
        score  = round(data["fear_and_greed"]["score"])
        rating = data["fear_and_greed"]["rating"]
        if score <= 25:
            emoji = "😱"
        elif score <= 45:
            emoji = "😨"
        elif score <= 55:
            emoji = "😐"
        elif score <= 75:
            emoji = "😊"
        else:
            emoji = "🤑"
        return f"  {emoji} Fear &amp; Greed : <b>{score}/100</b> — {rating}"
    except Exception as e:
        return f"  Fear &amp; Greed : indisponible ({e})"


def fetch_vix_btc():
    lines = []
    try:
        vix = yf.Ticker("^VIX").history(period="1d")
        if not vix.empty:
            v = vix["Close"].iloc[-1]
            emoji = "🔴" if v > 25 else "🟡" if v > 15 else "🟢"
            mood  = "marchés nerveux" if v > 25 else "calme" if v < 15 else "modéré"
            lines.append(f"  {emoji} VIX : <b>{v:.1f}</b> ({mood})")
    except Exception as e:
        lines.append(f"  VIX : indisponible ({e})")

    try:
        btc = yf.Ticker("BTC-USD").history(period="2d")
        if len(btc) >= 2:
            price = btc["Close"].iloc[-1]
            prev  = btc["Close"].iloc[-2]
            chg   = (price - prev) / prev * 100
            arrow = "▲" if chg >= 0 else "▼"
            lines.append(f"  {arrow} Bitcoin : <b>${price:,.0f}</b>  ({chg:+.2f}% 24h)")
    except Exception as e:
        lines.append(f"  Bitcoin : indisponible ({e})")

    return "\n".join(lines)


def fetch_eco_calendar():
    """Événements macro haute importance cette semaine (ForexFactory)."""
    try:
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
        r = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        events = r.json()
        now      = datetime.now(timezone.utc)
        end_week = now + timedelta(days=7)
        lines = []

        for ev in events:
            if ev.get("impact") != "High":
                continue
            if ev.get("country") not in ("USD", "EUR"):
                continue
            # Parse date robustly
            raw = ev.get("date", "")
            ev_date = None
            for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%m-%d-%YT%H:%M:%S%z"):
                try:
                    ev_date = datetime.strptime(raw, fmt)
                    if ev_date.tzinfo is None:
                        ev_date = ev_date.replace(tzinfo=timezone.utc)
                    break
                except ValueError:
                    continue
            if ev_date is None or not (now <= ev_date <= end_week):
                continue

            flag     = "🇺🇸" if ev.get("country") == "USD" else "🇪🇺"
            date_str = ev_date.strftime("%a %d %b %H:%Mh UTC")
            title    = ev.get("title", "")
            prev     = ev.get("previous", "")
            forecast = ev.get("forecast", "")
            detail   = ""
            if prev:
                detail += f" · préc: {prev}"
            if forecast:
                detail += f" / prev: {forecast}"
            lines.append(f"  {flag} {date_str} · <b>{title}</b>{detail}")

        return "\n".join(lines) if lines else "  Aucun événement macro majeur cette semaine."
    except Exception as e:
        return f"  Calendrier indisponible ({e})"


def fetch_earnings():
    today    = datetime.now(timezone.utc).date()
    end_week = today + timedelta(days=7)
    results  = []

    for symbol in EARNINGS_WATCHLIST:
        try:
            cal = yf.Ticker(symbol).calendar
            if cal is None:
                continue
            # yfinance returns dict or DataFrame depending on version
            if hasattr(cal, "to_dict"):
                cal = cal.to_dict()
            ed = cal.get("Earnings Date") or cal.get("earningsDate")
            if ed is None:
                continue
            # Can be list or single value
            if hasattr(ed, "__iter__") and not isinstance(ed, str):
                ed = list(ed)[0]
            if hasattr(ed, "date"):
                ed = ed.date()
            elif isinstance(ed, str):
                ed = datetime.strptime(ed[:10], "%Y-%m-%d").date()
            if today <= ed <= end_week:
                results.append(f"  • {symbol} — {ed.strftime('%A %d %b')}")
        except Exception:
            continue

    return "\n".join(results) if results else "  Aucun earnings majeur cette semaine."


def send_telegram(message: str):
    """Envoie le message, découpe automatiquement si > 4096 caractères."""
    max_len = 4000
    url_api = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"

    chunks = []
    while len(message) > max_len:
        split_at = message.rfind("\n", 0, max_len)
        if split_at == -1:
            split_at = max_len
        chunks.append(message[:split_at])
        message = message[split_at:].lstrip("\n")
    chunks.append(message)

    for chunk in chunks:
        payload = {
            "chat_id": CHAT_ID,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        r = requests.post(url_api, json=payload, timeout=15)
        r.raise_for_status()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    today = datetime.utcnow().strftime("%A %d %B %Y")

    fear_greed   = fetch_fear_greed()
    vix_btc      = fetch_vix_btc()
    calendar     = fetch_eco_calendar()
    earnings     = fetch_earnings()
    eco_news     = fetch_news(ECO_FEEDS,     max_per_source=2, days_back=1)
    crypto_news  = fetch_news(CRYPTO_FEEDS,  max_per_source=2, days_back=1)
    geo_news     = fetch_news(GEO_FEEDS,     max_per_source=2, days_back=1)
    vc_news      = fetch_news(VC_FEEDS,      max_per_source=2, days_back=1)
    climate_news = fetch_news(CLIMATE_FEEDS, max_per_source=2, days_back=2)
    ai_news      = fetch_news(AI_FEEDS,      max_per_source=2, days_back=7)

    message = (
        f"<b>🌍 Briefing — {today} (UTC)</b>\n\n"

        f"<b>📊 Marchés</b>\n"
        f"{fear_greed}\n"
        f"{vix_btc}\n\n"

        f"<b>📅 Calendrier macro (7 jours)</b>\n{calendar}\n\n"

        f"<b>📣 Earnings à venir</b>\n{earnings}\n\n"

        f"<b>📰 Économie &amp; Macro</b>\n{eco_news}\n\n"

        f"<b>₿ Crypto</b>\n{crypto_news}\n\n"

        f"<b>🌐 Géopolitique</b>\n{geo_news}\n\n"

        f"<b>🚀 Startups &amp; VC</b>\n{vc_news}\n\n"

        f"<b>🌱 Climat &amp; Énergie</b>\n{climate_news}\n\n"

        f"<b>🤖 IA</b>\n{ai_news}\n\n"

        f"<i>Reuters · BBC · CNBC · Les Echos · Le Monde · CoinDesk · CoinTelegraph "
        f"· Al Jazeera · TechCrunch · VentureBeat · Guardian · blogs IA officiels</i>"
    )

    send_telegram(message)
    print("Briefing envoyé avec succès.")


if __name__ == "__main__":
    main()
