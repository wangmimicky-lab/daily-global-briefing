"""Render magazine-style single-file HTML briefing issues and the archive bookshelf."""

from __future__ import annotations

import html
import json
from typing import Any


DOMAIN_META = {
    "world": {"label": "国际局势", "cls": "d-world", "color": "var(--c-world)", "num": "1"},
    "finance": {"label": "财经市场", "cls": "d-finance", "color": "var(--c-finance)", "num": "2"},
    "tech": {"label": "科技 / AI", "cls": "d-tech", "color": "var(--c-tech)", "num": "3"},
    "china": {"label": "中国时政", "cls": "d-china", "color": "var(--c-china)", "num": "4"},
    "sports": {"label": "体育", "cls": "d-sports", "color": "var(--c-sports)", "num": "5"},
}

BASE_CSS = """
  :root {
    --bg: #FAF8F5;
    --surface: #FFFFFF;
    --surface-soft: #F3EFE8;
    --text: #1F2328;
    --text-secondary: #4B5563;
    --muted: #6B7280;
    --border: #E6E0D6;
    --accent: #9A2A2A;
    --accent-soft: #FBF1F1;
    --shadow: 0 2px 12px rgba(25, 20, 15, 0.04);
    --c-world: #1D4E89;
    --c-finance: #B45309;
    --c-tech: #6D28D9;
    --c-china: #B91C1C;
    --c-sports: #047857;
    --font-sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", "Segoe UI", sans-serif;
    --font-serif: "Songti SC", "Noto Serif SC", "Source Han Serif SC", Georgia, serif;
    --base-size: 16px;
  }
  [data-theme="dark"] {
    --bg: #141619;
    --surface: #1C1F24;
    --surface-soft: #23272E;
    --text: #E6E8EB;
    --text-secondary: #B8C0CC;
    --muted: #8B95A5;
    --border: #2C313A;
    --accent: #E06C6C;
    --accent-soft: rgba(224, 108, 108, 0.12);
    --shadow: 0 2px 16px rgba(0, 0, 0, 0.28);
    --c-world: #60A5FA;
    --c-finance: #FBBF24;
    --c-tech: #A78BFA;
    --c-china: #F87171;
    --c-sports: #34D399;
  }
  [data-size="lg"] { --base-size: 18px; }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; font-size: var(--base-size); }
  body {
    margin: 0; background: var(--bg); color: var(--text);
    font-family: var(--font-sans); line-height: 1.85;
    -webkit-font-smoothing: antialiased;
    transition: background 0.2s ease, color 0.2s ease;
  }
  #progress-bar {
    position: fixed; top: 0; left: 0; height: 3px; width: 0%;
    background: var(--accent); z-index: 1000; transition: width 0.08s linear;
  }
  .topbar {
    position: sticky; top: 0; z-index: 100;
    background: color-mix(in srgb, var(--bg) 88%, transparent);
    backdrop-filter: blur(10px); border-bottom: 1px solid var(--border);
  }
  .topbar-inner {
    max-width: 1120px; margin: 0 auto; padding: 12px 20px;
    display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
  }
  .brand { display: flex; align-items: baseline; gap: 10px; }
  .brand a { text-decoration: none; color: inherit; }
  .brand-title {
    font-family: var(--font-serif); font-weight: 700;
    font-size: 1.05rem; letter-spacing: 0.06em; color: var(--text);
  }
  .brand-meta { font-size: 0.78rem; color: var(--muted); }
  .controls { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .btn {
    appearance: none; border: 1px solid var(--border); background: var(--surface);
    color: var(--text-secondary); font-size: 0.78rem; padding: 6px 12px;
    border-radius: 999px; cursor: pointer; transition: all 0.15s ease;
    font-family: inherit; text-decoration: none; display: inline-flex; align-items: center;
  }
  .btn:hover { border-color: var(--accent); color: var(--accent); }
  .btn.active { background: var(--accent); border-color: var(--accent); color: #fff; }
  .layout {
    max-width: 1120px; margin: 0 auto; padding: 36px 20px 80px;
    display: grid; grid-template-columns: 220px minmax(0, 760px); gap: 48px; align-items: start;
  }
  .toc {
    position: sticky; top: 76px; font-size: 0.82rem;
    border-right: 1px solid var(--border); padding-right: 20px;
  }
  .toc-label {
    font-size: 0.72rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.1em; color: var(--muted); margin: 0 0 12px;
  }
  .toc ul { list-style: none; padding: 0; margin: 0; }
  .toc li { margin-bottom: 6px; }
  .toc a {
    display: block; color: var(--text-secondary); text-decoration: none;
    padding: 4px 8px; border-radius: 6px; border-left: 2px solid transparent;
    transition: all 0.15s ease; line-height: 1.45;
  }
  .toc a:hover { color: var(--text); background: var(--surface-soft); }
  .toc a.active {
    color: var(--accent); border-left-color: var(--accent);
    background: var(--accent-soft); font-weight: 600;
  }
  .toc-sub { padding-left: 12px !important; font-size: 0.78rem; color: var(--muted) !important; }
  .masthead { border-bottom: 2px solid var(--text); padding-bottom: 24px; margin-bottom: 32px; }
  .edition-kicker {
    display: inline-block; font-size: 0.75rem; font-weight: 700;
    letter-spacing: 0.12em; color: var(--accent); margin-bottom: 8px;
  }
  .masthead h1 {
    font-family: var(--font-serif); font-size: 2.05rem; line-height: 1.28;
    margin: 0 0 12px; letter-spacing: 0.02em;
  }
  .masthead-meta { display: flex; flex-wrap: wrap; gap: 14px; font-size: 0.84rem; color: var(--muted); }
  .section-head {
    display: flex; align-items: baseline; justify-content: space-between; gap: 12px;
    border-bottom: 1px solid var(--border); padding-bottom: 10px; margin: 48px 0 22px; flex-wrap: wrap;
  }
  .section-head h2 { font-family: var(--font-serif); font-size: 1.38rem; margin: 0; }
  .section-hint { font-size: 0.8rem; color: var(--muted); }
  .radar-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; }
  .radar-card {
    background: var(--surface); border: 1px solid var(--border); border-top: 3px solid var(--accent);
    border-radius: 10px; padding: 14px 16px; text-decoration: none; color: inherit;
    box-shadow: var(--shadow); transition: transform 0.15s ease, box-shadow 0.15s ease;
    display: flex; flex-direction: column; gap: 6px;
  }
  .radar-card:hover { transform: translateY(-2px); box-shadow: 0 6px 20px rgba(0,0,0,0.08); }
  .radar-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .domain-tag { font-size: 0.72rem; font-weight: 700; letter-spacing: 0.04em; }
  .metric-pill {
    font-size: 0.7rem; font-weight: 600; padding: 2px 8px; border-radius: 999px;
    background: var(--surface-soft); color: var(--text-secondary); white-space: nowrap;
  }
  .radar-title { font-weight: 700; font-size: 0.92rem; line-height: 1.45; }
  .radar-desc { font-size: 0.8rem; color: var(--muted); line-height: 1.5; }
  .d-world { border-top-color: var(--c-world); } .d-world .domain-tag { color: var(--c-world); }
  .d-finance { border-top-color: var(--c-finance); } .d-finance .domain-tag { color: var(--c-finance); }
  .d-tech { border-top-color: var(--c-tech); } .d-tech .domain-tag { color: var(--c-tech); }
  .d-china { border-top-color: var(--c-china); } .d-china .domain-tag { color: var(--c-china); }
  .d-sports { border-top-color: var(--c-sports); } .d-sports .domain-tag { color: var(--c-sports); }
  .deep-article {
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
    padding: 28px 30px; margin-bottom: 28px; box-shadow: var(--shadow);
  }
  .deep-kicker {
    display: flex; align-items: center; gap: 10px; margin-bottom: 10px;
    font-size: 0.76rem; font-weight: 700; color: var(--accent);
  }
  .deep-article h3 { font-family: var(--font-serif); font-size: 1.38rem; line-height: 1.4; margin: 0 0 16px; }
  .summary-box {
    background: var(--surface-soft); border-left: 3px solid var(--accent);
    padding: 12px 16px; border-radius: 0 8px 8px 0; font-size: 0.92rem;
    color: var(--text-secondary); margin-bottom: 20px;
  }
  .deep-sub {
    margin: 20px 0 8px; font-size: 0.96rem; font-weight: 700; color: var(--text);
    display: flex; align-items: center; gap: 8px;
  }
  .deep-sub::before {
    content: ""; display: inline-block; width: 6px; height: 6px;
    border-radius: 50%; background: var(--accent);
  }
  .deep-article p { margin: 0 0 12px; color: var(--text-secondary); }
  .deep-article ul { margin: 8px 0 14px; padding-left: 20px; color: var(--text-secondary); }
  .deep-article li { margin-bottom: 8px; }
  .watch-box {
    margin-top: 18px; padding: 12px 16px; border-radius: 8px;
    background: var(--accent-soft); font-size: 0.88rem; color: var(--text);
  }
  .watch-box strong { color: var(--accent); }
  .filter-bar { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 20px; }
  .domain-block { margin-bottom: 28px; }
  .domain-block.hidden { display: none; }
  .domain-heading { display: flex; align-items: center; gap: 10px; margin: 0 0 14px; font-size: 1.08rem; font-weight: 700; }
  .domain-dot { width: 10px; height: 10px; border-radius: 3px; }
  .news-card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
    padding: 16px 20px; margin-bottom: 12px; box-shadow: var(--shadow);
  }
  .news-card summary {
    list-style: none; cursor: pointer; display: flex; justify-content: space-between;
    align-items: flex-start; gap: 12px; font-weight: 700; font-size: 0.98rem; line-height: 1.5;
  }
  .news-card summary::-webkit-details-marker { display: none; }
  .news-card summary::after {
    content: "▾"; color: var(--muted); font-size: 0.9rem;
    transition: transform 0.15s ease; flex-shrink: 0;
  }
  .news-card[open] summary::after { transform: rotate(180deg); }
  .news-body {
    margin-top: 10px; padding-top: 10px; border-top: 1px dashed var(--border);
    font-size: 0.93rem; color: var(--text-secondary);
  }
  .news-body p { margin: 0 0 10px; }
  .news-body p:last-child { margin-bottom: 0; }
  .preview-box {
    background: var(--surface); border: 1px solid var(--border);
    border-left: 4px solid var(--c-world); border-radius: 12px;
    padding: 22px 26px; box-shadow: var(--shadow);
  }
  .preview-box ol { margin: 10px 0 0; padding-left: 20px; color: var(--text-secondary); }
  .preview-box li { margin-bottom: 8px; }
  footer {
    margin-top: 56px; padding-top: 20px; border-top: 1px solid var(--border);
    font-size: 0.8rem; color: var(--muted); display: flex;
    justify-content: space-between; flex-wrap: wrap; gap: 8px;
  }
  @media (max-width: 960px) {
    .layout { grid-template-columns: 1fr; gap: 0; padding-top: 20px; }
    .toc { display: none; }
    .deep-article { padding: 20px 18px; }
    .masthead h1 { font-size: 1.62rem; }
  }
"""


