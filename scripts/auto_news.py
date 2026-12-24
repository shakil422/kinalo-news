#!/usr/bin/env python3
"""Kinalo News auto-news collector (stdlib only).

Fetches headlines + short summaries from reliable RSS feeds and writes
auto.html (Bengali) and en/auto.html (English). Headline + feed summary
+ source name + link to the original story only; full text is never copied.
This runs on GitHub Actions free minutes - no Muse tokens needed.
"""
import html
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DHAKA = timezone(timedelta(hours=6))
MAX_ITEMS = 30
PER_FEED = 12

FEEDS_BN = [
    ("বিবিসি বাংলা", "https://feeds.bbci.co.uk/bengali/rss.xml"),
    ("প্রথম আলো", "https://www.prothomalo.com/feed"),
]
FEEDS_EN = [
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("The Daily Star", "https://www.thedailystar.net/frontpage/rss.xml"),
]

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
BN_MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
             "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]


def bn_num(n):
    return str(n).translate(BN_DIGITS)


def clean(text, limit=280):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "…"
    return text


def parse_date(raw):
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw.strip())
    except Exception:
        try:
            dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except Exception:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def fetch_feed(source, url):
    items = []
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0 KinaloNewsAuto/1.0"})
        data = urllib.request.urlopen(req, timeout=25).read()
        root = ET.fromstring(data)
    except Exception as e:
        print(f"WARN feed failed {source}: {e}")
        return items
    for node in root.iter("item"):
        def text(tag):
            el = node.find(tag)
            return el.text.strip() if el is not None and el.text else ""
        title = clean(text("title"), 220)
        link = text("link")
        if not title or not link.startswith("http"):
            continue
        items.append({
            "title": title,
            "link": link,
            "summary": clean(text("description")),
            "source": source,
            "date": parse_date(text("pubDate")),
        })
        if len(items) >= PER_FEED:
            break
    print(f"{source}: {len(items)} items")
    return items


def collect(feeds):
    seen, out = set(), []
    for source, url in feeds:
        for item in fetch_feed(source, url):
            key = item["link"].split("?")[0].rstrip("/")
            if key in seen:
                continue
            seen.add(key)
            out.append(item)
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    out.sort(key=lambda i: i["date"] or epoch, reverse=True)
    return out[:MAX_ITEMS]


def fmt_time(dt, lang):
    if dt is None:
        return ""
    d = dt.astimezone(DHAKA)
    if lang == "bn":
        hour = d.hour % 12 or 12
        period = "সকাল" if d.hour < 12 else ("দুপুর" if d.hour < 16 else
                 ("বিকাল" if d.hour < 19 else "রাত"))
        return (f"{bn_num(d.day)} {BN_MONTHS[d.month-1]} {bn_num(d.year)}, "
                f"{period} {bn_num(hour)}:{bn_num(f'{d.minute:02d}')} (ঢাকা)")
    return d.strftime("%d %b %Y, %I:%M %p (Dhaka)")


