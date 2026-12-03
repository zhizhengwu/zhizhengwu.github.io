#!/usr/bin/env python3
"""Builds the Daily Reading / 每日论文 pages of drwuz.com from the day files in _digest/data/.

Run from the repository root:  python3 _digest/build.py

Each day is one JSON file, _digest/data/YYYY-MM-DD.json (the arXiv announcement date):

{
  "date": "2026-12-02",
  "summary": "Leaning toward interaction: full-duplex delegation, turn-taking and proactive speaking lead the list.",
  "group": [ {"id", "title", "authors", "topic", "en", "zh"} ],   # papers from the group; may be empty
  "top":   [ {"id", "title", "authors", "topic", "en", "zh"} ],   # ranked; top[0] is the pick of the day
  "more":  [ {"id", "title", "authors", "en", "zh"} ]             # further reading, no topic
}

  id       arXiv id, e.g. "2612.01234" (links to https://arxiv.org/abs/<id>)
  authors  one line, e.g. "Jane Doe et al. · Example Lab"
  topic    one of: interaction, speech-llm, tts, asr
  en, zh   why the paper was picked, in English and Simplified Chinese

The script rewrites everything in digest/ that it owns: one page per day in a folder per month
(digest/YYYY-MM/YYYY-MM-DD.html), the archive (digest/index.html) and the RSS feed (digest/feed.xml).
Day pages from before the month folders (digest/YYYY-MM-DD.html) are kept as redirects to their new
address. It changes nothing else.
"""

import datetime as dt
import html
import json
import pathlib
import shutil
import sys
from collections import Counter, OrderedDict
from email.utils import format_datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "_digest" / "data"
OUT = ROOT / "digest"
SITE = "https://drwuz.com"
CSS_VERSION = "20261203"
FEED_ITEMS = 30

TOPICS = {
    "interaction": ("Interaction & full-duplex", "交互与全双工"),
    "speech-llm": ("Speech LLMs & omni", "语音大模型"),
    "tts": ("TTS & generation", "语音合成与生成"),
    "asr": ("ASR & front end", "语音识别与前端"),
}
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
WEEKDAYS_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WEEKDAYS_ZH = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

e = html.escape


def bi(en, zh):
    return f'<span class="en">{en}</span><span class="zh">{zh}</span>'


def long_date(d):
    return bi(f"{d.day} {MONTHS[d.month - 1]} {d.year}", f"{d.year}年{d.month}月{d.day}日")


def short_date(d):
    return bi(f"{MONTHS[d.month - 1][:3]} {d.day} · {WEEKDAYS_EN[d.weekday()]}",
              f"{d.month}月{d.day}日 {WEEKDAYS_ZH[d.weekday()]}")


def count_label(n):
    return bi(f"{n} paper{'s' if n != 1 else ''}", f"{n} 篇论文")


def topic_tag(code):
    if code not in TOPICS:
        return ""
    en, zh = TOPICS[code]
    return f'<span class="tag">{bi(e(en), e(zh))}</span>'


