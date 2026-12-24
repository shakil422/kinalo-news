#!/usr/bin/env python3
"""SEO fixer for Kinalo News (stdlib only, idempotent).
Run after publishing new articles: python3 scripts/seo_fix.py
Adds: canonical, hreflang, og/twitter cards, NewsArticle JSON-LD,
favicon link, regenerates sitemap.xml with lastmod + hreflang alternates.
"""
import os, re, json, html, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://kinalo-news.pages.dev"
BN_MONTHS = {"জানুয়ারি":1,"ফেব্রুয়ারি":2,"মার্চ":3,"এপ্রিল":4,"মে":5,"জুন":6,
             "জুলাই":7,"আগস্ট":8,"সেপ্টেম্বর":9,"অক্টোবর":10,"নভেম্বর":11,"ডিসেম্বর":12}
EN_MONTHS = {m:i+1 for i,m in enumerate(
    ["January","February","March","April","May","June","July","August",
     "September","October","November","December"])}
BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

def esc(s): return html.escape(s, quote=True)

def parse_date(text):
    """Find published date in BN or EN byline -> ISO +06:00, else None."""
    t = text.translate(BN_DIGITS)
    m = re.search(r"প্রকাশিত:\s*(\d{1,2})\s+(\S+)\s+(\d{4})", t)
    if m and m.group(2) in BN_MONTHS:
        d, mo, y = int(m.group(1)), BN_MONTHS[m.group(2)], int(m.group(3))
        return f"{y:04d}-{mo:02d}-{d:02d}T12:00:00+06:00"
    m = re.search(r"Published:\s*(\d{1,2})\s+(\w+)\s+(\d{4})(?:,\s*(\d{1,2}):(\d{2})\s*(am|pm))?", text)
    if m and m.group(2) in EN_MONTHS:
        d, mo, y = int(m.group(1)), EN_MONTHS[m.group(2)], int(m.group(3))
        hh = int(m.group(4) or 12); mm = int(m.group(5) or 0)
        if m.group(6) == "pm" and hh < 12: hh += 12
        if m.group(6) == "am" and hh == 12: hh = 0
        return f"{y:04d}-{mo:02d}-{d:02d}T{hh:02d}:{mm:02d}:00+06:00"
    return None

def meta(text, name):
    m = re.search(rf'<meta[^>]+(?:name|property)="{re.escape(name)}"[^>]+content="([^"]*)"', text)
    if not m:
        m = re.search(rf'<meta[^>]+content="([^"]*)"[^>]+(?:name|property)="{re.escape(name)}"', text)
    return html.unescape(m.group(1)) if m else None

def counterpart(rel):
    """BN <-> EN path pair, or None."""
    if rel.startswith("en/"):
        return rel[3:]
    return "en/" + rel

def url_of(rel):
    if rel == "index.html": return BASE + "/"
    if rel == "en/index.html": return BASE + "/en/"
    return f"{BASE}/{rel[:-5] if rel.endswith('.html') else rel}"

def process(rel):
    path = os.path.join(ROOT, rel)
    text = open(path, encoding="utf-8", errors="ignore").read()
    orig = text
    # Cloudflare Pages redirects .html -> clean URL; canonical/sitemap must match
    head, sep, body = text.partition("</head>")
    head = re.sub(r"(https://kinalo-news\.pages\.dev/[^\"']*?)\.html(?=[\"'])", r"\1", head)
    text = head + sep + body
    is_en = rel.startswith("en/")
    is_article = "/articles/" in ("/" + rel)
    url = url_of(rel)
    title_m = re.search(r"<title>([^<]*)</title>", text)
    title = html.unescape(title_m.group(1)).strip() if title_m else "কিনালো নিউজ"
    desc = meta(text, "description") or title
    image = meta(text, "og:image")
    if not image:
        m = re.search(r'<img[^>]+src="([^"]+)"', text)
        if m:
            src = m.group(1)
            image = src if src.startswith("http") else BASE + "/" + os.path.normpath(
                os.path.join(os.path.dirname(rel), src)).replace(os.sep, "/")
    additions = []

    if 'rel="icon"' not in text:
        depth = rel.count("/")
        additions.append(f'<link rel="icon" href="{"../"*depth}assets/favicon.svg" type="image/svg+xml">')
    if 'rel="canonical"' not in text:
        additions.append(f'<link rel="canonical" href="{url}">')
    if "hreflang" not in text:
        cp = counterpart(rel)
        if os.path.exists(os.path.join(ROOT, cp)):
            bn = url if not is_en else url_of(cp)
            en = url if is_en else url_of(cp)
            additions.append(f'<link rel="alternate" hreflang="bn" href="{bn}">'
                             f'<link rel="alternate" hreflang="en" href="{en}">'
                             f'<link rel="alternate" hreflang="x-default" href="{bn}">')
    if "og:title" not in text:
        additions.append(f'<meta property="og:title" content="{esc(title)}">'
                         f'<meta property="og:description" content="{esc(desc)}">'
                         f'<meta property="og:type" content="{"article" if is_article else "website"}">'
                         f'<meta property="og:url" content="{url}">'
                         f'<meta property="og:site_name" content="কিনালো নিউজ">')
        if image:
            additions.append(f'<meta property="og:image" content="{esc(image)}">')
    if image and "og:image" not in text:
        additions.append(f'<meta property="og:image" content="{esc(image)}">')
    if "twitter:card" not in text:
        additions.append('<meta name="twitter:card" content="summary_large_image">'
                         f'<meta name="twitter:title" content="{esc(title)}">'
                         f'<meta name="twitter:description" content="{esc(desc)}">')
        if image:
            additions.append(f'<meta name="twitter:image" content="{esc(image)}">')
    if image and "twitter:image" not in text and "twitter:card" in text:
        additions.append(f'<meta name="twitter:image" content="{esc(image)}">')
    if "application/ld+json" not in text:
        pub_name = "Kinalo News" if is_en else "কিনালো নিউজ"
        if is_article:
            date = parse_date(text)
            ld = {"@context": "https://schema.org", "@type": "NewsArticle",
                  "headline": title.replace(" | কিনালো নিউজ", "").replace(" | Kinalo News", ""),
                  "description": desc, "inLanguage": "en" if is_en else "bn",
                  "mainEntityOfPage": {"@type": "WebPage", "@id": url},
                  "author": {"@type": "Organization", "name": pub_name, "url": BASE + "/"},
                  "publisher": {"@type": "Organization", "name": pub_name, "url": BASE + "/"}}
            if image: ld["image"] = [image]
            if date:
                ld["datePublished"] = date
                ld["dateModified"] = date
        elif rel in ("index.html", "en/index.html"):
            ld = {"@context": "https://schema.org", "@graph": [
                {"@type": "NewsMediaOrganization", "name": pub_name, "url": BASE + "/",
                 "inLanguage": "en" if is_en else "bn"},
                {"@type": "WebSite", "name": pub_name, "url": url,
                 "inLanguage": "en" if is_en else "bn"}]}
        else:
            ld = None
        if ld:
            additions.append('<script type="application/ld+json">'
                             + json.dumps(ld, ensure_ascii=False) + "</script>")
    if additions and "</head>" in text:
        text = text.replace("</head>", "".join(additions) + "</head>", 1)
    if text != orig:
        open(path, "w", encoding="utf-8").write(text)
        return True
    return False

