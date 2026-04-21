#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
persona_report.py — Banana Persona HTML Report Generator
Builds a premium dark-dashboard HTML report from a Telegram user JSON.

Usage:
    python persona_report.py <path.json> [--out report.html] [--open]
"""

import sys, io, json, re, math, argparse, html as html_esc, subprocess, webbrowser
from pathlib import Path
from datetime import datetime
from collections import Counter

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

SCRIPT_DIR   = Path(__file__).parent
DIGEST_SCRIPT = SCRIPT_DIR / 'persona_digest.py'

# ── palette ───────────────────────────────────────────────────────────────────
P = '#7C5CFA'   # purple
B = '#3B9EFF'   # blue
G = '#00C47D'   # green
K = '#FF5FA0'   # pink
O = '#FF8C42'   # orange
Y = '#F5C542'   # yellow
MUTED = '#4A5568'
TEXT  = '#E2E8F0'

# ── Run digest ────────────────────────────────────────────────────────────────

def run_digest(json_path: str) -> dict:
    r = subprocess.run(
        [sys.executable, str(DIGEST_SCRIPT), json_path],
        capture_output=True, text=True, encoding='utf-8'
    )
    try:
        return json.loads(r.stdout)
    except Exception as e:
        print(f'[persona-report] Digest error: {e}', file=sys.stderr)
        print(r.stderr[:400], file=sys.stderr)
        sys.exit(1)


# ── SVG helpers ───────────────────────────────────────────────────────────────

def _lerp_color(r: float, stops: list) -> str:
    """Linearly interpolate between RGB color stops."""
    r = min(1.0, max(0.0, r))
    if r <= 0: return f'#{stops[0][0]:02x}{stops[0][1]:02x}{stops[0][2]:02x}'
    seg = r * (len(stops) - 1)
    i = min(int(seg), len(stops) - 2)
    t = seg - i
    a, b = stops[i], stops[i+1]
    return f'rgb({int(a[0]+t*(b[0]-a[0]))},{int(a[1]+t*(b[1]-a[1]))},{int(a[2]+t*(b[2]-a[2]))})'

HEAT_STOPS = [(15,18,38),(60,30,140),(124,92,250),(255,95,160),(255,220,100)]


def svg_heatmap(hour_dist: dict, day_dist: dict) -> str:
    """24×7 GitHub-style heatmap. Rows=days, Cols=hours."""
    day_keys  = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
    day_labels = ['Пн','Вт','Ср','Чт','Пт','Сб','Вс']

    hv   = [hour_dist.get(str(h), hour_dist.get(h, 0)) for h in range(24)]
    dv   = [day_dist.get(d, 0) for d in day_keys]
    th   = sum(hv) or 1
    hr   = [v/th for v in hv]

    # Synthesize 7×24 matrix
    matrix = [[int(dv[di]*hr[hi]) for hi in range(24)] for di in range(7)]
    mx = max((v for row in matrix for v in row), default=1) or 1

    CW, CH, GAP = 30, 22, 4
    LB = 28   # left gutter for day labels
    TB = 24   # top gutter for hour labels
    W  = LB + 24*(CW+GAP)
    H  = TB + 7*(CH+GAP)

    lines = [f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" style="display:block">']

    # Hour labels (every 3h)
    for h in range(0, 24, 3):
        x = LB + h*(CW+GAP) + CW//2
        lines.append(f'<text x="{x}" y="14" text-anchor="middle" fill="{MUTED}" '
                     f'font-size="9" font-family="Inter,sans-serif">{h:02d}h</text>')

    # Cells + day labels
    for di, (dkey, dlbl) in enumerate(zip(day_keys, day_labels)):
        y = TB + di*(CH+GAP)
        lines.append(f'<text x="{LB-6}" y="{y+CH//2+4}" text-anchor="end" fill="{MUTED}" '
                     f'font-size="9" font-family="Inter,sans-serif">{dlbl}</text>')
        for hi in range(24):
            x   = LB + hi*(CW+GAP)
            val = matrix[di][hi]
            col = _lerp_color(val/mx, HEAT_STOPS)
            tip = html_esc.escape(f'{dlbl} {hi:02d}:00 UTC — {val} сообщ.')
            lines.append(f'<rect x="{x}" y="{y}" width="{CW}" height="{CH}" rx="4" '
                         f'fill="{col}" opacity="0.92"><title>{tip}</title></rect>')

    lines.append('</svg>')
    return '\n'.join(lines)


def svg_donut(cats: dict, cx=100, cy=100, r=72, sw=26) -> str:
    items = [(k,v) for k,v in cats.items() if v > 0][:8]
    total = sum(v for _,v in items) or 1
    pal   = [P, B, G, K, O, Y, '#94A3B8', '#E879F9']
    circ  = 2*math.pi*r
    segs, legs, cum = [], [], 0.0
    for i,(cat,val) in enumerate(items):
        pct   = val/total
        dash  = pct*circ
        gap   = circ-dash
        color = pal[i%len(pal)]
        rot   = -90 + cum*360
        segs.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" '
            f'stroke-width="{sw}" stroke-dasharray="{dash:.2f} {gap:.2f}" '
            f'transform="rotate({rot:.1f} {cx} {cy})" opacity=".9">'
            f'<title>{html_esc.escape(cat)}: {val} ({pct*100:.1f}%)</title></circle>'
        )
        cum += pct
        legs.append(
            f'<div class="leg"><span class="led" style="background:{color}"></span>'
            f'<span class="lcat">{html_esc.escape(cat)}</span>'
            f'<span class="lpct">{int(pct*100)}%</span></div>'
        )
    return (
        f'<div class="donut-wrap">'
        f'<svg width="200" height="200" viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">'
        f'{"".join(segs)}'
        f'<text x="{cx}" y="{cy-5}" text-anchor="middle" fill="{TEXT}" font-size="18" '
        f'font-family="Inter,sans-serif" font-weight="700">{total}</text>'
        f'<text x="{cx}" y="{cy+14}" text-anchor="middle" fill="{MUTED}" font-size="10" '
        f'font-family="Inter,sans-serif">чатов</text>'
        f'</svg><div class="donut-leg">{"".join(legs)}</div></div>'
    )


def svg_radar(digest: dict) -> str:
    """6-axis radar chart of personality / behavioral traits."""
    meta  = digest.get('meta', {})
    sigs  = digest.get('signals', {})
    chats = digest.get('chats', {})
    cont  = digest.get('content', {})

    max_msgs = 2000
    labels = ['Активность', 'Диалог', 'Промоушн', 'Словарь', 'Экспрессия', 'Охват']
    values = [
        min(1.0, meta.get('total_messages', 0) / max_msgs),
        min(1.0, meta.get('reply_rate_pct', 0) / 70),
        1.0 if sigs.get('is_self_promoter') else 0.15,
        min(1.0, meta.get('vocab_richness_ttr', 0) / 0.3),
        min(1.0, (meta.get('caps_rage_msgs', 0) + meta.get('profanity_count', 0)*2) / 60),
        min(1.0, chats.get('total_unique_chats', 0) / 150),
    ]

    n = len(labels)
    cx, cy, R = 120, 120, 85

    def pt(i, scale=1.0):
        a = math.pi/2 - 2*math.pi*i/n
        return cx + R*scale*math.cos(a), cy - R*scale*math.sin(a)

    rings = []
    for s in [0.25, 0.5, 0.75, 1.0]:
        pts = ' '.join(f'{pt(i,s)[0]:.1f},{pt(i,s)[1]:.1f}' for i in range(n))
        rings.append(f'<polygon points="{pts}" fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="1"/>')

    axes = []
    for i in range(n):
        x,y = pt(i)
        axes.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="rgba(255,255,255,0.07)" stroke-width="1"/>')

    data_pts_list = [pt(i, values[i]) for i in range(n)]
    data_pts = ' '.join(f'{x:.1f},{y:.1f}' for x,y in data_pts_list)

    label_els = []
    for i, label in enumerate(labels):
        a  = math.pi/2 - 2*math.pi*i/n
        lx = cx + (R+26)*math.cos(a)
        ly = cy - (R+26)*math.sin(a)
        anc = 'start' if math.cos(a) > 0.15 else ('end' if math.cos(a) < -0.15 else 'middle')
        val_pct = int(values[i]*100)
        label_els.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" fill="#94A3B8" font-size="9.5" '
            f'font-family="Inter,sans-serif" text-anchor="{anc}" dominant-baseline="middle">'
            f'{label} <tspan fill="{P}" font-weight="600">{val_pct}%</tspan></text>'
        )

    # Dot markers on polygon vertices
    dots = ''.join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{P}" stroke="#0B0E1A" stroke-width="2"/>'
        for x,y in data_pts_list
    )

    return f'''<svg width="240" height="240" viewBox="0 0 240 240" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="rg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" style="stop-color:{P};stop-opacity:0.35"/>
      <stop offset="100%" style="stop-color:{K};stop-opacity:0.25"/>
    </linearGradient>
  </defs>
  {"".join(rings)}{"".join(axes)}
  <polygon points="{data_pts}" fill="url(#rg)" stroke="{P}" stroke-width="2"/>
  {dots}{"".join(label_els)}
</svg>'''


def svg_bar_days(day_dist: dict) -> str:
    order = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
    ru    = ['Пн','Вт','Ср','Чт','Пт','Сб','Вс']
    vals  = [day_dist.get(d, 0) for d in order]
    mx    = max(vals) or 1
    W, H  = 340, 90
    bw    = 36
    gap   = (W - 7*bw) // 8

    bars = []
    for i,(v,lbl) in enumerate(zip(vals, ru)):
        x   = gap*(i+1) + bw*i
        bh  = max(4, int(v/mx*70))
        y   = H - 20 - bh
        col = _lerp_color(v/mx, [(60,80,150),(124,92,250),(255,95,160)])
        tip = html_esc.escape(f'{lbl}: {v} сообщений')
        bars.append(
            f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="5" fill="{col}" opacity=".9">'
            f'<title>{tip}</title></rect>'
            f'<text x="{x+bw//2}" y="{H-4}" text-anchor="middle" fill="{MUTED}" '
            f'font-size="9" font-family="Inter,sans-serif">{html_esc.escape(lbl)}</text>'
        )
    return f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg">{"".join(bars)}</svg>'


def word_cloud_html(words: dict, n=30) -> str:
    items = list(words.items())[:n]
    if not items: return ''
    mx   = items[0][1]
    pal  = [P, B, G, K, O, Y, '#E879F9', '#38BDF8', '#A3E635']
    out  = []
    for w, f in items:
        r   = f/mx
        sz  = 11 + int(r*22)
        fw  = 400 + int(r*300)
        col = pal[hash(w) % len(pal)]
        out.append(
            f'<span style="font-size:{sz}px;font-weight:{fw};color:{col};'
            f'margin:3px 5px;display:inline-block;opacity:{0.5+r*0.5:.2f};'
            f'transition:transform .15s" title="{html_esc.escape(w)} ({f})" '
            f'onmouseover="this.style.transform=\'scale(1.15)\'" '
            f'onmouseout="this.style.transform=\'scale(1)\'">'
            f'{html_esc.escape(w)}</span>'
        )
    return ''.join(out)


def domain_list_html(domains: dict) -> str:
    if not domains: return '<p style="color:#4A5568">Нет данных</p>'
    mx   = max(domains.values()) or 1
    pal  = [P, B, G, K, O, Y]
    rows = []
    for i, (d, v) in enumerate(list(domains.items())[:8]):
        pct = int(v/mx*100)
        col = pal[i % len(pal)]
        rows.append(
            f'<div class="drow">'
            f'<span class="dname">{html_esc.escape(d)}</span>'
            f'<div class="dtrack"><div class="dfill" style="width:{pct}%;background:{col}"></div></div>'
            f'<span class="dcnt">{v}</span></div>'
        )
    return ''.join(rows)


def top_chats_html(chats: list) -> str:
    pal = [P, B, G, K, O, Y, '#E879F9', '#38BDF8', '#94A3B8', '#F97316']
    rows = []
    mx = max((c['count'] for c in chats), default=1)
    for i, ch in enumerate(chats[:10]):
        col  = pal[i % len(pal)]
        pct  = int(ch['count']/mx*100)
        rows.append(
            f'<div class="crow">'
            f'<div class="cavatar" style="background:{col}22;border:1.5px solid {col}44">'
            f'<span style="color:{col};font-size:14px">💬</span></div>'
            f'<div class="cinfo">'
            f'<div class="ctitle">{html_esc.escape(ch["title"][:40])}</div>'
            f'<div class="ccat">{html_esc.escape(ch["category"])}</div></div>'
            f'<div class="cbar-wrap"><div class="cbar" style="width:{pct}%;background:{col}"></div>'
            f'<span class="ccnt">{ch["count"]}</span></div></div>'
        )
    return ''.join(rows)


def progress_ring_svg(val: float, color: str, size=60, sw=6) -> str:
    """Animated SVG progress ring."""
    r    = (size - sw) // 2
    circ = 2 * math.pi * r
    dash = min(1.0, val) * circ
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}" xmlns="http://www.w3.org/2000/svg">'
        f'<circle cx="{size//2}" cy="{size//2}" r="{r}" fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="{sw}"/>'
        f'<circle cx="{size//2}" cy="{size//2}" r="{r}" fill="none" stroke="{color}" stroke-width="{sw}" '
        f'stroke-dasharray="{dash:.2f} {circ:.2f}" transform="rotate(-90 {size//2} {size//2})" '
        f'stroke-linecap="round" opacity=".9"/>'
        f'</svg>'
    )


def infer_tz(peak_hrs: list) -> tuple:
    if not peak_hrs: return 3, 'UTC+3'
    avg  = sum(peak_hrs[:3]) / len(peak_hrs[:3])
    off  = round(13 - avg)
    off  = max(-12, min(14, off))
    names = {0:'UTC+0',1:'UTC+1',2:'UTC+2',3:'UTC+3 (MSK)',4:'UTC+4',5:'UTC+5',
             6:'UTC+6',7:'UTC+7',8:'UTC+8',9:'UTC+9',10:'UTC+10'}
    return off, names.get(off, f'UTC{off:+d}')


# ── HTML template ─────────────────────────────────────────────────────────────

CSS = """
:root{
  --bg:#070B14;--bg2:#0C1020;--bg3:#111827;
  --border:rgba(255,255,255,0.06);--border2:rgba(255,255,255,0.10);
  --p:#7C5CFA;--b:#3B9EFF;--g:#00C47D;--k:#FF5FA0;--o:#FF8C42;--y:#F5C542;
  --text:#E2E8F0;--muted:#4A5568;--sub:#64748B;
  --glow:0 0 24px rgba(124,92,250,0.18);
}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{font-family:'Inter',sans-serif;background:var(--bg);color:var(--text);
     display:flex;min-height:100vh;font-size:14px;line-height:1.6}

