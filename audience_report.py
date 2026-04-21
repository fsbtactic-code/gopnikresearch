#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audience_report.py
Builds a beautiful HTML audience report from multiple Telegram user JSON files.

Usage:
    python audience_report.py <folder_or_files...> [--out report.html] [--top N] [--open]
"""

import sys, io, subprocess, json, os, argparse, math, html as html_lib, webbrowser
from pathlib import Path
from datetime import datetime

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

SCRIPT_DIR   = Path(__file__).parent
DIGEST_SCRIPT = SCRIPT_DIR / 'audience_digest.py'

# ── Helpers ────────────────────────────────────────────────────────────────────

def run_digest(paths: list, top: int = 0) -> dict:
    # If single folder — pass folder; if multiple files — pass each file
    if len(paths) == 1 and Path(paths[0]).is_dir():
        cmd = [sys.executable, str(DIGEST_SCRIPT), paths[0]]
    else:
        cmd = [sys.executable, str(DIGEST_SCRIPT)] + paths
    if top:
        cmd += ['--top', str(top)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
    if r.returncode not in (0, 1):  # digest exits 1 on stderr quirk
        pass
    try:
        return json.loads(r.stdout)
    except Exception as e:
        print(f"[audience-report] Digest parse error: {e}", file=sys.stderr)
        print(r.stderr[:500], file=sys.stderr)
        sys.exit(1)

def day_ru(d):
    return {'Monday':'Пн','Tuesday':'Вт','Wednesday':'Ср',
            'Thursday':'Чт','Friday':'Пт','Saturday':'Сб','Sunday':'Вс'}.get(d, d)

def infer_tz(peak_hours: dict) -> tuple:
    if not peak_hours:
        return 3, "UTC+3"
    top_hour = int(max(peak_hours, key=peak_hours.get))
    offset = round(13 - top_hour)
    offset = max(-12, min(14, offset))
    names = {0:'UTC+0 (London)',1:'UTC+1',2:'UTC+2 (Kyiv)',3:'UTC+3 (Moscow)',
             4:'UTC+4',5:'UTC+5',6:'UTC+6',7:'UTC+7',8:'UTC+8 (Beijing)'}
    return offset, names.get(offset, f'UTC+{offset:+d}')

def word_cloud(words: dict, n=35) -> str:
    items = list(words.items())[:n]
    if not items: return ''
    mx = items[0][1]
    pal = ['#a78bfa','#60a5fa','#34d399','#f472b6','#fb923c','#fbbf24','#e879f9','#38bdf8']
    out = []
    for w, f in items:
        r = f / mx
        out.append(f'<span style="font-size:{int(11+r*24)}px;font-weight:{400+int(r*300)};'
                   f'color:{pal[hash(w)%len(pal)]};margin:3px 5px;display:inline-block;'
                   f'opacity:{0.5+r*0.5:.2f}" title="{f}">{html_lib.escape(w)}</span>')
    return ''.join(out)

def donut_svg(cats: dict, cx=90, cy=90, r=62, sw=24) -> str:
    items = [(k,v) for k,v in cats.items() if v > 0]
    total = sum(v for _,v in items)
    if not total: return ''
    pal = ['#a78bfa','#60a5fa','#34d399','#f472b6','#fb923c','#fbbf24','#94a3b8','#e879f9']
    circ = 2*math.pi*r
    segs, legs, cum = [], [], 0
    for i,(cat,val) in enumerate(items[:8]):
        pct = val/total
        dash, gap = pct*circ, circ - pct*circ
        color = pal[i%len(pal)]
        segs.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" '
                    f'stroke-width="{sw}" stroke-dasharray="{dash:.2f} {gap:.2f}" '
                    f'transform="rotate({-90+cum*360:.1f} {cx} {cy})" opacity=".9">'
                    f'<title>{cat}: {val} ({pct*100:.1f}%)</title></circle>')
        cum += pct
        legs.append(f'<div class="leg-item"><span class="leg-dot" style="background:{color}"></span>'
                    f'<span class="leg-cat">{html_lib.escape(cat)}</span>'
                    f'<span class="leg-pct">{int(pct*100)}%</span></div>')
    return (f'<div class="donut-wrap"><svg width="180" height="180" viewBox="0 0 180 180">'
            f'{"".join(segs)}'
            f'<text x="{cx}" y="{cy-6}" text-anchor="middle" fill="white" font-size="13" '
            f'font-family="Inter,sans-serif" font-weight="600">{total}</text>'
            f'<text x="{cx}" y="{cy+10}" text-anchor="middle" fill="#94a3b8" font-size="9" '
            f'font-family="Inter,sans-serif">чатов</text>'
            f'</svg><div class="donut-legend">{"".join(legs)}</div></div>')

def user_cards(profiles: list) -> str:
    if not profiles: return ''
    pal = ['#a78bfa','#60a5fa','#34d399','#f472b6','#fb923c']
    cards = []
    for i, p in enumerate(profiles):
        uid   = p.get('user_id','?')
        msgs  = p.get('total_messages', 0)
        txt   = p.get('text_messages', 0)
        rr    = p.get('reply_rate_pct', 0)
        peak  = p.get('peak_hour_utc', '?')
        chats = p.get('unique_chats', 0)
        avg   = p.get('avg_msg_length', 0)
        sigs  = p.get('signals', {})
        top_w = list(p.get('top_words', {}).keys())[:5]
        color = pal[i % len(pal)]
        badges = []
        if sigs.get('is_self_promoter'):   badges.append('📢 Промоутер')
        if sigs.get('uses_profanity'):     badges.append('🔥 Мат')
        if sigs.get('high_volume_user'):   badges.append('⚡ Высокая акт.')
        bdg = ''.join(f'<span class="ubadge" style="border-color:{color}40">{b}</span>' for b in badges)
        words_html = ''.join(f'<span class="uword">{html_lib.escape(w)}</span>' for w in top_w)
        cards.append(f'''
        <div class="ucard" style="border-top:3px solid {color}">
          <div class="ucard-id" style="color:{color}">ID: {uid}</div>
          <div class="ucard-stats">
            <div class="ust"><span class="ust-v">{msgs}</span><span class="ust-l">сообщений</span></div>
            <div class="ust"><span class="ust-v">{rr}%</span><span class="ust-l">reply rate</span></div>
            <div class="ust"><span class="ust-v">{chats}</span><span class="ust-l">чатов</span></div>
            <div class="ust"><span class="ust-v">{int(avg)}</span><span class="ust-l">ср. длина</span></div>
          </div>
          <div class="ucard-badges">{bdg}</div>
          <div class="ucard-words">{words_html}</div>
        </div>''')
    return ''.join(cards)

def domain_bars(domains: dict) -> str:
    if not domains: return ''
    mx = max(domains.values())
    rows = []
    pal = ['#a78bfa','#60a5fa','#34d399','#f472b6','#fb923c','#fbbf24']
    for i,(d,v) in enumerate(list(domains.items())[:8]):
        pct = int(v/mx*100)
        color = pal[i%len(pal)]
        rows.append(f'<div class="dbar-row">'
                    f'<span class="dbar-name">{html_lib.escape(d)}</span>'
                    f'<div class="dbar-track"><div class="dbar-fill" style="width:{pct}%;background:{color}"></div></div>'
                    f'<span class="dbar-cnt">{v}</span></div>')
    return ''.join(rows)

def seg_cards(segs: dict, total: int) -> str:
    items = [
        ('📢', 'Самопромоутеры', segs.get('self_promoters_pct', 0), '#a78bfa',
         'Активно рассылают питчи. Острая боль — нехватка клиентов.'),
        ('🔥', 'С неформальной речью', segs.get('profanity_users_pct', 0), '#f472b6',
         'Реагируют на живой тон. Официальный стиль отталкивает.'),
        ('⚡', 'Высокообъёмные', segs.get('high_volume_pct', 0), '#34d399',
         'Много пишут — высокая вовлечённость в Telegram-среду.'),
        ('👂', 'Отвечающие (listener)', segs.get('mostly_repliers_pct', 0), '#60a5fa',
         'Больше слушают чем говорят. Потенциальные тихие покупатели.'),
    ]
    out = []
    for icon, name, pct, color, desc in items:
        w = int(pct) if pct else 0
        out.append(f'''<div class="seg-card">
          <div class="seg-header">
            <span class="seg-icon">{icon}</span>
            <span class="seg-name">{name}</span>
            <span class="seg-pct" style="color:{color}">{pct:.0f}%</span>
          </div>
          <div class="seg-bar-track"><div class="seg-bar" style="width:{w}%;background:{color}"></div></div>
          <div class="seg-desc">{desc}</div>
        </div>''')
    return ''.join(out)

# ── Main HTML builder ──────────────────────────────────────────────────────────

def build_html(digest: dict, source_label: str) -> str:
    summ  = digest.get('audience_summary', {})
    bseg  = digest.get('behavioral_segments', {})
    clust = digest.get('primary_interest_clusters', {})
    ceng  = digest.get('content_engagement', {})
    actp  = digest.get('activity_patterns', {})
    users = digest.get('per_user_profiles', [])

    n_users = summ.get('total_users_analyzed', len(users))
    avg_msg = summ.get('avg_messages_per_user', 0)
    med_msg = summ.get('median_messages_per_user', 0)
    avg_rr  = summ.get('avg_reply_rate_pct', 0)
    avg_len = summ.get('avg_message_length_chars', 0)
    avg_chats = summ.get('avg_unique_chats_per_user', 0)

    peak_hours = actp.get('peak_hours_utc', {})
    offset, tz_name = infer_tz(peak_hours)

    domains     = ceng.get('top_domains_shared', {})
    top_words   = ceng.get('top_50_collective_words', {})
    chat_cats   = ceng.get('top_chat_categories_by_presence', {})

    gen_at = datetime.now().strftime('%d.%m.%Y %H:%M')
    src    = html_lib.escape(source_label)

    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>🍌 Banana Audience — {src}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
<style>
:root {{
  --bg:#050310;--border:rgba(255,255,255,.08);--accent:#a78bfa;--accent2:#60a5fa;
  --accent3:#f472b6;--accent4:#34d399;--text:#e2e8f0;--muted:#64748b;
  --card:rgba(12,8,28,.75);
}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:'Inter',sans-serif;background:var(--bg);color:var(--text);line-height:1.6}}
body::before{{content:'';position:fixed;inset:0;pointer-events:none;z-index:0;
  background:radial-gradient(ellipse 70% 45% at 15% 10%,rgba(167,139,250,.14) 0%,transparent 60%),
             radial-gradient(ellipse 55% 35% at 85% 85%,rgba(96,165,250,.11) 0%,transparent 50%),
             radial-gradient(ellipse 40% 25% at 55% 50%,rgba(244,114,182,.07) 0%,transparent 60%)}}
.wrap{{position:relative;z-index:1;max-width:1120px;margin:0 auto;padding:32px 20px 60px}}

/* Header */
.header{{text-align:center;margin-bottom:40px}}
.hbadge{{display:inline-block;background:rgba(167,139,250,.15);border:1px solid rgba(167,139,250,.3);
  color:var(--accent);font-size:12px;font-weight:600;padding:4px 14px;border-radius:20px;
  margin-bottom:16px;letter-spacing:.5px}}
.header h1{{font-size:clamp(22px,3.5vw,40px);font-weight:800;
  background:linear-gradient(135deg,#a78bfa,#60a5fa,#f472b6);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:8px}}
.header .sub{{color:var(--muted);font-size:14px}}
.header .sub b{{color:var(--text)}}

/* Stat grid */
.stat-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin-bottom:30px}}
.stat-card{{background:var(--card);border:1px solid var(--border);border-radius:16px;
  padding:18px;text-align:center;backdrop-filter:blur(12px);transition:transform .2s}}
.stat-card:hover{{transform:translateY(-3px)}}
.stat-icon{{font-size:22px;margin-bottom:6px}}
.stat-val{{font-size:26px;font-weight:800;color:var(--accent);line-height:1}}
.stat-lbl{{font-size:11px;color:var(--muted);margin-top:4px}}

/* Sections */
.section{{margin-bottom:34px}}
.stitle{{font-size:17px;font-weight:700;margin-bottom:16px;display:flex;align-items:center;gap:10px}}
.stitle::after{{content:'';flex:1;height:1px;background:var(--border)}}

/* 2-col */
.two{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
@media(max-width:640px){{.two{{grid-template-columns:1fr}}}}
.three{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px}}
@media(max-width:700px){{.three{{grid-template-columns:1fr}}}}

/* Card */
.card{{background:var(--card);border:1px solid var(--border);border-radius:16px;
  padding:22px;backdrop-filter:blur(12px)}}
.ctitle{{font-size:12px;font-weight:600;color:var(--muted);text-transform:uppercase;
  letter-spacing:.6px;margin-bottom:14px}}

/* Segments */
.seg-card{{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:18px}}
.seg-header{{display:flex;align-items:center;gap:8px;margin-bottom:8px}}
.seg-icon{{font-size:20px}}
.seg-name{{flex:1;font-size:14px;font-weight:600}}
.seg-pct{{font-size:18px;font-weight:800}}
.seg-bar-track{{height:5px;background:rgba(255,255,255,.07);border-radius:3px;margin-bottom:8px}}
.seg-bar{{height:100%;border-radius:3px}}
.seg-desc{{font-size:12px;color:var(--muted)}}

/* User cards */
.user-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}}
.ucard{{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:20px;
  backdrop-filter:blur(12px)}}
.ucard-id{{font-size:12px;font-weight:700;margin-bottom:12px;letter-spacing:.5px}}
.ucard-stats{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:12px}}
.ust{{text-align:center;background:rgba(255,255,255,.03);border-radius:8px;padding:8px 4px}}
.ust-v{{display:block;font-size:18px;font-weight:800;color:var(--text)}}
.ust-l{{font-size:10px;color:var(--muted)}}
.ucard-badges{{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:10px}}
.ubadge{{font-size:11px;padding:2px 8px;border-radius:12px;border:1px solid;color:var(--text)}}
.ucard-words{{display:flex;flex-wrap:wrap;gap:4px}}
.uword{{background:rgba(167,139,250,.1);border-radius:6px;padding:2px 8px;font-size:11px;
  color:var(--accent)}}

/* Domain bars */
.dbar-row{{display:flex;align-items:center;gap:10px;padding:6px 0;border-bottom:1px solid var(--border)}}
.dbar-row:last-child{{border-bottom:none}}
.dbar-name{{font-size:12px;color:var(--muted);width:130px;flex-shrink:0}}
.dbar-track{{flex:1;height:6px;background:rgba(255,255,255,.07);border-radius:3px}}
.dbar-fill{{height:100%;border-radius:3px}}
.dbar-cnt{{font-size:12px;font-weight:700;color:var(--text);width:35px;text-align:right}}

/* Word cloud */
.word-cloud{{background:var(--card);border:1px solid var(--border);border-radius:16px;
  padding:22px;line-height:2.4}}

/* Donut */
.donut-wrap{{display:flex;align-items:center;gap:24px}}
.donut-legend{{display:flex;flex-direction:column;gap:8px;flex:1}}
.leg-item{{display:flex;align-items:center;gap:8px;font-size:12px}}
.leg-dot{{width:10px;height:10px;border-radius:50%;flex-shrink:0}}
.leg-cat{{flex:1}}
.leg-pct{{color:var(--accent);font-weight:600}}

/* Metric rows */
.mrow{{display:flex;align-items:center;gap:12px;padding:9px 0;border-bottom:1px solid var(--border)}}
.mrow:last-child{{border-bottom:none}}
.mlbl{{font-size:13px;color:var(--muted);flex:1}}
.mval{{font-size:14px;font-weight:700}}

/* AI section */
.ai-card{{background:linear-gradient(135deg,rgba(167,139,250,.06),rgba(96,165,250,.04));
  border:1px solid rgba(167,139,250,.18);border-radius:16px;padding:22px;margin-bottom:16px}}
.ai-card h3{{font-size:15px;font-weight:700;color:var(--accent);margin-bottom:12px;
  display:flex;align-items:center;gap:8px}}
.ai-card p,.ai-card li{{font-size:13px;line-height:1.8;color:var(--text);margin-bottom:8px}}
.ai-card ul{{padding-left:20px}}
.ai-card strong{{color:var(--accent3)}}
.ai-card em{{color:var(--accent4);font-style:normal;font-weight:600}}
.ai-verdict{{background:linear-gradient(135deg,rgba(52,211,153,.08),rgba(96,165,250,.06));
  border:1px solid rgba(52,211,153,.25);border-radius:16px;padding:24px;margin-top:20px}}
.ai-verdict h3{{font-size:16px;font-weight:800;margin-bottom:12px;
  background:linear-gradient(135deg,#34d399,#60a5fa);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent}}
.ai-verdict p{{font-size:14px;line-height:1.8}}

/* Footer */
.footer{{text-align:center;color:var(--muted);font-size:12px;margin-top:40px;
  padding-top:20px;border-top:1px solid var(--border)}}
</style>
</head>
<body>
<div class="wrap">

<div class="header">
  <div class="hbadge">🍌 BANANA AUDIENCE REPORT</div>
  <h1>Анализ аудитории</h1>
  <p class="sub">Источник: <b>{src}</b> &nbsp;·&nbsp; Пользователей: <b>{n_users}</b> &nbsp;·&nbsp; Сгенерировано: <b>{gen_at}</b></p>
</div>

<!-- STAT CARDS -->
<div class="stat-grid">
  <div class="stat-card"><div class="stat-icon">👥</div><div class="stat-val">{n_users}</div><div class="stat-lbl">Пользователей</div></div>
  <div class="stat-card"><div class="stat-icon">💬</div><div class="stat-val">{int(avg_msg)}</div><div class="stat-lbl">Ср. сообщений</div></div>
  <div class="stat-card"><div class="stat-icon">📊</div><div class="stat-val">{int(med_msg)}</div><div class="stat-lbl">Медиана сообщ.</div></div>
  <div class="stat-card"><div class="stat-icon">🔁</div><div class="stat-val">{avg_rr:.1f}%</div><div class="stat-lbl">Ср. reply rate</div></div>
  <div class="stat-card"><div class="stat-icon">📏</div><div class="stat-val">{int(avg_len)}</div><div class="stat-lbl">Ср. длина сообщ.</div></div>
  <div class="stat-card"><div class="stat-icon">🌐</div><div class="stat-val">{int(avg_chats)}</div><div class="stat-lbl">Ср. чатов/чел</div></div>
</div>

<!-- BEHAVIORAL SEGMENTS -->
<div class="section">
  <div class="stitle">🎭 Поведенческие сегменты</div>
  <div class="two" style="grid-template-columns:1fr 1fr">
    {seg_cards(bseg, n_users)}
  </div>
</div>

<!-- USER PROFILES -->
<div class="section">
  <div class="stitle">👤 Профили пользователей</div>
  <div class="user-grid">{user_cards(users)}</div>
</div>

<!-- CHATS + DOMAINS -->
<div class="section">
  <div class="stitle">🗂️ Чаты и платформы</div>
  <div class="two">
    <div class="card">
      <div class="ctitle">КАТЕГОРИИ ЧАТОВ</div>
      {donut_svg(chat_cats)}
    </div>
    <div class="card">
      <div class="ctitle">ТОП ДОМЕНОВ</div>
      {domain_bars(domains)}
    </div>
  </div>
</div>

<!-- WORD CLOUD -->
<div class="section">
  <div class="stitle">☁️ Коллективное облако слов</div>
  <div class="word-cloud">
    <div class="ctitle" style="margin-bottom:12px">ТОП-35 СЛОВ АУДИТОРИИ</div>
    {word_cloud(top_words)}
  </div>
</div>

<!-- AI ANALYSIS PLACEHOLDER -->
<div class="section" id="ai-analysis">
  <div class="stitle">🔬 Глубокий AI-анализ <span style="font-size:13px;color:var(--muted);font-weight:400">(powered by Claude)</span></div>
  <div class="ai-placeholder" style="text-align:center;padding:40px;color:var(--muted);font-size:14px">
    ⏳ AI-анализ будет вставлен сюда...
  </div>
</div>
<!-- /AI_ANALYSIS_PLACEHOLDER -->

<div class="footer">🍌 Banana Audience · Сгенерировано {gen_at} · {src}</div>
</div>
</body>
</html>"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('paths', nargs='+', help='Folder or list of JSON files')
    parser.add_argument('--out', default=None)
    parser.add_argument('--top', type=int, default=0)
    parser.add_argument('--open', dest='auto_open', action='store_true')
    args = parser.parse_args()

    print('[banana-audience] Running digest...', file=sys.stderr)
    digest = run_digest(args.paths, args.top)

    label = ', '.join(Path(p).name for p in args.paths[:3])
    if len(args.paths) > 3: label += f' +{len(args.paths)-3}'

    print('[banana-audience] Building HTML...', file=sys.stderr)
    content = build_html(digest, label)

    if args.out:
        out = Path(args.out)
    else:
        base = Path(args.paths[0])
        if base.is_dir():
            out = base / 'audience_report.html'
        else:
            out = base.parent / 'audience_report.html'

    out.write_text(content, encoding='utf-8')
    print(f'[banana-audience] ✅ Report: {out}', file=sys.stderr)
    print(str(out))

    if args.auto_open:
        webbrowser.open(out.as_uri())


if __name__ == '__main__':
    main()