def render(items, lang, now):
    bn = lang == "bn"
    css = "../assets/style.css?v=20261221-pro" if not bn else "assets/style.css?v=20261221-pro"
    home = "../index.html" if not bn else "index.html"
    title = "সর্বশেষ সংবাদ (স্বয়ংক্রিয়) | কিনালো নিউজ" if bn else "Latest News (Automatic) | Kinalo News"
    heading = "সর্বশেষ সংবাদ (স্বয়ংক্রিয় সংগ্রহ)" if bn else "Latest News (Automatic Collection)"
    note = ("এই পেজের খবরগুলো নির্ভরযোগ্য সংবাদমাধ্যমের RSS ফিড থেকে স্বয়ংক্রিয়ভাবে সংগৃহীত — "
            "শিরোনাম ও সংক্ষিপ্ত সারাংশসহ। বিস্তারিত পড়তে সূত্রের লিংকে যান। "
            "এটি কিনালো নিউজ ডেস্কের হাতে-লেখা বিস্তারিত খবরের বিকল্প নয়, ব্যাকআপ ব্যবস্থা।"
            if bn else
            "Stories on this page are collected automatically from reliable news RSS feeds — "
            "headline and short summary only. Follow the source link for the full report. "
            "This is a backup system, not a replacement for Kinalo News desk reporting.")
    updated = (f"সর্বশেষ হালনাগাদ: {fmt_time(now, 'bn')}" if bn
               else f"Last updated: {fmt_time(now, 'en')}")
    read_more = "বিস্তারিত পড়ুন সূত্রে →" if bn else "Read full story at source →"
    cards = []
    for it in items:
        cards.append(
            '<article class="card"><div class="body">'
            f'<span class="cat">{html.escape(it["source"])}</span>'
            f'<h3><a href="{html.escape(it["link"])}" target="_blank" rel="noopener">'
            f'{html.escape(it["title"])}</a></h3>'
            + (f'<p>{html.escape(it["summary"])}</p>' if it["summary"] else "")
            + f'<p class="cardmeta">{html.escape(it["source"])}'
            + (f' | {fmt_time(it["date"], lang)}' if it["date"] else "")
            + f'</p><p><a href="{html.escape(it["link"])}" target="_blank" rel="noopener">'
            f'{read_more}</a></p></div></article>')
    body = "\n".join(cards) if cards else (
        "<p>এই মুহূর্তে কোনো খবর পাওয়া যায়নি।</p>" if bn
        else "<p>No stories available right now.</p>")
    return f"""<!DOCTYPE html><html lang="{lang}" class="notranslate"><head><meta charset="UTF-8">
<meta name="google" content="notranslate">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{heading} — Kinalo News">
<link rel="canonical" href="https://kinalo-news.pages.dev/{'' if bn else 'en/'}auto.html"><link rel="alternate" hreflang="bn" href="https://kinalo-news.pages.dev/auto.html"><link rel="alternate" hreflang="en" href="https://kinalo-news.pages.dev/en/auto.html"><link rel="alternate" hreflang="x-default" href="https://kinalo-news.pages.dev/auto.html">
<meta property="og:title" content="{title}"><meta property="og:description" content="{heading} — Kinalo News"><meta property="og:type" content="website"><meta property="og:url" content="https://kinalo-news.pages.dev/{'' if bn else 'en/'}auto.html"><meta property="og:site_name" content="কিনালো নিউজ">
<meta name="twitter:card" content="summary"><meta name="twitter:title" content="{title}">
<link rel="icon" href="{'../' if not bn else ''}assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{css}"></head><body>
<header class="masthead"><div class="wrap"><a href="{home}"><div class="logo">কিনালো <span>নিউজ</span></div></a>
<div class="tagline">সত্য সংবাদ, সবার আগে — Kinalo-এর সংবাদমাধ্যম</div></div></header>
<main class="wrap"><h2 class="sec">{heading}</h2>
<p class="cardmeta">{updated}</p>
<p>{note}</p>
<div class="cards">
{body}
</div></main>
<footer><div class="wrap"><div class="copy">© <span class="yr"></span> কিনালো নিউজ | Developed by Kinalo</div></div></footer>
<script data-goatcounter="https://kinalo-news.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</body></html>
"""


def main():
    now = datetime.now(DHAKA)
    bn_items = collect(FEEDS_BN)
    en_items = collect(FEEDS_EN)
    if not bn_items and not en_items:
        print("ERROR: no items from any feed; keeping old pages")
        return 1
    with open(os.path.join(ROOT, "auto.html"), "w", encoding="utf-8") as f:
        f.write(render(bn_items, "bn", now))
    os.makedirs(os.path.join(ROOT, "en"), exist_ok=True)
    with open(os.path.join(ROOT, "en", "auto.html"), "w", encoding="utf-8") as f:
        f.write(render(en_items, "en", now))
    meta = {"updated_dhaka": now.isoformat(), "bn_items": len(bn_items),
            "en_items": len(en_items)}
    with open(os.path.join(ROOT, "auto-meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print("OK", meta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