def _esc(text: Any) -> str:
    return html.escape(str(text or ""), quote=True)


def _render_paragraphs(items: list[str]) -> str:
    return "\n".join(f"<p>{_esc(p)}</p>" for p in items if str(p).strip())


def _render_bullets(items: list[str]) -> str:
    if not items:
        return ""
    lis = "\n".join(f"<li>{_esc(b)}</li>" for b in items if str(b).strip())
    return f"<ul>\n{lis}\n</ul>"


def render_issue_html(briefing: dict[str, Any], meta: dict[str, str]) -> str:
    """Render a full magazine-style HTML page for one morning/evening issue."""
    date_str = meta["date"]
    edition_cn = meta["edition_cn"]
    edition_en = "MORNING BRIEFING" if meta["edition"] == "morning" else "EVENING BRIEFING"
    time_label = "10:00" if meta["edition"] == "morning" else "20:00"
    next_label = "今晚 20:00 晚报前瞻" if meta["edition"] == "morning" else "明早 10:00 早报前瞻"

    headline = _esc(briefing.get("headline", f"{date_str} 全球深度简报"))
    window_label = _esc(briefing.get("window_label", f"{date_str}（北京时间）"))

    # Radar cards
    radar_cards_html = []
    for item in briefing.get("radar", []):
        dk = item.get("domain", "world")
        dmeta = DOMAIN_META.get(dk, DOMAIN_META["world"])
        target = _esc(item.get("target", f"#sec-{dk}"))
        radar_cards_html.append(
            f"""          <a class="radar-card {dmeta['cls']}" href="{target}">
            <div class="radar-top">
              <span class="domain-tag">{dmeta['label']}</span>
              <span class="metric-pill">{_esc(item.get('metric', ''))}</span>
            </div>
            <div class="radar-title">{_esc(item.get('title', ''))}</div>
            <div class="radar-desc">{_esc(item.get('summary', ''))}</div>
          </a>"""
        )

    # Deep dives + TOC items
    deep_toc_html = []
    deep_articles_html = []
    for idx, art in enumerate(briefing.get("deep_dives", []), start=1):
        art_id = f"deep-{idx}"
        short_title = _esc(art.get("short_title") or art.get("title", "")[:18])
        deep_toc_html.append(f'        <li><a href="#{art_id}" class="toc-sub">专题{idx}：{short_title}</a></li>')

        facts_html = _render_paragraphs(art.get("facts", []))
        bg_html = _render_bullets(art.get("background", []))
        impact_html = _render_bullets(art.get("impact", []))
        watch = _esc(art.get("watch", ""))

        deep_articles_html.append(
            f"""        <article class="deep-article" id="{art_id}">
          <div class="deep-kicker">深度专题 0{idx} ｜ {_esc(art.get('kicker', '深度解析'))}</div>
          <h3>{_esc(art.get('title', ''))}</h3>
          <div class="summary-box"><strong>核心提炼：</strong>{_esc(art.get('summary', ''))}</div>
          <div class="deep-sub">核心事实</div>
          {facts_html}
          <div class="deep-sub">背景脉络与动因</div>
          {bg_html}
          <div class="deep-sub">深层连锁反应</div>
          {impact_html}
          <div class="watch-box"><strong>后续观察点：</strong>{watch}</div>
        </article>"""
        )

    # 5 Domain sections
    domains_data = briefing.get("domains", {})
    domain_blocks_html = []
    for dk in ("world", "finance", "tech", "china", "sports"):
        dmeta = DOMAIN_META[dk]
        cards = []
        for news in domains_data.get(dk, []):
            body_html = _render_paragraphs(news.get("paragraphs", []))
            cards.append(
                f"""          <details class="news-card" open>
            <summary>{_esc(news.get('title', ''))}</summary>
            <div class="news-body">
              {body_html}
            </div>
          </details>"""
            )
        domain_blocks_html.append(
            f"""        <div class="domain-block" id="sec-{dk}" data-domain="{dk}">
          <h3 class="domain-heading"><span class="domain-dot" style="background:{dmeta['color']}"></span>{dmeta['num']}. {dmeta['label']}</h3>
{chr(10).join(cards)}
        </div>"""
        )

    # Preview items
    preview_items_html = "\n".join(
        f"            <li><strong>{_esc(p.get('title', ''))}</strong>：{_esc(p.get('detail', ''))}</li>"
        for p in briefing.get("next_preview", [])
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="paper" data-size="md">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>全球深度简报 · {date_str} {edition_cn}</title>
<style>
{BASE_CSS}
</style>
</head>
<body>
  <div id="progress-bar"></div>

  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <a href="../index.html" class="brand-title">全球深度简报</a>
        <span class="brand-meta">{date_str} · {edition_cn} {time_label}</span>
      </div>
      <div class="controls">
        <a class="btn" href="../index.html">← 往期书架</a>
        <button class="btn" id="toggle-collapse">全部折叠</button>
        <button class="btn" id="toggle-size">字号：标准</button>
        <button class="btn" id="toggle-theme">深色模式</button>
      </div>
    </div>
  </header>

  <div class="layout">
    <nav class="toc" aria-label="目录">
      <div class="toc-label">本期目录</div>
      <ul>
        <li><a href="#radar">一、卷首雷达速览</a></li>
        <li><a href="#deep">二、今日深度专题</a></li>
{chr(10).join(deep_toc_html)}
        <li><a href="#sections">三、五大领域要闻</a></li>
        <li><a href="#sec-world" class="toc-sub">1. 国际局势</a></li>
        <li><a href="#sec-finance" class="toc-sub">2. 财经市场</a></li>
        <li><a href="#sec-tech" class="toc-sub">3. 科技 / AI</a></li>
        <li><a href="#sec-china" class="toc-sub">4. 中国时政</a></li>
        <li><a href="#sec-sports" class="toc-sub">5. 体育</a></li>
        <li><a href="#preview">四、{next_label}</a></li>
      </ul>
    </nav>

    <main>
      <section class="masthead">
        <span class="edition-kicker">{edition_en} · CLOUD EDITION</span>
        <h1>{headline}</h1>
        <div class="masthead-meta">
          <span>📅 {date_str} {edition_cn}</span>
          <span>⏱ 预计深度阅读：25–30 分钟</span>
          <span>🌐 覆盖窗口：{window_label}</span>
        </div>
      </section>

      <section id="radar">
        <div class="section-head" style="margin-top: 0;">
          <h2>一、卷首雷达：5 大核心信号</h2>
          <span class="section-hint">点击卡片直达对应板块</span>
        </div>
        <div class="radar-grid">
{chr(10).join(radar_cards_html)}
        </div>
      </section>

      <section id="deep">
        <div class="section-head">
          <h2>二、今日深度专题</h2>
          <span class="section-hint">约 15 分钟 · 聚焦最具长期影响力的核心事件</span>
        </div>
{chr(10).join(deep_articles_html)}
      </section>

      <section id="sections">
        <div class="section-head">
          <h2>三、五大领域分版要闻</h2>
          <span class="section-hint">约 12 分钟 · 支持按领域筛选与点击折叠</span>
        </div>

        <div class="filter-bar" role="tablist" aria-label="领域筛选">
          <button class="btn active" data-filter="all">全部领域</button>
          <button class="btn" data-filter="world">国际局势</button>
          <button class="btn" data-filter="finance">财经市场</button>
          <button class="btn" data-filter="tech">科技 / AI</button>
          <button class="btn" data-filter="china">中国时政</button>
          <button class="btn" data-filter="sports">体育</button>
        </div>

{chr(10).join(domain_blocks_html)}
      </section>

      <section id="preview">
        <div class="section-head">
          <h2>四、{next_label}</h2>
          <span class="section-hint">未来 10–14 小时重点追踪</span>
        </div>
        <div class="preview-box">
          <strong>下期重点关注：</strong>
          <ol>
{preview_items_html}
          </ol>
        </div>
      </section>

      <footer>
        <span>全球深度简报 · 云端自动生成（每天 10:00 / 20:00 北京时间）</span>
        <span>{date_str} {edition_cn}</span>
      </footer>
    </main>
  </div>

<script>
  const savedTheme = localStorage.getItem('briefing-theme');
  if (savedTheme) {{
    document.documentElement.setAttribute('data-theme', savedTheme);
    document.getElementById('toggle-theme').textContent = savedTheme === 'dark' ? '纸质模式' : '深色模式';
  }}
  const savedSize = localStorage.getItem('briefing-size');
  if (savedSize) {{
    document.documentElement.setAttribute('data-size', savedSize);
    document.getElementById('toggle-size').textContent = savedSize === 'lg' ? '字号：偏大' : '字号：标准';
  }}

  const progressBar = document.getElementById('progress-bar');
  window.addEventListener('scroll', () => {{
    const h = document.documentElement;
    const denom = Math.max(1, h.scrollHeight - h.clientHeight);
    progressBar.style.width = Math.min(100, Math.max(0, (h.scrollTop / denom) * 100)) + '%';
  }}, {{ passive: true }});

  document.getElementById('toggle-theme').addEventListener('click', (e) => {{
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'paper' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('briefing-theme', next);
    e.target.textContent = next === 'dark' ? '纸质模式' : '深色模式';
  }});

  document.getElementById('toggle-size').addEventListener('click', (e) => {{
    const next = document.documentElement.getAttribute('data-size') === 'lg' ? 'md' : 'lg';
    document.documentElement.setAttribute('data-size', next);
    localStorage.setItem('briefing-size', next);
    e.target.textContent = next === 'lg' ? '字号：偏大' : '字号：标准';
  }});

  let allOpen = true;
  document.getElementById('toggle-collapse').addEventListener('click', (e) => {{
    allOpen = !allOpen;
    document.querySelectorAll('.news-card').forEach(d => d.open = allOpen);
    e.target.textContent = allOpen ? '全部折叠' : '全部展开';
  }});

  const filterBtns = document.querySelectorAll('[data-filter]');
  const domainBlocks = document.querySelectorAll('.domain-block');
  filterBtns.forEach(btn => {{
    btn.addEventListener('click', () => {{
      filterBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const target = btn.getAttribute('data-filter');
      domainBlocks.forEach(block => {{
        block.classList.toggle('hidden', target !== 'all' && block.getAttribute('data-domain') !== target);
      }});
    }});
  }});

  const tocLinks = document.querySelectorAll('.toc a');
  const observedIds = Array.from(tocLinks).map(a => a.getAttribute('href').slice(1));
  const observer = new IntersectionObserver(entries => {{
    entries.forEach(entry => {{
      if (entry.isIntersecting) {{
        tocLinks.forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + entry.target.id));
      }}
    }});
  }}, {{ rootMargin: '-20% 0px -70% 0px' }});
  observedIds.forEach(id => {{
    const el = document.getElementById(id);
    if (el) observer.observe(el);
  }});