/* ── Sidebar ── */
.sidebar{width:220px;min-height:100vh;background:var(--bg2);border-right:1px solid var(--border);
  display:flex;flex-direction:column;position:sticky;top:0;height:100vh;overflow-y:auto;
  flex-shrink:0}
.sb-logo{padding:24px 20px 16px;border-bottom:1px solid var(--border)}
.sb-logo-text{font-size:20px;font-weight:800;letter-spacing:-0.5px;
  background:linear-gradient(135deg,var(--p),var(--k));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent}
.sb-logo-sub{font-size:10px;color:var(--muted);margin-top:2px}
.sb-nav{padding:16px 12px;flex:1}
.sb-section{font-size:10px;font-weight:700;color:var(--muted);letter-spacing:.8px;
  text-transform:uppercase;padding:8px 8px 4px;margin-top:8px}
.sb-link{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:8px;
  color:var(--sub);font-size:12px;text-decoration:none;font-weight:500;
  transition:all .15s;margin-bottom:2px}
.sb-link:hover,.sb-link.active{background:rgba(124,92,250,0.12);color:var(--p)}
.sb-link span.icon{font-size:14px;width:18px;text-align:center}
.sb-footer{padding:16px;border-top:1px solid var(--border);font-size:10px;color:var(--muted);
  line-height:1.6}

