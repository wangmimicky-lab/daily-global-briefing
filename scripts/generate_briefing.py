"""Generate a twice-daily global briefing using 100% free-tier infrastructure:
Stage 1: Live RSS ingestion from top global & Chinese newsrooms (zero cost, no API quota)
Stage 2: gemini-3.5-flash-lite editorial synthesis (free tier: 500 RPD, strict JSON)
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from render_html import render_index_html, render_issue_html

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
ISSUES_DIR = DOCS_DIR / "issues"
ISSUES_JSON = DOCS_DIR / "issues.json"

CST = dt.timezone(dt.timedelta(hours=8))

RSS_SOURCES: dict[str, list[tuple[str, str]]] = {
    "国际局势 (World)": [
        ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("Google News World", "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en"),
        ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ],
    "财经 (Finance & Markets)": [
        ("CNBC Top News", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
        ("Google News Business", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-US&gl=US&ceid=US:en"),
        ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ],
    "科技/AI (Tech & AI)": [
        ("TechCrunch", "https://techcrunch.com/feed/"),
        ("The Verge", "https://www.theverge.com/rss/index.xml"),
        ("Google News Tech", "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-US&gl=US&ceid=US:en"),
    ],
    "中国时政 (China Current Affairs)": [
        ("Google News 中文头条", "https://news.google.com/rss?hl=zh-CN&gl=CN&ceid=CN:zh-Hans"),
        ("Google News 中国时政", "https://news.google.com/rss/search?q=%E4%B8%AD%E5%9B%BD+%E6%97%B6%E6%94%BF+%E6%94%BF%E7%AD%96+when:1d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"),
        ("BBC 中文", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml"),
    ],
    "体育 (Sports)": [
        ("ESPN Top", "https://www.espn.com/espn/rss/news"),
        ("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml"),
        ("Google News Sports", "https://news.google.com/rss/headlines/section/topic/SPORTS?hl=en-US&gl=US&ceid=US:en"),
    ],
}


def detect_edition(now_cst: dt.datetime, override: str = "auto") -> tuple[str, str]:
    if override == "morning":
        return "morning", "早报"
    if override == "evening":
        return "evening", "晚报"
    if now_cst.hour < 14:
        return "morning", "早报"
    return "evening", "晚报"


def _strip_html(text: str) -> str:
    clean = re.sub(r"<[^>]+>", " ", text or "")
    clean = html.unescape(clean)
    return re.sub(r"\s+", " ", clean).strip()


def _fetch_one_feed(source_name: str, url: str, limit: int = 8) -> list[str]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; DailyGlobalBriefingBot/1.0)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read()
    except Exception as exc:
        print(f"  [warn] failed to fetch {source_name}: {exc}")
        return []

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        print(f"  [warn] failed to parse XML from {source_name}: {exc}")
        return []

    items: list[str] = []
    # Support both RSS (<item>) and Atom (<entry>)
    entries = root.findall(".//item")
    if not entries:
        entries = root.findall(".//{http://www.w3.org/2005/Atom}entry")

    for entry in entries[:limit]:
        title = ""
        desc = ""
        pub = ""
        for child in entry:
            tag = child.tag.split("}")[-1].lower()
            val = (child.text or "").strip()
            if tag == "title" and not title:
                title = _strip_html(val)
            elif tag in ("description", "summary", "content") and not desc:
                desc = _strip_html(val)[:260]
            elif tag in ("pubdate", "published", "updated") and not pub:
                pub = val[:32]
        if title:
            line = f"- [{source_name}] {title}"
            if pub:
                line += f" ({pub})"
            if desc and desc.lower() != title.lower():
                line += f"\n  摘要: {desc}"
            items.append(line)
    return items


def fetch_live_rss_dossier() -> str:
    print("[Stage 1/2] Fetching live RSS news feeds across 5 domains...")
    sections: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        futures: dict[tuple[str, str], concurrent.futures.Future[list[str]]] = {}
        for category, feeds in RSS_SOURCES.items():
            for name, url in feeds:
                futures[(category, name)] = pool.submit(_fetch_one_feed, name, url, 7)

        for category, feeds in RSS_SOURCES.items():
            cat_lines: list[str] = [f"### {category}"]
            for name, _ in feeds:
                cat_lines.extend(futures[(category, name)].result())
            sections.append("\n".join(cat_lines))

    dossier = "\n\n".join(sections)
    print(f"[Stage 1/2] Collected {len(dossier)} chars from live RSS feeds.")
    if len(dossier) < 500:
        raise RuntimeError("Live RSS ingestion returned too little content.")
    return dossier


def build_writer_prompt(now_cst: dt.datetime, edition_cn: str, research_dossier: str) -> str:
    date_str = now_cst.strftime("%Y年%m月%d日")
    time_str = now_cst.strftime("%H:%M")
    return f"""你是一名资深国际新闻主编（风格参考《经济学人》与《金融时报》中文深度简报）。
