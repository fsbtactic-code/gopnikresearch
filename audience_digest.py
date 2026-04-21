#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
banana-audience preprocessor
Processes a folder of Telegram public messages JSONs (one file per user).
Aggregates cross-user patterns → compact audience intelligence digest.
Token savings: ~30-80x vs raw data.

Usage: python audience_digest.py <folder_path> [--top N]
"""

import sys
import io

# Force UTF-8 output on Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import json
import os
import re
import argparse
from collections import Counter, defaultdict
from datetime import datetime


# ── Shared utilities (mirrors persona_digest.py) ──────────────────────────────

STOPWORDS = {
    "и", "в", "на", "не", "с", "я", "что", "это", "то", "как", "но",
    "а", "по", "из", "к", "от", "у", "за", "же", "ты", "он", "она",
    "мы", "они", "вы", "его", "её", "их", "ну", "да", "нет", "так",
    "все", "всё", "был", "была", "было", "есть", "нет", "мне", "мой",
    "моя", "моё", "тебе", "тебя", "себя", "себе", "уже", "тут", "там",
    "вот", "для", "чт", "ли", "бы", "же", "или", "тоже",
    "https", "http", "www", "t", "me", "com",
}

MEDIA_TYPES = {
    1: "photo", 2: "video", 3: "audio", 4: "document",
    8: "sticker", 9: "gif", 10: "voice_message",
    17: "poll", 18: "link_preview",
}

CHAT_CATEGORY_KEYWORDS = {
    "freelance / работа": ["фриланс", "freelance", "вакансии", "работа", "заказ", "услуги"],
    "дизайн / визуал": ["дизайн", "design", "behance", "dribbble", "визуал", "графич"],
    "бизнес / нетворкинг": ["бизнес", "предприниматели", "нетворкинг", "business"],
    "активность / взаимный пиар": ["лайк", "взаимн", "актив", "instagram", "promotion", "продвижен"],
    "инфобизнес / образование": ["инфо", "обучен", "курс", "онлайн"],
    "крипто / инвест": ["крипто", "invest", "crypto", "токен", "биткоин"],
    "продажи / маркетинг": ["маркетинг", "продаж", "smm", "таргет"],
    "it / технологии": ["программ", "разработ", "python", "код", "it"],
}


def categorize_chat(title: str) -> str:
    t = title.lower()
    for cat, kws in CHAT_CATEGORY_KEYWORDS.items():
        if any(k in t for k in kws):
            return cat
    return "другое"


def tokenize(text: str) -> list:
    words = re.findall(r'[а-яёА-ЯЁa-zA-Z]{3,}', text.lower())
    return [w for w in words if w not in STOPWORDS]


def extract_domains(text: str) -> list:
    urls = re.findall(r'https?://[^\s"]+', text)
    domains = []
    for url in urls:
        m = re.match(r'https?://(?:www\.)?([^/\s]+)', url)
        if m:
            domains.append(m.group(1).lower())
    return domains


def hour_of_day(date_str: str) -> int:
    try:
        dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        return dt.hour
    except Exception:
        return -1


# ── Per-user extraction (lightweight version of persona_digest) ───────────────

def extract_user_profile(filepath: str) -> dict:
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            messages = json.load(f)
    except Exception as e:
        return None

    if not messages:
        return None

    filename = os.path.basename(filepath)
    # Extract user ID from filename pattern: user-XXXXXXX-messages.json
    uid_match = re.search(r'user-(\d+)', filename)
    user_id = uid_match.group(1) if uid_match else filename

    total = len(messages)
    text_msgs = [m for m in messages if m.get('text')]
    replies = [m for m in messages if m.get('isReply')]

    all_text = ' '.join(m['text'] for m in text_msgs)
    tokens = tokenize(all_text)
    word_freq = Counter(tokens)

    # Chat categories this user is active in
    chat_cats = Counter()
    chat_titles_seen = set()
    for m in messages:
        title = m.get('chatTitle', '')
        if title not in chat_titles_seen:
            chat_titles_seen.add(title)
            chat_cats[categorize_chat(title)] += 1

    # Domains shared
    domains_shared = Counter()
    for m in text_msgs:
        for d in extract_domains(m['text']):
            domains_shared[d] += 1

    # Media usage
    media_counts = Counter()
    for m in messages:
        mk = m.get('mediaKind')
        if mk:
            media_counts[MEDIA_TYPES.get(mk, f'type_{mk}')] += 1

    # Activity hours
    hours = [hour_of_day(m['date']) for m in messages if m.get('date')]
    hour_dist = Counter(h for h in hours if h >= 0)
    peak_hour = hour_dist.most_common(1)[0][0] if hour_dist else None

    # Self-promoter signal
    long_non_reply = [
        m['text'] for m in text_msgs
        if not m.get('isReply') and len(m['text']) > 150
    ]
    is_promoter = len(long_non_reply) >= 2

    # Profanity signal
    mat_words = ['блять', 'бля', 'хуй', 'хуи', 'пизд', 'ебан']
    profanity = sum(1 for t in (m['text'] for m in text_msgs) for w in mat_words if w in t.lower())

    # Avg message length
    lens = [len(m['text']) for m in text_msgs]
    avg_len = round(sum(lens) / len(lens), 1) if lens else 0

    # Top 20 words per user (for cross-audience aggregation)
    top_words = dict(word_freq.most_common(20))

    return {
        "user_id": user_id,
        "total_messages": total,
        "text_messages": len(text_msgs),
        "reply_rate_pct": round(len(replies) / total * 100, 1),
        "avg_msg_length": avg_len,
        "peak_hour_utc": peak_hour,
        "unique_chats": len(chat_titles_seen),
        "chat_categories": dict(chat_cats),
        "top_domains": dict(domains_shared.most_common(5)),
        "media_usage": dict(media_counts.most_common()),
        "top_words": top_words,
        "signals": {
            "is_self_promoter": is_promoter,
            "uses_profanity": profanity > 2,
            "high_volume_user": total > 200,
            "mostly_replier": len(replies) / total > 0.7 if total else False,
        }
    }


# ── Audience aggregation ──────────────────────────────────────────────────────

def aggregate_audience(profiles: list) -> dict:
    n = len(profiles)
    if n == 0:
        return {"error": "No profiles extracted"}

    # Cross-user word frequency
    global_words = Counter()
    for p in profiles:
        global_words.update(p['top_words'])

    # Chat category popularity across audience
    global_cats = Counter()
    for p in profiles:
        global_cats.update(p['chat_categories'])

    # Domain popularity
    global_domains = Counter()
    for p in profiles:
        global_domains.update(p['top_domains'])

    # Media preferences
    global_media = Counter()
    for p in profiles:
        global_media.update(p['media_usage'])

    # Activity hour distribution
    hour_votes = Counter()
    for p in profiles:
        h = p.get('peak_hour_utc')
        if h is not None:
            hour_votes[h] += 1

    # Behavioral signals
    promoters = sum(1 for p in profiles if p['signals']['is_self_promoter'])
    profanity_users = sum(1 for p in profiles if p['signals']['uses_profanity'])
    high_vol = sum(1 for p in profiles if p['signals']['high_volume_user'])
    mostly_repliers = sum(1 for p in profiles if p['signals']['mostly_replier'])

    # Message volume distribution
    volumes = [p['total_messages'] for p in profiles]
    avg_vol = round(sum(volumes) / n, 1) if volumes else 0
    median_vol = sorted(volumes)[n // 2] if volumes else 0

    avg_reply_rate = round(sum(p['reply_rate_pct'] for p in profiles) / n, 1)
    avg_msg_len = round(sum(p['avg_msg_length'] for p in profiles) / n, 1)
    avg_unique_chats = round(sum(p['unique_chats'] for p in profiles) / n, 1)

    # Cluster users by primary chat category (their most active category)
    def primary_cat(p):
        cats = p['chat_categories']
        if not cats:
            return "другое"
        return max(cats, key=cats.get)

    cluster_counts = Counter(primary_cat(p) for p in profiles)

    return {
        "audience_summary": {
            "total_users_analyzed": n,
            "avg_messages_per_user": avg_vol,
            "median_messages_per_user": median_vol,
            "avg_reply_rate_pct": avg_reply_rate,
            "avg_message_length_chars": avg_msg_len,
            "avg_unique_chats_per_user": avg_unique_chats,
        },
        "behavioral_segments": {
            "self_promoters_pct": round(promoters / n * 100, 1),
            "profanity_users_pct": round(profanity_users / n * 100, 1),
            "high_volume_pct": round(high_vol / n * 100, 1),
            "mostly_repliers_pct": round(mostly_repliers / n * 100, 1),
        },
        "primary_interest_clusters": dict(cluster_counts.most_common()),
        "content_engagement": {
            "top_50_collective_words": dict(global_words.most_common(50)),
            "top_chat_categories_by_presence": dict(global_cats.most_common()),
            "top_domains_shared": dict(global_domains.most_common(20)),
            "media_preferences": dict(global_media.most_common()),
        },
        "activity_patterns": {
            "peak_hours_utc": dict(hour_votes.most_common(5)),
        },
        "per_user_profiles": profiles,  # full detail for deep dive
    }


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Banana Audience Digest')
    parser.add_argument('paths', nargs='+',
                        help='Folder OR list of user-*-messages.json files')
    parser.add_argument('--top', type=int, default=0,
                        help='Limit to top N files (0 = all)')
    parser.add_argument('--out', type=str, default=None,
                        help='Output file path (default: stdout)')
    args = parser.parse_args()

    # Resolve: folder or explicit list of files
    json_files = []
    if len(args.paths) == 1 and os.path.isdir(args.paths[0]):
        folder = args.paths[0]
        json_files = [
            os.path.join(folder, f)
            for f in sorted(os.listdir(folder))
            if f.endswith('.json') and 'messages' in f
        ]
    else:
        for p in args.paths:
            if os.path.isfile(p) and p.endswith('.json'):
                json_files.append(p)
            elif os.path.isdir(p):
                json_files += [
                    os.path.join(p, f)
                    for f in sorted(os.listdir(p))
                    if f.endswith('.json') and 'messages' in f
                ]

    if not json_files:
        print(json.dumps({"error": "No JSON files found"}), ensure_ascii=False)
        sys.exit(1)

    if args.top > 0:
        json_files = json_files[:args.top]

    print(f"[banana-audience] Processing {len(json_files)} files...", file=sys.stderr)

    profiles = []
    for i, fp in enumerate(json_files):
        profile = extract_user_profile(fp)
        if profile:
            profiles.append(profile)
        if (i + 1) % 10 == 0:
            print(f"  → {i + 1}/{len(json_files)} files processed", file=sys.stderr)

    print(f"[banana-audience] Extracted {len(profiles)} valid profiles", file=sys.stderr)

    digest = aggregate_audience(profiles)

    output = json.dumps(digest, ensure_ascii=False, indent=2)

    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(output)
        print(f"[banana-audience] Saved to: {args.out}", file=sys.stderr)
        # Print a trimmed version to stdout for Claude (without per-user data)
        digest_no_users = {k: v for k, v in digest.items() if k != 'per_user_profiles'}
        print(json.dumps(digest_no_users, ensure_ascii=False, indent=2))
    else:
        print(output)


if __name__ == '__main__':
    main()