/* ── Main ── */
.main{flex:1;min-width:0;padding:28px 32px 60px}
.page-header{margin-bottom:28px}
.page-tag{display:inline-block;background:rgba(124,92,250,0.12);color:var(--p);
  border:1px solid rgba(124,92,250,0.25);border-radius:20px;font-size:11px;
  font-weight:600;padding:3px 12px;letter-spacing:.5px;margin-bottom:10px}
.page-title{font-size:28px;font-weight:800;letter-spacing:-0.8px;
  background:linear-gradient(135deg,#fff 30%,var(--p));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent}
.page-sub{font-size:13px;color:var(--sub);margin-top:6px}

/* ── Section ── */
.section{margin-bottom:28px}
.section-title{font-size:13px;font-weight:700;color:var(--sub);letter-spacing:.6px;
  text-transform:uppercase;margin-bottom:14px;display:flex;align-items:center;gap:8px}
.section-title::after{content:'';flex:1;height:1px;background:var(--border)}

/* ── Cards ── */
.card{background:var(--bg2);border:1px solid var(--border);border-radius:16px;padding:20px;
  transition:border-color .2s,box-shadow .2s}
.card:hover{border-color:var(--border2);box-shadow:var(--glow)}
.card-title{font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;
  letter-spacing:.6px;margin-bottom:14px}

/* ── Stat grid (top KPI row) ── */
.kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:14px;margin-bottom:28px}
.kpi{background:var(--bg2);border:1px solid var(--border);border-radius:16px;
  padding:18px 16px;display:flex;flex-direction:column;gap:8px;position:relative;overflow:hidden;
  transition:border-color .2s,transform .2s}
.kpi:hover{border-color:var(--border2);transform:translateY(-2px)}
.kpi::before{content:'';position:absolute;inset:0;background:linear-gradient(135deg,currentColor 0%,transparent 70%);
  opacity:0.04;pointer-events:none}
.kpi-icon{font-size:18px}
.kpi-val{font-size:26px;font-weight:800;line-height:1;letter-spacing:-1px}
.kpi-label{font-size:11px;color:var(--sub)}
.kpi-ring{position:absolute;right:14px;top:50%;transform:translateY(-50%)}

/* ── 2-col layout ── */
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.grid3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px}
@media(max-width:900px){.grid2,.grid3{grid-template-columns:1fr}}