def head(title_en, title_zh, description, canonical, prefix):
    return f"""<!doctype html>
<html lang="en" data-title-zh="{e(title_zh)}">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{e(title_en)}</title>
    <meta name="description" content="{e(description)}" />
    <link rel="canonical" href="{canonical}" />
    <link rel="alternate" type="application/rss+xml" title="Daily Reading — Zhizheng Wu" href="{SITE}/digest/feed.xml" />
    <meta property="og:title" content="{e(title_en)}" />
    <meta property="og:description" content="{e(description)}" />
    <meta property="og:image" content="{SITE}/og.png?v=2" />
    <meta property="og:image:width" content="1200" />
    <meta property="og:image:height" content="630" />
    <meta name="twitter:card" content="summary_large_image" />
    <link rel="icon" href="{prefix}favicon.ico" sizes="any" />
    <link rel="icon" type="image/png" sizes="32x32" href="{prefix}favicon-32.png" />
    <link rel="icon" type="image/png" sizes="192x192" href="{prefix}icon-192.png" />
    <link rel="apple-touch-icon" href="{prefix}apple-touch-icon.png" />
    <script>(function(){{var l=null;try{{var q=new URLSearchParams(location.search).get("lang");if(q==="zh"||q==="en"){{l=q;try{{localStorage.setItem("lang",q)}}catch(e){{}}}}else{{try{{l=localStorage.getItem("lang")}}catch(e){{}}}}}}catch(e){{}}if(l==="zh"){{var d=document.documentElement;d.classList.add("zh");d.lang="zh-Hans";d.dataset.titleEn=document.title;if(d.dataset.titleZh)document.title=d.dataset.titleZh;}}}})();</script>
    <link rel="stylesheet" href="{prefix}site.css?v={CSS_VERSION}" />
  </head>
  <body>
    <a class="skip-link" href="#main">Skip to content</a>
    <div class="page">
      <header class="topbar">
        <a class="mark" href="{prefix}index.html">{bi("Zhizheng Wu", "武执政")}</a>
        <nav aria-label="Site">
          <a href="{prefix}index.html#research">{bi("Research", "研究")}</a>
          <a href="{prefix}publications.html">{bi("Publications", "论文")}</a>
          <a href="{prefix}group.html">{bi("Group", "团队")}</a>
          <a href="{prefix}teaching.html">{bi("Teaching", "教学")}</a>
          <a href="{prefix}news.html">{bi("News", "动态")}</a>
          <a href="{prefix}digest/" aria-current="page">{bi("Daily Reading", "每日论文")}</a>
          <a href="{prefix}index.html#contact">{bi("Contact", "联系")}</a>
                  <span class="lang-switch" role="group" aria-label="Language / 语言"><button type="button" data-lang="en">English</button><span aria-hidden="true">/</span><button type="button" data-lang="zh">中文</button></span>
        </nav>
      </header>
"""


def foot(prefix):
    return f"""
      <footer>
        <span>{bi("© 2026 Zhizheng Wu", "© 2026 武执政")} · <a href="{prefix}digest/feed.xml">RSS</a></span>
        <a href="{prefix}index.html">{bi("Home", "返回首页")}</a>
      </footer>
    </div>
    <script src="{prefix}site.js?v=20261129"></script>
  </body>
</html>
"""


def paper(p, pick=False, tags=True):
    pid = e(p["id"])
    label = f'<p class="pick-label">★ {bi("Pick of the day", "今日首选")}</p>\n' if pick else ""
    tag = topic_tag(p.get("topic", "")) if tags else ""
    cls = ' class="pick"' if pick else ""
    return f"""              <li{cls}>
                {label}<h3><a href="https://arxiv.org/abs/{pid}">{e(p["title"])}</a></h3>
                <p class="authors">{e(p["authors"])} · <a href="https://arxiv.org/abs/{pid}">arXiv:{pid}</a></p>
                <p class="why">{bi(e(p["en"]), e(p["zh"]))}</p>
                {f'<p class="tags">{tag}</p>' if tag else ''}
              </li>
"""


def section(sid, en, zh, items):
    if not items:
        return ""
    return f"""
        <section class="section" aria-labelledby="{sid}">
          <h2 id="{sid}">{bi(en, zh)}</h2>
          <div class="section-body">
            <ol class="pubs digest-papers">
{"".join(items)}            </ol>
          </div>
        </section>
"""


def day_path(day):
    """Path of a day page inside digest/, e.g. 2026-12/2026-12-02.html."""
    return f"{day['date'][:7]}/{day['date']}.html"


def day_nav(prev_day, next_day, where):
    prev_link = (f'<a href="../{day_path(prev_day)}" rel="prev">← {long_date(prev_day["d"])}</a>'
                 if prev_day else '<span></span>')
    next_link = (f'<a href="../{day_path(next_day)}" rel="next">{long_date(next_day["d"])} →</a>'
                 if next_day else '<span></span>')
    return f"""        <nav class="day-nav day-nav-{where}" aria-label="Other days">
          {prev_link}
          <a href="../">{bi("All digests", "全部日期")}</a>
          {next_link}
        </nav>
"""