现在是北京时间 {date_str} {time_str}，请基于下方刚刚从全球主流媒体抓取的实时新闻素材，撰写一期约 25–30 分钟深度阅读体量（总计约 4500–5500 字中文）的《全球深度简报 · {edition_cn}》。

要求：
1. 严格忠于下方素材中的最新新闻事实，结合你扎实的地缘政治、宏观经济、科技产业与体育背景知识，把每条重要事件的前因后果、深层逻辑和影响讲透，但绝不编造素材中不存在的具体新闻事件或虚假数据。
2. 深度专题（deep_dives）挑选本期最具全球或长期影响力的 3 个核心事件，每篇都要包含：核心提炼、2 段核心事实、2–3 条背景脉络、2–3 条深层连锁反应、以及未来 24–72 小时的具体观察点。
3. 五大领域分版要闻（domains）覆盖 world / finance / tech / china / sports，每个领域提供 3 条重要新闻，每条配 1–2 段清晰深入的中文解读，言之有物、避免空话套话。
4. 只输出一个合法的 JSON 对象，严格遵循以下 Schema：

{{
  "headline": "本期总标题（串联 2–3 个头号大事，32 字以内）",
  "window_label": "{date_str} {edition_cn} · 过去 12–24 小时全球动态（北京时间）",
  "radar": [
    {{
      "domain": "world | finance | tech | china | sports（五个领域各一条，按此顺序）",
      "metric": "核心数字或短标签（如：美联储决议 / 10字以内）",
      "title": "一句话核心标题（24字以内）",
      "summary": "一句话核心影响（36字以内）",
      "target": "#deep-1 或 #deep-2 或 #deep-3 或 #sec-china 或 #sec-sports"
    }}
  ],
  "deep_dives": [
    {{
      "kicker": "跨领域标签，如：国际局势 × 全球能源",
      "short_title": "目录短标题（12字以内）",
      "title": "深度专题完整标题",
      "summary": "核心提炼（2–3 句话概括全局意义）",
      "facts": ["核心事实第一段（详实数据与时间线）", "核心事实第二段"],
      "background": ["背景脉络要点1", "背景脉络要点2"],
      "impact": ["深层连锁反应1", "深层连锁反应2"],
      "watch": "未来 24–72 小时最值得关注的具体观察点"
    }}
  ],
  "domains": {{
    "world": [{{"title": "新闻标题", "paragraphs": ["事实与细节段", "背景或影响分析段"]}}],
    "finance": [{{"title": "新闻标题", "paragraphs": ["事实与细节段", "影响分析段"]}}],
    "tech": [{{"title": "新闻标题", "paragraphs": ["事实与细节段", "影响分析段"]}}],
    "china": [{{"title": "新闻标题", "paragraphs": ["事实与细节段", "政策或意义解读段"]}}],
    "sports": [{{"title": "新闻标题", "paragraphs": ["核心赛果或重磅动态", "背景与格局影响"]}}]
  }},
  "next_preview": [
    {{"title": "前瞻主线1", "detail": "接下来 10–14 小时值得盯紧的事件节点"}},
    {{"title": "前瞻主线2", "detail": "具体说明"}},
    {{"title": "前瞻主线3", "detail": "具体说明"}}
  ]
}}

