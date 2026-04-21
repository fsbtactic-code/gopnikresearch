#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
persona_digest.py  — Banana Persona Preprocessor
Extracts a compact digest from a Telegram public messages JSON.

Usage:
    python persona_digest.py <path.json>          # full JSON digest
    python persona_digest.py <path.json> --brief  # ~250-token briefing for Claude
"""

import sys, io, json, re, math, argparse
from collections import Counter
from datetime import datetime

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

STOPWORDS = {
    "и","в","на","не","с","я","что","это","то","как","но","а","по","из","к",
    "от","у","за","же","ты","он","она","мы","они","вы","его","её","их","ну",
    "да","нет","так","все","всё","был","была","было","есть","мне","мой","моя",
    "тебе","тебя","себя","уже","тут","там","вот","для","ли","бы","или","тоже",
    "https","http","www","t","me","com","net","ru","org",
}

MEDIA_TYPES = {
    1:"photo",2:"video",3:"audio",4:"document",8:"sticker",
    9:"gif",10:"voice_message",17:"poll",18:"link_preview",
}

CHAT_CATS = {
    "freelance / работа":    ["фриланс","freelance","вакансии","работа","заказ","услуги","биржа"],
    "дизайн / визуал":       ["дизайн","design","behance","dribbble","визуал","графич","illustrat"],
    "бизнес / нетворкинг":   ["бизнес","предприниматели","нетворкинг","business","партнер"],
    "активность / взаимный": ["лайк","взаимн","актив","instagram","promotion","продвижен","repost"],
    "инфобизнес / обучение": ["инфо","обучен","курс","онлайн","вебинар","марафон"],
    "крипто / инвест":       ["крипто","invest","crypto","токен","биткоин","defi"],
    "продажи / маркетинг":   ["маркетинг","продаж","smm","таргет","реклам"],
    "it / технологии":       ["программ","разработ","python","код","it ","девелоп"],
    "фото / видео":          ["фотограф","film","video","съемк","montage","клип"],
}


def categorize(title: str) -> str:
    t = title.lower()
    for cat, kws in CHAT_CATS.items():
        if any(k in t for k in kws):
            return cat
    return "другое"


def extract_domains(text: str) -> list:
    urls = re.findall(r'https?://[^\s"]+', text)
    out = []
    for u in urls:
        m = re.match(r'https?://(?:www\.)?([^/\s]+)', u)
        if m: out.append(m.group(1).lower())
    return out


def tokenize(text: str) -> list:
    words = re.findall(r'[а-яёА-ЯЁa-zA-Z]{3,}', text.lower())
    return [w for w in words if w not in STOPWORDS]


def analyze(filepath: str) -> dict:
    with open(filepath, 'r', encoding='utf-8') as f:
        messages = json.load(f)
    total = len(messages)
    if total == 0:
        sys.exit(1)

    text_msgs  = [m for m in messages if m.get('text')]
    media_msgs = [m for m in messages if m.get('mediaKind') and not m.get('text')]
    replies    = [m for m in messages if m.get('isReply')]

    all_texts  = [m['text'] for m in text_msgs]
    corpus     = ' '.join(all_texts)
    tokens     = tokenize(corpus)
    word_freq  = Counter(tokens)

    # Pitches: long non-reply messages
    seen, pitches = set(), []
    for m in sorted(text_msgs, key=lambda x: len(x.get('text','')), reverse=True):
        t = m.get('text','')
        if not m.get('isReply') and len(t) > 120:
            pfx = t[:80].strip()
            if pfx not in seen:
                seen.add(pfx)
                pitches.append(t[:300])
            if len(pitches) >= 3: break

    # Casual replies
    casual = [m['text'] for m in text_msgs
              if m.get('isReply') and 3 < len(m.get('text','')) < 120][:30]

    # Chats
    chat_cnt, chat_titles = Counter(), {}
    for m in messages:
        cid = m.get('chatid'); title = m.get('chatTitle','?')
        if cid: chat_cnt[cid] += 1; chat_titles[cid] = title

    top_chats = [{'title': chat_titles[c], 'count': chat_cnt[c], 'category': categorize(chat_titles[c])}
                 for c,_ in chat_cnt.most_common(10)]
    cat_dist  = dict(Counter(categorize(m.get('chatTitle','')) for m in messages).most_common())

    # Domains
    dom_freq = Counter(d for t in all_texts for d in extract_domains(t))

    # Media
    media_cnt = Counter(MEDIA_TYPES.get(m.get('mediaKind'), f"type_{m.get('mediaKind')}") for m in media_msgs)

    # Temporal
    dates = [m['date'] for m in messages if m.get('date')]
    hours = []
    days  = []
    for d in dates:
        try:
            dt = datetime.fromisoformat(d.replace('Z','+00:00'))
            hours.append(dt.hour)
            days.append(dt.strftime('%A'))
        except: pass

    hour_dist = dict(sorted(Counter(hours).items()))
    day_dist  = dict(Counter(days).most_common())
    peak_hrs  = [h for h,_ in Counter(hours).most_common(3)]

    sorted_dates = sorted(dates)
    span_days = None
    if len(sorted_dates) >= 2:
        try:
            d0 = datetime.fromisoformat(sorted_dates[0].replace('Z','+00:00'))
            d1 = datetime.fromisoformat(sorted_dates[-1].replace('Z','+00:00'))
            span_days = (d1-d0).days
        except: pass

    # Emoji
    emoji_re  = re.compile(r'[\U00010000-\U0010ffff]', flags=re.UNICODE)
    emoji_cnt = Counter(e for t in all_texts for e in emoji_re.findall(t))

    # Language signals
    caps_msgs = [t for t in all_texts if sum(1 for c in t if c.isupper()) > len(t)*0.4 and len(t) > 5]
    mat_words = ['блять','бля','хуй','хуи','пизд','ебан','нахуй']
    mat_count = sum(1 for t in all_texts for w in mat_words if w in t.lower())

    msg_lens = [len(t) for t in all_texts]
    avg_len  = round(sum(msg_lens)/len(msg_lens), 1) if msg_lens else 0
    unique_w = len(word_freq)
    ttr      = round(unique_w/len(tokens), 4) if tokens else 0

    hashtags = re.findall(r'#\w+', corpus)

    return {
        "meta": {
            "total_messages":     total,
            "text_messages":      len(text_msgs),
            "media_messages":     len(media_msgs),
            "reply_rate_pct":     round(len(replies)/total*100, 1),
            "date_range":         {"first": sorted_dates[0] if sorted_dates else None,
                                   "last":  sorted_dates[-1] if sorted_dates else None,
                                   "span_days": span_days},
            "avg_msg_length_chars": avg_len,
            "vocab_richness_ttr": ttr,
            "unique_vocab_size":  unique_w,
            "caps_rage_msgs":     len(caps_msgs),
            "profanity_count":    mat_count,
        },
        "activity": {
            "peak_hours_utc":  peak_hrs,
            "hour_distribution": hour_dist,
            "day_distribution":  day_dist,
        },
        "chats": {
            "top_10": top_chats,
            "category_distribution": cat_dist,
            "total_unique_chats": len(chat_cnt),
        },
        "content": {
            "top_40_words":      dict(word_freq.most_common(40)),
            "top_emojis":        dict(emoji_cnt.most_common(10)),
            "top_hashtags":      dict(Counter(hashtags).most_common(10)),
            "top_domains_shared": dict(dom_freq.most_common(15)),
            "media_usage":       dict(media_cnt.most_common()),
        },
        "samples": {
            "pitch_templates":     pitches,
            "casual_replies_sample": casual,
        },
        "signals": {
            "uses_caps_for_emotion": len(caps_msgs) > 3,
            "uses_profanity":        mat_count > 2,
            "is_self_promoter":      len(pitches) >= 2,
            "active_on_platform":    len(text_msgs) > 50,
        },
    }


# ── Ultra-compact briefing (~250 tokens) for Claude ──────────────────────────

def generate_brief(d: dict) -> str:
    """Generate a ~250-token briefing card. All Claude needs to write deep analysis."""
    meta  = d.get('meta', {})
    act   = d.get('activity', {})
    cont  = d.get('content', {})
    chats = d.get('chats', {})
    sigs  = d.get('signals', {})
    samp  = d.get('samples', {})

    # top words
    words = list(cont.get('top_40_words', {}).items())[:12]
    words_s = ' '.join(f"{w}({c})" for w, c in words)

    # emojis
    emojis = list(cont.get('top_emojis', {}).keys())[:6]
    emoji_s = ''.join(emojis)

    # domains
    doms = list(cont.get('top_domains_shared', {}).items())[:5]
    dom_s = ' '.join(f"{d}:{c}" for d, c in doms)

    # chats
    cats = {k: v for k, v in chats.get('category_distribution', {}).items() if v > 0 and k != 'другое'}
    cats_s = ' | '.join(f"{k}={v}" for k, v in list(cats.items())[:5])

    # peak hours → likely TZ
    peaks = act.get('peak_hours_utc', [])
    best_day = max(act.get('day_distribution', {'?': 0}), key=act['day_distribution'].get) if act.get('day_distribution') else '?'

    # signals
    sig_tags = []
    if sigs.get('is_self_promoter'):   sig_tags.append('PROMOTER')
    if sigs.get('uses_caps_for_emotion'): sig_tags.append('CAPS')
    if sigs.get('uses_profanity'):     sig_tags.append('PROFANITY')
    if sigs.get('active_on_platform'): sig_tags.append('HIGHVOL')

    # samples
    pitches = samp.get('pitch_templates', [])
    pitch_s = pitches[0][:200] if pitches else ''
    casual  = samp.get('casual_replies_sample', [])
    casual_s = ' || '.join(f'"{m}"' for m in casual[:5] if m)

    lines = [
        "=== BANANA PERSONA BRIEFING ===",
        f"STATS: {meta.get('total_messages')}msg | txt={meta.get('text_messages')} | reply={meta.get('reply_rate_pct')}% | chats={chats.get('total_unique_chats')} | avg_len={meta.get('avg_msg_length_chars')}ch",
        f"VOCAB: {meta.get('unique_vocab_size')} unique | TTR={meta.get('vocab_richness_ttr')} | caps={meta.get('caps_rage_msgs')} | profanity={meta.get('profanity_count')}",
        f"TIME: peaks_UTC={peaks} | best_day={best_day} | span={meta.get('date_range',{}).get('span_days')}d",
        f"SIGNALS: {' '.join(sig_tags)}",
        f"WORDS_TOP12: {words_s}",
        f"EMOJIS: {emoji_s}",
        f"CHATS: {cats_s}",
        f"DOMAINS: {dom_s}",
        f"PITCH_SAMPLE: {pitch_s}",
        f"CASUAL_SAMPLE: {casual_s}",
        "=== END BRIEFING ===",
    ]
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description='Banana Persona Digest')
    parser.add_argument('json_path', help='Path to user-*-messages.json')
    parser.add_argument('--brief', action='store_true',
                        help='Output compact ~250-token briefing for Claude (token-efficient)')
    args = parser.parse_args()

    try:
        digest = analyze(args.json_path)
    except FileNotFoundError:
        print(json.dumps({"error": f"File not found: {args.json_path}"}))
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(json.dumps({"error": f"Invalid JSON: {e}"}))
        sys.exit(1)

    if args.brief:
        print(generate_brief(digest))
    else:
        print(json.dumps(digest, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