def all_papers(day):
    return day.get("group", []) + day.get("top", []) + day.get("more", [])


def build_day(day, prev_day, next_day):
    d = day["d"]
    top = day.get("top", [])
    n = len(all_papers(day))
    title_en = f"Daily Reading, {d.day} {MONTHS[d.month - 1]} {d.year} — Zhizheng Wu"
    title_zh = f"每日论文 {d.year}年{d.month}月{d.day}日 — 武执政"
    desc = day.get("summary") or f"arXiv papers picked on {day['date']}."
    out = head(title_en, title_zh, desc, f"{SITE}/digest/{day_path(day)}", "../../")
    out += '\n      <main id="main">\n'
    out += day_nav(prev_day, next_day, "top")
    out += f"""        <header class="page-head digest-head">
          <p class="eyebrow">{bi("Daily Reading", "每日论文")} · {count_label(n)}</p>
          <h1>{long_date(d)}</h1>
          {f'<p class="lede">{e(day["summary"])}</p>' if day.get("summary") else ''}
        </header>
"""
    out += section("group", "From the group", "课题组新作", [paper(p) for p in day.get("group", [])])
    out += section("top", "Top 10", "十佳", [paper(p, pick=(i == 0)) for i, p in enumerate(top)])
    out += section("more", "30 more to read", "延伸阅读", [paper(p, tags=False) for p in day.get("more", [])])
    out += "\n" + day_nav(prev_day, next_day, "bottom")
    out += "      </main>\n"
    out += foot("../../")
    return out


def top_topics(day, k=3):
    counts = Counter(p.get("topic") for p in day.get("group", []) + day.get("top", []) if p.get("topic") in TOPICS)
    return [t for t, _ in counts.most_common(k)]


def build_index(days):
    out = head("Daily Reading — Zhizheng Wu", "每日论文 — 武执政",
               "arXiv papers in speech and audio AI that Zhizheng Wu picks each day, with a short note on each.",
               f"{SITE}/digest/", "../")
    out += f"""
      <main id="main">
        <header class="page-head">
          <h1>{bi("Daily Reading", "每日论文")}</h1>
          <p class="lede">{bi("arXiv papers in speech and audio AI I pick each day, with a short note on why each is worth reading.",
                               "每天从 arXiv 挑出值得一读的语音与音频 AI 论文，并附上推荐理由。")}</p>
          <p class="digest-subscribe"><a href="feed.xml">{bi("Subscribe by RSS", "RSS 订阅")}</a></p>
        </header>
"""
    if not days:
        out += f"""
        <section class="section" aria-labelledby="soon">
          <h2 id="soon">{bi("Coming soon", "即将上线")}</h2>
          <div class="section-body"><p class="statement">{bi("The first day’s reading list will appear here soon.", "第一期论文清单即将在这里发布。")}</p></div>
        </section>
"""
    months = OrderedDict()
    for day in reversed(days):
        months.setdefault((day["d"].year, day["d"].month), []).append(day)
    for (y, m), mdays in months.items():
        sid = f"m-{y}-{m:02d}"
        rows = []
        for day in mdays:
            top = day.get("top", [])
            pick = top[0] if top else (all_papers(day) or [None])[0]
            headline = e(pick["title"]) if pick else e(day.get("summary", day["date"]))
            topics = " · ".join(bi(e(TOPICS[t][0]), e(TOPICS[t][1])) for t in top_topics(day))
            meta = count_label(len(all_papers(day))) + (f" · {topics}" if topics else "")
            rows.append(f"""              <li>
                <time datetime="{day['date']}">{short_date(day['d'])}</time>
                <div>
                  <h3><a href="{day_path(day)}">{headline}</a></h3>
                  <p>{meta}</p>
                </div>
              </li>
""")
        out += f"""
        <section class="section" aria-labelledby="{sid}">
          <h2 id="{sid}">{bi(f"{MONTHS[m - 1]} {y}", f"{y}年{m}月")}</h2>
          <div class="section-body">
            <ul class="log">
{"".join(rows)}            </ul>
          </div>
        </section>
"""
    out += "      </main>\n"
    out += foot("../")
    return out


