"""Generate a twice-daily global briefing using Gemini API + Google Search grounding."""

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


def build_prompt(now_cst: dt.datetime, edition_cn: str) -> str:
    date_str = now_cst.strftime("%Y年%m月%d日")
    time_str = now_cst.strftime("%H:%M")
    window_hint = (
        "过去 14 小时及隔夜全球重要动态" if edition_cn == "早报" else "今日白天至晚间亚欧及全球最新重要动态"
    )
    return f"""你是一名资深国际新闻主编。现在是北京时间 {date_str} {time_str}，请使用 Google Search 实时检索{window_hint}，为用户撰写一期约 25–30 分钟深度阅读体量（总计约 4500–5500 字中文）的《全球深度简报 · {edition_cn}》。

要求：
1. 必须覆盖五大领域：国际局势（world）、财经（finance）、科技/AI（tech）、中国时政（china）、体育（sports）。
2. 所有新闻必须是最近 24 小时内真实发生的最新事件，严格核实事实、人物与数据，严禁编造或使用过时旧闻。
3. 深度专题（deep_dives）挑选本期最具全球或长期影响力的 3 个核心事件，每篇都要有扎实的数据、前因后果脉络、深层连锁反应与后续观察点。
4. 五大领域分版要闻（domains）每个领域提供 2–4 条重要新闻，每条配 1–2 段清晰深入的中文解读，不写空话套话。
5. 只输出一个合法的 JSON 对象（不要包含任何 JSON 之外的解释文字），严格遵循以下 Schema：

{{
  "headline": "本期总标题（串联 2–3 个头号大事，30 字以内）",
  "window_label": "覆盖时间窗口，例如：2026年12月22日 20:00 – 12月23日 10:00（北京时间）",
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
    "world": [
      {{"title": "新闻标题", "paragraphs": ["事实与细节段", "背景或影响分析段"]}}
    ],
    "finance": [
      {{"title": "新闻标题", "paragraphs": ["事实与细节段", "影响分析段"]}}
    ],
    "tech": [
      {{"title": "新闻标题", "paragraphs": ["事实与细节段", "影响分析段"]}}
    ],
    "china": [
      {{"title": "新闻标题", "paragraphs": ["事实与细节段", "政策或意义解读段"]}}
    ],
    "sports": [
      {{"title": "新闻标题", "paragraphs": ["核心赛果或重磅动态", "背景与格局影响"]}}
    ]
  }},
  "next_preview": [
    {{"title": "前瞻主线1", "detail": "接下来 10–14 小时值得盯紧的事件节点"}},
    {{"title": "前瞻主线2", "detail": "具体说明"}},
    {{"title": "前瞻主线3", "detail": "具体说明"}}
  ]
}}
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


def call_gemini(prompt: str, model: str) -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.3,
        ),
    )
    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")
    return extract_json_object(response.text)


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
        model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
        prompt = build_prompt(now_cst, edition_cn)
        print(f"Calling Gemini ({model}) with Google Search for {date_str} {edition_cn}...")
        briefing = call_gemini(prompt, model)

    out_path = save_issue_and_rebuild_index(briefing, meta)
    print(f"Published: {out_path}")
    print(f"Index updated: {DOCS_DIR / 'index.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
