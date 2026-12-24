"""Generate a twice-daily global briefing using a two-stage free-tier Gemini pipeline:
Stage 1: gemini-2.5-flash-lite + Google Search grounding (free tier: 1.5K RPD search)
Stage 2: gemini-3.5-flash-lite editorial deep-dive writer (free tier: 500 RPD, strict JSON)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from render_html import render_index_html, render_issue_html

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
ISSUES_DIR = DOCS_DIR / "issues"
ISSUES_JSON = DOCS_DIR / "issues.json"

CST = dt.timezone(dt.timedelta(hours=8))


def detect_edition(now_cst: dt.datetime, override: str = "auto") -> tuple[str, str]:
    if override == "morning":
        return "morning", "早报"
    if override == "evening":
        return "evening", "晚报"
    if now_cst.hour < 14:
        return "morning", "早报"
    return "evening", "晚报"


def build_research_prompt(now_cst: dt.datetime, edition_cn: str) -> str:
    date_str = now_cst.strftime("%Y年%m月%d日")
    time_str = now_cst.strftime("%H:%M")
    window_hint = (
        "过去 14–24 小时及隔夜全球重要新闻" if edition_cn == "早报" else "今日白天至晚间亚欧及全球最新重要新闻"
    )
    return f"""现在是北京时间 {date_str} {time_str}。请使用 Google Search 实时检索{window_hint}，为以下五大领域整理一份详实、准确、包含具体日期/人物/机构/关键数字与事件背景的中文新闻素材简报：

1. 国际局势（重大地缘冲突、外交访问、安全与贸易政策）
2. 财经（全球股市与债市波动、大宗商品/原油/黄金、央行政策与核心宏观数据）
3. 科技/AI（前沿模型发布、芯片与算力监管、头部科技公司动态与行业趋势）
4. 中国时政（高层会议与政策、外交、重大民生/应急事件与宏观经济数据）
5. 体育（NBA、足球五大联赛/杯赛、NFL、网球/综合体育重磅赛果与商业大事件）

要求：
- 每个领域至少整理 3–4 条最近 24 小时内真实发生的最新事件；
- 对其中最具全球或长期影响力的 3 个头号事件，额外多提供背景脉络、各方立场与关键数据；
- 严格基于搜索结果，不编造任何日期、数字或引述。
"""


def build_writer_prompt(now_cst: dt.datetime, edition_cn: str, research_dossier: str) -> str:
    date_str = now_cst.strftime("%Y年%m月%d日")
    time_str = now_cst.strftime("%H:%M")
    return f"""你是一名资深国际新闻主编（风格参考《经济学人》与《金融时报》中文深度简报）。
现在是北京时间 {date_str} {time_str}，请完全基于下面提供的实时检索素材，撰写一期约 25–30 分钟深度阅读体量（总计约 4500–5500 字中文）的《全球深度简报 · {edition_cn}》。

要求：
1. 严格忠于下方素材中的事实、日期与数字，严禁凭空编造未出现的数据。
2. 深度专题（deep_dives）挑选本期最具全球或长期影响力的 3 个核心事件，每篇都要有扎实的数据、前因后果脉络、深层连锁反应与后续观察点。
3. 五大领域分版要闻（domains）覆盖 world / finance / tech / china / sports，每个领域提供 2–4 条重要新闻，每条配 1–2 段清晰深入的中文解读，言之有物、不写空话套话。
4. 只输出一个合法的 JSON 对象，严格遵循以下 Schema：

{{
  "headline": "本期总标题（串联 2–3 个头号大事，32 字以内）",
  "window_label": "覆盖时间窗口，例如：{date_str} {edition_cn}（北京时间）",
  "radar": [
    {{
      "domain": "world | finance | tech | china | sports（五个领域各一条，按此顺序）",
      "metric": "核心数字或短标签（如：布伦特原油 $93+）",
      "title": "一句话核心标题（24字以内）",
      "summary": "一句话核心影响（36字以内）",
      "target": "#deep-1 或 #deep-2 或 #deep-3 或 #sec-china 等对应锚点"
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
以下是刚刚实时检索到的最新新闻素材：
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


def call_two_stage_gemini(
    now_cst: dt.datetime,
    edition_cn: str,
    search_model: str,
    writer_model: str,
) -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)

    print(f"[Stage 1/2] Gathering live news via {search_model} + Google Search...")
    research_resp = client.models.generate_content(
        model=search_model,
        contents=build_research_prompt(now_cst, edition_cn),
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.2,
        ),
    )
    dossier = (research_resp.text or "").strip()
    if not dossier:
        raise RuntimeError("Stage 1 search returned an empty dossier.")
    print(f"[Stage 1/2] Collected {len(dossier)} chars of grounded news notes.")

    print(f"[Stage 2/2] Writing deep editorial JSON via {writer_model}...")
    writer_resp = client.models.generate_content(
        model=writer_model,
        contents=build_writer_prompt(now_cst, edition_cn, dossier),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.35,
        ),
    )
    if not writer_resp.text:
        raise RuntimeError("Stage 2 writer returned an empty response.")
    return extract_json_object(writer_resp.text)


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
    parser.add_argument("--edition", choices=["auto", "morning", "evening"], default=os.environ.get("BRIEFING_EDITION", "auto"))
    args = parser.parse_args()

    if args.rebuild_index:
        issues = load_issues_index()
        DOCS_DIR.mkdir(parents=True, exist_ok=True)
        (DOCS_DIR / "index.html").write_text(render_index_html(issues), encoding="utf-8")
        print(f"Rebuilt {DOCS_DIR / 'index.html'} with {len(issues)} issue(s).")
        return 0

    now_cst = dt.datetime.now(CST)
    date_str = args.date or now_cst.strftime("%Y-%m-%d")
    edition, edition_cn = detect_edition(now_cst, args.edition)
    meta = {"date": date_str, "edition": edition, "edition_cn": edition_cn}

    if args.from_json:
        briefing = json.loads(args.from_json.read_text(encoding="utf-8"))
    else:
        search_model = os.environ.get("GEMINI_SEARCH_MODEL", "gemini-2.5-flash-lite").strip() or "gemini-2.5-flash-lite"
        writer_model = os.environ.get("GEMINI_WRITER_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
        briefing = call_two_stage_gemini(now_cst, edition_cn, search_model, writer_model)

    out_path = save_issue_and_rebuild_index(briefing, meta)
    print(f"Published: {out_path}")
    print(f"Index updated: {DOCS_DIR / 'index.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