def build_feed(days):
    items = []
    for day in list(reversed(days))[:FEED_ITEMS]:
        d = day["d"]
        url = f"{SITE}/digest/{day_path(day)}"
        when = dt.datetime(d.year, d.month, d.day, 12, 0, tzinfo=dt.timezone.utc)
        lines = []
        if day.get("summary"):
            lines.append(f"<p>{e(day['summary'])}</p>")
        papers = day.get("group", []) + day.get("top", [])
        if papers:
            lines.append("<ol>" + "".join(
                f'<li><a href="https://arxiv.org/abs/{e(p["id"])}">{e(p["title"])}</a> — {e(p["authors"])}</li>'
                for p in papers) + "</ol>")
        lines.append(f'<p><a href="{url}">All {len(all_papers(day))} papers</a></p>')
        items.append(f"""    <item>
      <title>{e(f"Daily Reading, {d.day} {MONTHS[d.month - 1]} {d.year}")}</title>
      <link>{url}</link>
      <guid isPermaLink="true">{url}</guid>
      <pubDate>{format_datetime(when)}</pubDate>
      <description>{e("".join(lines))}</description>
    </item>
""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Daily Reading — Zhizheng Wu</title>
    <link>{SITE}/digest/</link>
    <atom:link href="{SITE}/digest/feed.xml" rel="self" type="application/rss+xml" />
    <description>arXiv papers in speech and audio AI picked each day by Zhizheng Wu.</description>
    <language>en</language>
{"".join(items)}  </channel>
</rss>
"""


def load_days():
    days = []
    for f in sorted(DATA.glob("*.json")):
        day = json.loads(f.read_text(encoding="utf-8"))
        day.setdefault("date", f.stem)
        if day["date"] != f.stem:
            sys.exit(f"{f.name}: date field {day['date']!r} does not match the file name")
        day["d"] = dt.date.fromisoformat(day["date"])
        for p in all_papers(day):
            for key in ("id", "title", "authors", "en", "zh"):
                if not p.get(key):
                    sys.exit(f"{f.name}: a paper is missing {key!r}: {p.get('title') or p}")
        days.append(day)
    return days


def redirect(day):
    url = f"{SITE}/digest/{day_path(day)}"
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>Daily Reading, {day['date']}</title>
    <link rel="canonical" href="{url}" />
    <meta name="robots" content="noindex" />
    <meta http-equiv="refresh" content="0; url={day_path(day)}" />
  </head>
  <body><p><a href="{day_path(day)}">Daily Reading, {day['date']}</a></p></body>
</html>
"""


def main():
    days = load_days()
    OUT.mkdir(exist_ok=True)
    keep = set()
    by_date = {day["date"]: day for day in days}
    for i, day in enumerate(days):
        prev_day = days[i - 1] if i > 0 else None
        next_day = days[i + 1] if i + 1 < len(days) else None
        path = OUT / day_path(day)
        path.parent.mkdir(exist_ok=True)
        path.write_text(build_day(day, prev_day, next_day), encoding="utf-8")
        keep.add(day_path(day))
    (OUT / "index.html").write_text(build_index(days), encoding="utf-8")
    (OUT / "feed.xml").write_text(build_feed(days), encoding="utf-8")
    # Pages from before the month folders stay as redirects, so old links keep working.
    for f in OUT.glob("????-??-??.html"):
        if f.stem in by_date:
            f.write_text(redirect(by_date[f.stem]), encoding="utf-8")
        else:
            f.unlink()
    # Remove day pages (and empty month folders) whose data file is gone.
    for month in OUT.glob("????-??"):
        if not month.is_dir():
            continue
        for f in month.glob("*.html"):
            if f"{month.name}/{f.name}" not in keep:
                f.unlink()
        if not any(month.iterdir()):
            shutil.rmtree(month)
    print(f"Built {len(days)} day page(s), digest/index.html and digest/feed.xml")


if __name__ == "__main__":
    main()