/* ── Heatmap ── */
.heatmap-wrap{overflow-x:auto;padding:4px 0}

/* ── Donut ── */
.donut-wrap{display:flex;align-items:center;gap:20px}
.donut-leg{display:flex;flex-direction:column;gap:7px;flex:1;min-width:0}
.leg{display:flex;align-items:center;gap:7px;font-size:11px;min-width:0}
.led{width:9px;height:9px;border-radius:50%;flex-shrink:0}
.lcat{flex:1;color:var(--sub);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lpct{color:var(--text);font-weight:600}

/* ── Domain bars ── */
.drow{display:flex;align-items:center;gap:10px;padding:6px 0;border-bottom:1px solid var(--border)}
.drow:last-child{border-bottom:none}
.dname{font-size:11px;color:var(--sub);width:120px;flex-shrink:0;white-space:nowrap;
  overflow:hidden;text-overflow:ellipsis}
.dtrack{flex:1;height:5px;background:rgba(255,255,255,0.06);border-radius:3px}
.dfill{height:100%;border-radius:3px;transition:width .4s}
.dcnt{font-size:11px;font-weight:700;width:30px;text-align:right}

/* ── Top chat rows ── */
.crow{display:flex;align-items:center;gap:12px;padding:9px 0;
  border-bottom:1px solid var(--border)}
.crow:last-child{border-bottom:none}
.cavatar{width:34px;height:34px;border-radius:10px;display:flex;align-items:center;
  justify-content:center;flex-shrink:0}
.cinfo{flex:1;min-width:0}
.ctitle{font-size:12px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ccat{font-size:10px;color:var(--sub);margin-top:1px}
.cbar-wrap{display:flex;align-items:center;gap:6px;width:110px}
.cbar{height:5px;border-radius:3px}
.ccnt{font-size:11px;font-weight:700;color:var(--sub);white-space:nowrap}

/* ── Signal badges ── */
.badges{display:flex;flex-wrap:wrap;gap:6px}
.badge{display:inline-flex;align-items:center;gap:5px;padding:5px 12px;border-radius:20px;
  font-size:11px;font-weight:600;border:1px solid;transition:transform .15s}
.badge:hover{transform:scale(1.05)}

/* ── Word cloud ── */
.word-cloud{line-height:2.2;padding:4px}

/* ── Samples (pitch / casual) ── */
.bubble{display:inline-block;background:rgba(124,92,250,0.08);border:1px solid rgba(124,92,250,0.15);
  border-radius:12px;padding:6px 12px;font-size:12px;margin:4px;color:var(--text);
  max-width:100%;word-break:break-word}
.pitch-card{background:rgba(59,158,255,0.05);border:1px solid rgba(59,158,255,0.15);
  border-radius:12px;padding:14px;font-size:12px;line-height:1.7;margin-bottom:8px;
  color:var(--text)}

/* ── AI Analysis ── */
.ai-card{background:linear-gradient(135deg,rgba(124,92,250,0.06),rgba(59,158,255,0.04));
  border:1px solid rgba(124,92,250,0.2);border-radius:16px;padding:20px;margin-bottom:14px}
.ai-card h3{font-size:14px;font-weight:700;color:var(--p);margin-bottom:10px;
  display:flex;align-items:center;gap:8px}
.ai-card p,.ai-card li{font-size:12.5px;line-height:1.8;color:var(--text);margin-bottom:6px}
.ai-card ul{padding-left:18px}
.ai-card strong{color:var(--k)}
.ai-card em{color:var(--g);font-style:normal;font-weight:600}
.ai-quote{background:rgba(124,92,250,0.08);border-left:3px solid var(--p);
  padding:10px 14px;border-radius:0 8px 8px 0;font-family:monospace;
  font-size:12px;line-height:1.8;color:var(--text);margin:10px 0}
.ai-verdict{background:linear-gradient(135deg,rgba(0,196,125,0.07),rgba(59,158,255,0.05));
  border:1px solid rgba(0,196,125,0.22);border-radius:16px;padding:22px;margin-top:16px}
.ai-verdict h3{font-size:15px;font-weight:800;margin-bottom:10px;
  background:linear-gradient(135deg,var(--g),var(--b));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent}
.ai-verdict p{font-size:13px;line-height:1.8}
.ai-placeholder{text-align:center;padding:40px;color:var(--muted);font-size:13px}

/* ── Footer ── */
.page-footer{margin-top:40px;padding-top:20px;border-top:1px solid var(--border);
  font-size:11px;color:var(--muted);display:flex;justify-content:space-between;
  align-items:center;flex-wrap:wrap;gap:8px}
"""


def build_html(digest: dict, filename: str) -> str:
    meta   = digest.get('meta', {})
    act    = digest.get('activity', {})
    chats  = digest.get('chats', {})
    cont   = digest.get('content', {})
    sigs   = digest.get('signals', {})
    samp   = digest.get('samples', {})

    fname   = Path(filename).stem
    gen_at  = datetime.now().strftime('%d.%m.%Y %H:%M')
    uid     = re.search(r'user-(\d+)', fname)
    uid_str = uid.group(1) if uid else fname

    # ── Derived values ──────────────────────────────────────────────────────
    total    = meta.get('total_messages', 0)
    txt_msgs = meta.get('text_messages', 0)
    rr       = meta.get('reply_rate_pct', 0)
    unique_c = chats.get('total_unique_chats', 0)
    avg_len  = meta.get('avg_msg_length_chars', 0)
    span     = meta.get('date_range', {}).get('span_days') or 0
    ttr      = meta.get('vocab_richness_ttr', 0)

    peak_hrs = act.get('peak_hours_utc', [])
    offset, tz = infer_tz(peak_hrs)
    local_peaks = [(h+offset)%24 for h in peak_hrs[:3]]
    best_day_en = max(act.get('day_distribution', {'?':0}), key=act['day_distribution'].get) if act.get('day_distribution') else '?'
    day_ru = {'Monday':'Понедельник','Tuesday':'Вторник','Wednesday':'Среда',
              'Thursday':'Четверг','Friday':'Пятница','Saturday':'Суббота','Sunday':'Воскресенье'}
    best_day = day_ru.get(best_day_en, best_day_en)

    # Archetype
    if sigs.get('is_self_promoter') and sigs.get('active_on_platform') and unique_c > 80:
        archetype, arch_color = 'Networker', P
    elif ttr > 0.2 and avg_len > 100:
        archetype, arch_color = 'Creator', G
    elif rr > 50:
        archetype, arch_color = 'Engager', B
    else:
        archetype, arch_color = 'Observer', Y

    # Badges
    badge_defs = []
    if sigs.get('is_self_promoter'):          badge_defs.append(('📢 Промоутер', P))
    if sigs.get('uses_caps_for_emotion'):     badge_defs.append(('🔥 Экспрессия', K))
    if sigs.get('uses_profanity'):            badge_defs.append(('💬 Нецензурщина', O))
    if meta.get('total_messages', 0) > 1000:  badge_defs.append(('⚡ Гиперактивный', G))
    if unique_c > 80:                          badge_defs.append(('🌐 Networking', B))
    if ttr > 0.2:                             badge_defs.append(('🧠 Богатый словарь', Y))
    badges_html = ''.join(
        f'<span class="badge" style="color:{c};border-color:{c}33;background:{c}0d">{b}</span>'
        for b, c in badge_defs
    )

    # Svgs
    heatmap_svg = svg_heatmap(act.get('hour_distribution', {}), act.get('day_distribution', {}))
    donut_svg   = svg_donut(chats.get('category_distribution', {}))
    radar_svg   = svg_radar(digest)
    bar_svg     = svg_bar_days(act.get('day_distribution', {}))
    dom_html    = domain_list_html(cont.get('top_domains_shared', {}))
    wcloud_html = word_cloud_html(cont.get('top_40_words', {}))
    chats_html  = top_chats_html(chats.get('top_10', []))
    emojis_html = ' '.join(
        f'<span style="font-size:{16+i*2}px" title="{html_esc.escape(e)} ({c})">{html_esc.escape(e)}</span>'
        for i,(e,c) in enumerate(reversed(list(cont.get('top_emojis',{}).items())[-10:]))
    )

    # Pitch samples
    pitches_html = ''.join(
        f'<div class="pitch-card">{html_esc.escape(p)}</div>'
        for p in samp.get('pitch_templates', [])
    )
    casual_html = ''.join(
        f'<span class="bubble">{html_esc.escape(m)}</span>'
        for m in samp.get('casual_replies_sample', [])[:20]
    )

    # KPI rings
    rr_ring     = progress_ring_svg(rr/100, B)
    ttr_ring    = progress_ring_svg(min(1, ttr/0.3), G)
    activity_r  = progress_ring_svg(min(1, total/2000), P)
    reach_r     = progress_ring_svg(min(1, unique_c/150), K)

    # Engagement window
    if local_peaks:
        pk_str = ', '.join(f'{h:02d}:00' for h in local_peaks[:3])
    else:
        pk_str = 'Нет данных'

    # JS block (kept outside f-string to avoid brace conflicts)
    js_block = (
        '<script>\n'
        'var links=document.querySelectorAll(".sb-link");\n'
        'var secs=Array.from(links).map(function(l){return document.querySelector(l.getAttribute("href"));}).filter(Boolean);\n'
        'window.addEventListener("scroll",function(){\n'
        '  var cur=secs[0];\n'
        '  for(var i=0;i<secs.length;i++){if(secs[i].getBoundingClientRect().top<120)cur=secs[i];}\n'
        '  links.forEach(function(l){l.classList.toggle("active",l.getAttribute("href")==="#"+cur.id);});\n'
        '});\n'
        '</script>'
    )

    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>🍌 Banana Persona — {html_esc.escape(uid_str)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>

<!-- ═══ Sidebar ═══ -->
<nav class="sidebar">
  <div class="sb-logo">
    <div class="sb-logo-text">🍌 Banana</div>
    <div class="sb-logo-sub">Persona Intelligence</div>
  </div>
  <div class="sb-nav">
    <div class="sb-section">Обзор</div>
    <a class="sb-link" href="#kpi"><span class="icon">📊</span>Ключевые метрики</a>
    <a class="sb-link" href="#traits"><span class="icon">🎯</span>Поведение</a>
    <div class="sb-section">Активность</div>
    <a class="sb-link" href="#heatmap"><span class="icon">🗓️</span>Тепловая карта</a>
    <a class="sb-link" href="#chats"><span class="icon">💬</span>Чаты</a>
    <div class="sb-section">Контент</div>
    <a class="sb-link" href="#words"><span class="icon">☁️</span>Облако слов</a>
    <a class="sb-link" href="#samples"><span class="icon">📋</span>Сообщения</a>
    <div class="sb-section">Аналитика</div>
    <a class="sb-link" href="#ai-analysis"><span class="icon">🔬</span>AI-анализ</a>
  </div>
  <div class="sb-footer">
    ID: {html_esc.escape(uid_str)}<br>
    Сгенерировано: {gen_at}<br>
    🍌 Banana Persona v2
  </div>
</nav>

<!-- ═══ Main ═══ -->
<main class="main">

  <!-- Header -->
  <div class="page-header">
    <div class="page-tag">🍌 PERSONA REPORT</div>
    <div class="page-title">Профиль пользователя #{html_esc.escape(uid_str)}</div>
    <div class="page-sub">
      Данные: {html_esc.escape(Path(filename).name)} &nbsp;·&nbsp;
      Архетип: <strong style="color:{arch_color}">{archetype}</strong> &nbsp;·&nbsp;
      {html_esc.escape(tz)} &nbsp;·&nbsp; {span} дней активности
    </div>
    <div class="badges" style="margin-top:12px">{badges_html}</div>
  </div>

  <!-- ─ KPI ─ -->
  <div id="kpi">
  <div class="kpi-grid">
    <div class="kpi" style="color:{P}">
      <div class="kpi-icon">💬</div>
      <div class="kpi-val" style="color:{P}">{total:,}</div>
      <div class="kpi-label">Всего сообщений</div>
      <div class="kpi-ring">{activity_r}</div>
    </div>
    <div class="kpi" style="color:{B}">
      <div class="kpi-icon">🔁</div>
      <div class="kpi-val" style="color:{B}">{rr}%</div>
      <div class="kpi-label">Reply rate</div>
      <div class="kpi-ring">{rr_ring}</div>
    </div>
    <div class="kpi" style="color:{K}">
      <div class="kpi-icon">🌐</div>
      <div class="kpi-val" style="color:{K}">{unique_c}</div>
      <div class="kpi-label">Уникальных чатов</div>
      <div class="kpi-ring">{reach_r}</div>
    </div>
    <div class="kpi" style="color:{G}">
      <div class="kpi-icon">🧠</div>
      <div class="kpi-val" style="color:{G}">{int(ttr*100)}%</div>
      <div class="kpi-label">TTR / богатство речи</div>
      <div class="kpi-ring">{ttr_ring}</div>
    </div>
    <div class="kpi" style="color:{O}">
      <div class="kpi-icon">📏</div>
      <div class="kpi-val" style="color:{O}">{int(avg_len)}</div>
      <div class="kpi-label">Ср. длина (симв.)</div>
    </div>
    <div class="kpi" style="color:{Y}">
      <div class="kpi-icon">⏰</div>
      <div class="kpi-val" style="color:{Y}">{pk_str.split(',')[0] if pk_str != 'Нет данных' else '--'}</div>
      <div class="kpi-label">Пик активности ({tz})</div>
    </div>
  </div>
  </div>

  <!-- ─ Behavioral traits (radar + quick stats) ─ -->
  <div id="traits" class="section">
    <div class="section-title">🎯 Поведенческий профиль</div>
    <div class="grid2">
      <div class="card">
        <div class="card-title">Радар навыков</div>
        <div style="display:flex;justify-content:center">{radar_svg}</div>
      </div>
      <div class="card">
        <div class="card-title">Быстрые метрики</div>
        <table style="width:100%;border-collapse:collapse">
          <tr><td style="padding:8px 0;color:var(--sub);font-size:12px;border-bottom:1px solid var(--border)">Уникальных слов</td>
              <td style="text-align:right;font-weight:700;border-bottom:1px solid var(--border)">{meta.get('unique_vocab_size',0):,}</td></tr>
          <tr><td style="padding:8px 0;color:var(--sub);font-size:12px;border-bottom:1px solid var(--border)">Медиа-сообщений</td>
              <td style="text-align:right;font-weight:700;border-bottom:1px solid var(--border)">{meta.get('media_messages',0)}</td></tr>
          <tr><td style="padding:8px 0;color:var(--sub);font-size:12px;border-bottom:1px solid var(--border)">Капс-сообщений</td>
              <td style="text-align:right;font-weight:700;border-bottom:1px solid var(--border);color:{K}">{meta.get('caps_rage_msgs',0)}</td></tr>
          <tr><td style="padding:8px 0;color:var(--sub);font-size:12px;border-bottom:1px solid var(--border)">Слов с матом</td>
              <td style="text-align:right;font-weight:700;border-bottom:1px solid var(--border);color:{O}">{meta.get('profanity_count',0)}</td></tr>
          <tr><td style="padding:8px 0;color:var(--sub);font-size:12px;border-bottom:1px solid var(--border)">Пик активности</td>
              <td style="text-align:right;font-weight:700;border-bottom:1px solid var(--border);color:{P}">{pk_str}</td></tr>
          <tr><td style="padding:8px 0;color:var(--sub);font-size:12px;border-bottom:1px solid var(--border)">Лучший день</td>
              <td style="text-align:right;font-weight:700;border-bottom:1px solid var(--border);color:{G}">{best_day}</td></tr>
          <tr><td style="padding:8px 0;color:var(--sub);font-size:12px">Часовой пояс (оценка)</td>
              <td style="text-align:right;font-weight:700;color:{B}">{tz}</td></tr>
        </table>
        <div style="margin-top:14px">
          <div class="card-title">Топ эмодзи</div>
          <div style="font-size:22px;letter-spacing:4px;margin-top:6px">{emojis_html}</div>
        </div>
      </div>
    </div>
  </div>

  <!-- ─ Heatmap ─ -->
  <div id="heatmap" class="section">
    <div class="section-title">🗓️ Тепловая карта активности</div>
    <div class="card">
      <div class="card-title">Сообщения по часам (UTC) и дням недели</div>
      <div class="heatmap-wrap">{heatmap_svg}</div>
      <div style="margin-top:16px">{bar_svg}</div>
    </div>
  </div>

  <!-- ─ Chats ─ -->
  <div id="chats" class="section">
    <div class="section-title">💬 Чаты</div>
    <div class="grid2">
      <div class="card">
        <div class="card-title">ТОП-10 чатов</div>
        {chats_html}
      </div>
      <div class="card">
        <div class="card-title">Категории чатов</div>
        {donut_svg}
        <div style="margin-top:20px">
          <div class="card-title">Топ домены</div>
          {dom_html}
        </div>
      </div>
    </div>
  </div>

  <!-- ─ Word cloud ─ -->
  <div id="words" class="section">
    <div class="section-title">☁️ Облако слов</div>
    <div class="card">
      <div class="card-title">ТОП-30 слов (без стоп-слов)</div>
      <div class="word-cloud">{wcloud_html}</div>
    </div>
  </div>

  <!-- ─ Samples ─ -->
  <div id="samples" class="section">
    <div class="section-title">📋 Образцы сообщений</div>
    <div class="grid2">
      <div class="card">
        <div class="card-title">📢 Питч-шаблоны (саморекомендации)</div>
        {pitches_html if pitches_html else '<p style="color:var(--sub)">Не обнаружены</p>'}
      </div>
      <div class="card">
        <div class="card-title">💬 Живые ответы (характер)</div>
        <div style="line-height:2.4">{casual_html}</div>
      </div>
    </div>
  </div>

  <!-- ─ AI Analysis ─ -->
  <div id="ai-analysis" class="section">
    <div class="section-title">🔬 AI-анализ <span style="font-size:12px;color:var(--sub);font-weight:400;margin-left:4px">(powered by Claude)</span></div>
    <div class="ai-placeholder">⏳ AI-анализ будет вставлен сюда...</div>
  </div>
  <!-- /AI_ANALYSIS_PLACEHOLDER -->

  <!-- Footer -->
  <div class="page-footer">
    <span>🍌 Banana Persona v2 &nbsp;·&nbsp; {gen_at}</span>
    <span>{html_esc.escape(Path(filename).name)}</span>
  </div>

</main>

{js_block}
</body>
</html>"""


def main():
    parser = argparse.ArgumentParser(description='Banana Persona HTML Report')
    parser.add_argument('json_path', help='Path to user-*-messages.json')
    parser.add_argument('--out', default=None, help='Output HTML path')
    parser.add_argument('--open', action='store_true', dest='auto_open')
    args = parser.parse_args()

    print(f'[banana-persona] Digest...', file=sys.stderr)
    digest = run_digest(args.json_path)

    print('[banana-persona] Building HTML...', file=sys.stderr)
    html = build_html(digest, args.json_path)

    if args.out:
        out = Path(args.out)
    else:
        out = Path(args.json_path).parent / (Path(args.json_path).stem + '_report.html')

    out.write_text(html, encoding='utf-8')
    print(f'[banana-persona] ✅ {out}', file=sys.stderr)
    print(str(out))

    if args.auto_open:
        webbrowser.open(out.as_uri())


if __name__ == '__main__':
    main()