def main():
    htmls = []
    for r, d, f in os.walk(ROOT):
        if ".git" in r or "scripts" in r: continue
        for x in f:
            if x.endswith(".html"):
                htmls.append(os.path.relpath(os.path.join(r, x), ROOT))
    skip = {"google4554e63744761cad.html", "article.html"}
    changed = sum(process(h) for h in sorted(htmls) if h not in skip)
    # article.html is a JS template: keep it out of the index
    ap = os.path.join(ROOT, "article.html")
    if os.path.exists(ap):
        t = open(ap, encoding="utf-8", errors="ignore").read()
        if 'name="robots"' not in t and "</head>" in t:
            open(ap, "w", encoding="utf-8").write(
                t.replace("</head>", '<meta name="robots" content="noindex"></head>', 1))
    # sitemap with lastmod + hreflang
    entries = []
    for h in sorted(htmls):
        if h in skip: continue
        text = open(os.path.join(ROOT, h), encoding="utf-8", errors="ignore").read()
        date = parse_date(text)
        lastmod = date[:10] if date else datetime.date.fromtimestamp(
            os.path.getmtime(os.path.join(ROOT, h))).isoformat()
        cp = counterpart(h)
        alt = ""
        if os.path.exists(os.path.join(ROOT, cp)):
            bn = url_of(h if not h.startswith("en/") else cp)
            en = url_of(h if h.startswith("en/") else cp)
            alt = (f'<xhtml:link rel="alternate" hreflang="bn" href="{bn}"/>'
                   f'<xhtml:link rel="alternate" hreflang="en" href="{en}"/>')
        entries.append(f"<url><loc>{url_of(h)}</loc><lastmod>{lastmod}</lastmod>{alt}</url>")
    sm = ('<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
          'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
          + "\n".join(entries) + "\n</urlset>\n")
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write(sm)
    # Google News sitemap: articles from the last 3 days
    cutoff = (datetime.date.today() - datetime.timedelta(days=3)).isoformat()
    news = []
    for h in sorted(htmls):
        if "/articles/" not in ("/" + h): continue
        text = open(os.path.join(ROOT, h), encoding="utf-8", errors="ignore").read()
        date = parse_date(text)
        if not date or date[:10] < cutoff: continue
        tm = re.search(r"<title>([^<]*)</title>", text)
        title = html.unescape(tm.group(1)).replace(" | কিনালো নিউজ", "").replace(" | Kinalo News", "") if tm else ""
        lang = "en" if h.startswith("en/") else "bn"
        name = "Kinalo News" if lang == "en" else "কিনালো নিউজ"
        news.append(f"<url><loc>{url_of(h)}</loc><news:news><news:publication>"
                    f"<news:name>{esc(name)}</news:name><news:language>{lang}</news:language>"
                    f"</news:publication><news:publication_date>{date}</news:publication_date>"
                    f"<news:title>{esc(title)}</news:title></news:news></url>")
    nsm = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
           'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n'
           + "\n".join(news) + "\n</urlset>\n")
    open(os.path.join(ROOT, "news-sitemap.xml"), "w", encoding="utf-8").write(nsm)
    print(f"pages updated: {changed}, sitemap urls: {len(entries)}, news urls: {len(news)}")

if __name__ == "__main__":
    main()