---
以下是刚刚实时抓取的五大领域新闻素材：
{research_dossier}
"""


def extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    return json.loads(text)


FALLBACK_WRITER_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
]


def call_gemini_writer(now_cst: dt.datetime, edition_cn: str, dossier: str, writer_model: str) -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    prompt = build_writer_prompt(now_cst, edition_cn, dossier)

    candidates = [writer_model] + [m for m in FALLBACK_WRITER_MODELS if m != writer_model]
    last_err: Exception | None = None

    for model_name in candidates:
        for attempt in range(1, 3):
            try:
                print(f"[Stage 2/2] Writing deep editorial JSON via {model_name} (attempt {attempt}/2)...")
                writer_resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.35,
                    ),
                )
                if not writer_resp.text:
                    raise RuntimeError(f"{model_name} returned an empty response.")
                return extract_json_object(writer_resp.text)
            except Exception as exc:
                last_err = exc
                print(f"  [warn] {model_name} attempt {attempt} failed: {exc}")
                if attempt == 1:
                    time.sleep(8)
    raise RuntimeError(f"All Gemini writer models failed. Last error: {last_err}")


def load_issues_index() -> list[dict[str, Any]]:
    if ISSUES_JSON.exists():
        return json.loads(ISSUES_JSON.read_text(encoding="utf-8"))
    return []


def save_issue_and_rebuild_index(briefing: dict[str, Any], meta: dict[str, str]) -> Path:
    ISSUES_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{meta['date']}_{meta['edition']}.html"
    issue_path = ISSUES_DIR / filename

    issue_html = render_issue_html(briefing, meta)
    issue_path.write_text(issue_html, encoding="utf-8")

    issues = load_issues_index()
    tags = [r.get("metric", "") for r in briefing.get("radar", []) if r.get("metric")]
    entry = {
        "id": f"{meta['date']}_{meta['edition']}",
        "date": meta["date"],
        "edition": meta["edition"],
        "edition_cn": meta["edition_cn"],
        "filename": filename,
        "headline": briefing.get("headline", f"{meta['date']} {meta['edition_cn']}"),
        "tags": tags,
        "sort_key": f"{meta['date']}_{'2' if meta['edition'] == 'evening' else '1'}",
    }

    issues = [i for i in issues if i.get("id") != entry["id"]]
    issues.append(entry)
    issues.sort(key=lambda x: x.get("sort_key", ""), reverse=True)

    ISSUES_JSON.write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding="utf-8")
    (DOCS_DIR / "index.html").write_text(render_index_html(issues), encoding="utf-8")
    return issue_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate cloud global news briefing.")
    parser.add_argument("--rebuild-index", action="store_true", help="Only rebuild docs/index.html from docs/issues.json.")
    parser.add_argument("--from-json", type=Path, help="Render an issue from a local JSON file instead of calling Gemini.")
    parser.add_argument("--date", type=str, help="Override YYYY-MM-DD date (CST).")
    parser.add_argument("--edition", choices=["auto", "morning", "evening"], default=os.environ.get("BRIEFING_EDITION", "auto").strip() or "auto")
    args = parser.parse_args()

    if args.rebuild_index:
        issues = load_issues_index()
        DOCS_DIR.mkdir(parents=True, exist_ok=True)
        (DOCS_DIR / "index.html").write_text(render_index_html(issues), encoding="utf-8")
        print(f"Rebuilt {DOCS_DIR / 'index.html'} with {len(issues)} issue(s).")
        return 0

    now_cst = dt.datetime.now(CST)
    edition, edition_cn = detect_edition(now_cst, args.edition)
    if args.date:
        date_str = args.date
    elif edition == "evening" and now_cst.hour < 6:
        # If GitHub Actions delayed the 19:37 evening cron past midnight, keep yesterday's date.
        date_str = (now_cst - dt.timedelta(days=1)).strftime("%Y-%m-%d")
    else:
        date_str = now_cst.strftime("%Y-%m-%d")
    meta = {"date": date_str, "edition": edition, "edition_cn": edition_cn}

    if args.from_json:
        briefing = json.loads(args.from_json.read_text(encoding="utf-8"))
    else:
        writer_model = os.environ.get("GEMINI_WRITER_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
        dossier = fetch_live_rss_dossier()
        briefing = call_gemini_writer(now_cst, edition_cn, dossier, writer_model)

    out_path = save_issue_and_rebuild_index(briefing, meta)
    print(f"Published: {out_path}")
    print(f"Index updated: {DOCS_DIR / 'index.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