</script>
</body>
</html>
"""


def render_index_html(issues: list[dict[str, Any]]) -> str:
    """Render a clean, scalable bookshelf (docs/index.html) with date grouping, month filter, search & pagination."""
    latest_html = ""
    if issues:
        top = issues[0]
        tags = "".join(f'<span class="metric-pill">{_esc(t)}</span>' for t in top.get("tags", [])[:5])
        latest_html = f"""
        <section class="hero-issue">
          <div class="edition-kicker">最新一期 · {_esc(top['date'])} {_esc(top['edition_cn'])}</div>
          <h2><a href="issues/{_esc(top['filename'])}">{_esc(top['headline'])}</a></h2>
          <div class="hero-tags">{tags}</div>
          <a class="read-btn" href="issues/{_esc(top['filename'])}">立即阅读本期（约 30 分钟） →</a>
        </section>"""
    else:
        latest_html = '<section class="hero-issue"><h2>暂无已发布的简报</h2><p>请前往 GitHub Actions 手动触发一次运行，或等待北京时间 10:00 / 20:00 自动生成。</p></section>'

    # Safely serialize issues for client-side filtering/grouping/pagination
    issues_json_safe = json.dumps(issues, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="paper">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>全球深度简报 · 往期书架</title>
<style>
{BASE_CSS}
  .shelf-wrap {{ max-width: 860px; margin: 0 auto; padding: 32px 20px 80px; }}
  .hero-issue {{
    background: var(--surface); border: 1px solid var(--border);
    border-top: 4px solid var(--accent); border-radius: 14px;
    padding: 26px 28px; box-shadow: var(--shadow); margin-bottom: 36px;
  }}
  .hero-issue h2 {{
    font-family: var(--font-serif); font-size: 1.58rem; line-height: 1.4; margin: 4px 0 14px;
  }}
  .hero-issue h2 a {{ color: inherit; text-decoration: none; }}
  .hero-issue h2 a:hover {{ color: var(--accent); }}
  .hero-tags {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }}
  .read-btn {{
    display: inline-block; background: var(--accent); color: #fff;
    text-decoration: none; padding: 9px 20px; border-radius: 999px;
    font-size: 0.88rem; font-weight: 600;
  }}
  .read-btn:hover {{ opacity: 0.9; }}

  /* Compact Archive Toolbar */
  .archive-toolbar {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
    margin-bottom: 18px;
  }}
  .search-input {{
    flex: 1 1 220px; min-width: 180px;
    border: 1px solid var(--border); background: var(--surface); color: var(--text);
    padding: 7px 14px; border-radius: 999px; font-size: 0.85rem; font-family: inherit;
    outline: none; transition: border-color 0.15s ease;
  }}
  .search-input:focus {{ border-color: var(--accent); }}
  .month-select {{
    border: 1px solid var(--border); background: var(--surface); color: var(--text);
    padding: 7px 12px; border-radius: 999px; font-size: 0.82rem; font-family: inherit;
    cursor: pointer; outline: none;
  }}
  .edition-tabs {{ display: inline-flex; gap: 4px; }}

  /* Date-Grouped Compact Timeline List */
  .day-list {{
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 12px; overflow: hidden; box-shadow: var(--shadow);
  }}
  .day-row {{
    display: grid; grid-template-columns: 126px minmax(0, 1fr);
    gap: 16px; padding: 14px 20px; border-bottom: 1px solid var(--border);
    align-items: start;
  }}
  .day-row:last-child {{ border-bottom: none; }}
  .day-date {{
    font-size: 0.84rem; font-weight: 700; color: var(--text);
    padding-top: 3px; line-height: 1.4;
  }}
  .day-weekday {{
    display: block; font-size: 0.74rem; font-weight: 400; color: var(--muted);
  }}
  .day-items {{ display: flex; flex-direction: column; gap: 8px; }}
  .issue-link {{
    display: flex; align-items: baseline; gap: 10px;
    text-decoration: none; color: var(--text);
    padding: 4px 8px; margin: -4px -8px; border-radius: 8px;
    transition: background 0.12s ease, color 0.12s ease;
    line-height: 1.5; font-size: 0.94rem;
  }}
  .issue-link:hover {{ background: var(--surface-soft); color: var(--accent); }}
  .badge-morning, .badge-evening {{
    flex-shrink: 0; font-size: 0.72rem; font-weight: 700;
    padding: 1px 8px; border-radius: 999px; letter-spacing: 0.03em;
  }}
  .badge-morning {{ background: rgba(180, 83, 9, 0.12); color: var(--c-finance); }}
  .badge-evening {{ background: rgba(29, 78, 137, 0.12); color: var(--c-world); }}
  .issue-headline {{ font-weight: 500; }}
  .empty-state {{
    padding: 36px 20px; text-align: center; color: var(--muted); font-size: 0.9rem;
  }}
  .load-more-wrap {{ text-align: center; margin-top: 16px; }}
  @media (max-width: 640px) {{
    .day-row {{ grid-template-columns: 1fr; gap: 6px; padding: 14px 16px; }}
    .day-weekday {{ display: inline; margin-left: 6px; }}
    .hero-issue {{ padding: 20px 18px; }}
    .hero-issue h2 {{ font-size: 1.35rem; }}
  }}
</style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <span class="brand-title">全球深度简报</span>
        <span class="brand-meta">每天 10:00 · 20:00 准点更新</span>
      </div>
      <div class="controls">
        <button class="btn" id="toggle-theme">深色模式</button>
      </div>
    </div>
  </header>

  <main class="shelf-wrap">
    <section class="masthead">
      <span class="edition-kicker">PERSONAL EDITORIAL BRIEFING</span>
      <h1>远离算法噪音，每天两次读懂全球大事</h1>
      <div class="masthead-meta">
        <span>🌐 国际局势 · 财经 · 科技/AI · 中国时政 · 体育</span>
        <span>⏱ 每期约 25–30 分钟深度阅读</span>
      </div>
    </section>

    {latest_html}

    <div class="section-head" style="margin-top: 32px;">
      <h2>往期归档</h2>
      <span class="section-hint" id="archive-count">共 {len(issues)} 期</span>
    </div>

    <div class="archive-toolbar">
      <input type="search" id="search-input" class="search-input" placeholder="搜索往期标题或关键词…" />
      <select id="month-select" class="month-select" aria-label="按月份筛选"></select>
      <div class="edition-tabs" role="tablist" aria-label="期次筛选">
        <button class="btn active" data-ed="all">全部</button>
        <button class="btn" data-ed="morning">早报</button>
        <button class="btn" data-ed="evening">晚报</button>
      </div>
    </div>

    <div id="day-list" class="day-list"></div>
    <div id="load-more-wrap" class="load-more-wrap"></div>

    <footer>
      <span>由云端定时任务 + Gemini 自动驱动，电脑关机亦准时更新</span>
      <span>建议手机浏览器收藏本页</span>
    </footer>
  </main>

<script>
  const ALL_ISSUES = {issues_json_safe};
  const WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
  const PAGE_DAYS = 10;

  let activeMonth = '';
  let activeEdition = 'all';
  let searchQuery = '';
  let visibleDays = PAGE_DAYS;

  const monthSelect = document.getElementById('month-select');
  const searchInput = document.getElementById('search-input');
  const dayListEl = document.getElementById('day-list');
  const loadMoreEl = document.getElementById('load-more-wrap');
  const countEl = document.getElementById('archive-count');

  // Populate month dropdown (default to latest month so long archives stay compact)
  const months = Array.from(new Set(ALL_ISSUES.map(i => (i.date || '').slice(0, 7)).filter(Boolean))).sort().reverse();
  if (months.length > 0) {{
    activeMonth = months[0];
    months.forEach(m => {{
      const opt = document.createElement('option');
      opt.value = m;
      const [y, mo] = m.split('-');
      opt.textContent = `${{y}}年${{parseInt(mo, 10)}}月`;
      monthSelect.appendChild(opt);
    }});
    const allOpt = document.createElement('option');
    allOpt.value = 'all';
    allOpt.textContent = '全部月份';
    monthSelect.appendChild(allOpt);
    monthSelect.value = activeMonth;
  }} else {{
    const allOpt = document.createElement('option');
    allOpt.value = 'all';
    allOpt.textContent = '全部月份';
    monthSelect.appendChild(allOpt);
  }}

  function escHtml(s) {{
    return String(s || '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
  }}

  function formatDay(dateStr) {{
    const parts = (dateStr || '').split('-').map(Number);
    if (parts.length !== 3) return {{ md: dateStr, wk: '' }};
    const d = new Date(parts[0], parts[1] - 1, parts[2]);
    return {{
      md: `${{parts[1]}}月${{parts[2]}}日`,
      wk: `${{parts[0]}} · ${{WEEKDAYS[d.getDay()] || ''}}`
    }};
  }}

  function renderArchive() {{
    const q = searchQuery.trim().toLowerCase();
    const filtered = ALL_ISSUES.filter(item => {{
      if (activeEdition !== 'all' && item.edition !== activeEdition) return false;
      // When searching, search across all months; otherwise respect selected month
      if (!q && activeMonth && activeMonth !== 'all' && !(item.date || '').startsWith(activeMonth)) return false;
      if (q) {{
        const hay = `${{item.headline || ''}} ${{(item.tags || []).join(' ')}} ${{item.date || ''}}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }}
      return true;
    }});

    countEl.textContent = q || activeEdition !== 'all' || activeMonth !== 'all'
      ? `匹配 ${{filtered.length}} 期（总计 ${{ALL_ISSUES.length}} 期）`
      : `共 ${{ALL_ISSUES.length}} 期`;

    if (filtered.length === 0) {{
      dayListEl.innerHTML = '<div class="empty-state">没有找到符合条件的简报</div>';
      loadMoreEl.innerHTML = '';
      return;
    }}

    // Group by date descending
    const dayMap = new Map();
    for (const item of filtered) {{
      const d = item.date || '未知日期';
      if (!dayMap.has(d)) dayMap.set(d, []);
      dayMap.get(d).push(item);
    }}
    const days = Array.from(dayMap.entries()).sort((a, b) => b[0].localeCompare(a[0]));
    const shownDays = days.slice(0, visibleDays);

    dayListEl.innerHTML = shownDays.map(([dateStr, items]) => {{
      // Sort morning first, evening second (or evening first? Evening on top shows latest first)
      items.sort((a, b) => (b.edition === 'evening' ? 1 : 0) - (a.edition === 'evening' ? 1 : 0));
      const f = formatDay(dateStr);
      const linksHtml = items.map(it => {{
        const badgeCls = it.edition === 'evening' ? 'badge-evening' : 'badge-morning';
        return `<a class="issue-link" href="issues/${{escHtml(it.filename)}}">
          <span class="${{badgeCls}}">${{escHtml(it.edition_cn || (it.edition === 'evening' ? '晚报' : '早报'))}}</span>
          <span class="issue-headline">${{escHtml(it.headline)}}</span>
        </a>`;
      }}).join('');
      return `<div class="day-row">
        <div class="day-date">${{escHtml(f.md)}}<span class="day-weekday">${{escHtml(f.wk)}}</span></div>
        <div class="day-items">${{linksHtml}}</div>
      </div>`;
    }}).join('');

    const remaining = days.length - shownDays.length;
    if (remaining > 0) {{
      loadMoreEl.innerHTML = `<button class="btn" id="load-more-btn">展开更早日期（还有 ${{remaining}} 天）</button>`;
      document.getElementById('load-more-btn').addEventListener('click', () => {{
        visibleDays += PAGE_DAYS;
        renderArchive();
      }});
    }} else {{
      loadMoreEl.innerHTML = '';
    }}
  }}

  monthSelect.addEventListener('change', () => {{
    activeMonth = monthSelect.value;
    visibleDays = PAGE_DAYS;
    renderArchive();
  }});

  searchInput.addEventListener('input', () => {{
    searchQuery = searchInput.value;
    visibleDays = PAGE_DAYS;
    renderArchive();
  }});

  document.querySelectorAll('[data-ed]').forEach(btn => {{
    btn.addEventListener('click', () => {{
      document.querySelectorAll('[data-ed]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      activeEdition = btn.getAttribute('data-ed');
      visibleDays = PAGE_DAYS;
      renderArchive();
    }});
  }});

  renderArchive();

  const savedTheme = localStorage.getItem('briefing-theme');
  if (savedTheme) {{
    document.documentElement.setAttribute('data-theme', savedTheme);
    document.getElementById('toggle-theme').textContent = savedTheme === 'dark' ? '纸质模式' : '深色模式';
  }}
  document.getElementById('toggle-theme').addEventListener('click', (e) => {{
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'paper' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('briefing-theme', next);
    e.target.textContent = next === 'dark' ? '纸质模式' : '深色模式';
  }});
</script>
</body>
</html>
"""
