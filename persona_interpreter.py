#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
persona_interpreter.py — Banana Pre-Analysis Engine
Runs locally, detects behavioral patterns, anomalies, and marketing signals.
Outputs a rich structured brief that Claude uses ONLY for high-level marketing interpretation.

Usage:
    python persona_interpreter.py <path.json>
    python persona_interpreter.py <path.json> --format md   # markdown for Claude
"""

import sys, io, json, re, math, argparse
from collections import Counter
from datetime import datetime
from pathlib import Path

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

SCRIPT_DIR   = Path(__file__).parent
DIGEST_SCRIPT = SCRIPT_DIR / 'persona_digest.py'


def load_digest(json_path: str) -> dict:
    import subprocess
    r = subprocess.run(
        [sys.executable, str(DIGEST_SCRIPT), json_path],
        capture_output=True, text=True, encoding='utf-8'
    )
    try:
        return json.loads(r.stdout)
    except Exception as e:
        print(f'[interpreter] Digest error: {e}', file=sys.stderr)
        sys.exit(1)


# ── Pattern detection rules ────────────────────────────────────────────────────

def detect_chronotype(hour_dist: dict, day_dist: dict, peak_hrs: list) -> dict:
    """Determine sleep/work schedule from temporal data."""
    # Morning: 6-11, Day: 12-17, Evening: 18-22, Night: 23-5
    h = {int(k): v for k, v in hour_dist.items()}
    morning = sum(h.get(i, 0) for i in range(6, 12))
    day_hrs  = sum(h.get(i, 0) for i in range(12, 18))
    evening = sum(h.get(i, 0) for i in range(18, 23))
    night   = sum(h.get(i, 0) for i in range(23, 24)) + sum(h.get(i, 0) for i in range(0, 6))
    total   = max(morning + day_hrs + evening + night, 1)

    m_pct = morning/total
    d_pct = day_hrs/total
    e_pct = evening/total
    n_pct = night/total

    if m_pct > 0.35:
        chrono = 'Жаворонок'
        desc   = 'Работает с утра, скорее всего офис или structured freelance'
    elif n_pct > 0.25:
        chrono = 'Сова'
        desc   = 'Активен ночью — творческий фрилансер или нестандартный график'
    elif e_pct > 0.35:
        chrono = 'Вечерний тип'
        desc   = 'Пик 18-22h — типичный офисный сотрудник или вечерний фрилансер'
    else:
        chrono = 'Голубь'
        desc   = 'Равномерное дневное распределение — свободный график'

    # Infer work type
    days = day_dist
    weekday_tot = sum(days.get(d, 0) for d in ['Monday','Tuesday','Wednesday','Thursday','Friday'])
    weekend_tot = sum(days.get(d, 0) for d in ['Saturday','Sunday'])
    w_ratio = weekday_tot / max(weekday_tot + weekend_tot, 1)

    if w_ratio < 0.6 and weekend_tot > 0:
        schedule = 'Фриланс/без графика (активен в выходные как в будни)'
    elif w_ratio > 0.75:
        schedule = 'Офисный/структурированный (резкий спад в выходные)'
    else:
        schedule = 'Гибридный график'

    best_day = max(days, key=days.get) if days else '?'
    worst_day = min(days, key=days.get) if days else '?'

    day_ru = {'Monday':'Понедельник','Tuesday':'Вторник','Wednesday':'Среда',
              'Thursday':'Четверг','Friday':'Пятница','Saturday':'Суббота','Sunday':'Воскресенье'}

    return {
        'type': chrono,
        'description': desc,
        'schedule': schedule,
        'morning_pct': round(m_pct*100),
        'evening_pct': round(e_pct*100),
        'night_pct': round(n_pct*100),
        'best_day': day_ru.get(best_day, best_day),
        'worst_day': day_ru.get(worst_day, worst_day),
        'activity_slots': _identify_slots(h),
    }


def _identify_slots(h: dict) -> list:
    """Find top 2 activity 'windows' of 2-3 consecutive hours."""
    total = max(sum(h.values()), 1)
    slots = []
    for start in range(0, 22):
        window = sum(h.get(i, 0) for i in range(start, start+3))
        slots.append((start, window/total))
    slots.sort(key=lambda x: x[1], reverse=True)
    # Deduplicate overlapping
    out, used = [], set()
    for start, pct in slots:
        if not any(abs(start-u) < 3 for u in used):
            out.append(f'{start:02d}:00-{(start+3)%24:02d}:00 UTC ({int(pct*100)}% активности)')
            used.add(start)
        if len(out) >= 2: break
    return out


def detect_communication_style(meta: dict, sigs: dict, samples: dict) -> dict:
    """Analyze how they communicate — broadcast vs dialogue."""
    rr      = meta.get('reply_rate_pct', 0)
    avg_len = meta.get('avg_msg_length_chars', 0)
    ttr     = meta.get('vocab_richness_ttr', 0)
    caps    = meta.get('caps_rage_msgs', 0)
    total   = meta.get('text_messages', 1)
    prof    = meta.get('profanity_count', 0)

    # Style
    if rr > 55 and avg_len < 100:
        style = 'Диалоговый (conversational)'
        style_desc = 'Много коротких ответов — живёт в диалоге, не монологе'
    elif rr < 25 and avg_len > 150:
        style = 'Вещательный (broadcast)'
        style_desc = 'Длинные сообщения без ответов — транслирует, не общается'
    elif rr > 40 and avg_len > 120:
        style = 'Смешанный (hybrid)'
        style_desc = 'Balances dialogue and announcements'
    else:
        style = 'Промо-машина'
        style_desc = 'Низкий reply rate + шаблонные сообщения = спам-стратегия'

    # Vocab richness interpretation
    if ttr > 0.25:
        vocab_signal = 'Богатый словарь (TTR>25%) — образованный, вдумчивый коммуникатор'
    elif ttr > 0.15:
        vocab_signal = 'Средний словарь — типичный пользователь'
    else:
        vocab_signal = 'Узкий словарь (TTR<15%) — использует повторяющиеся шаблоны'

    # Emotional signal
    caps_ratio = caps / max(total, 1)
    if caps_ratio > 0.06 and prof > 5:
        emotional = 'Высокая эмоциональная амплитуда (caps+мат>6%) — импульсивность, лабильность'
    elif caps_ratio > 0.03:
        emotional = 'Умеренная экспрессия — использует капс для акцента'
    else:
        emotional = 'Эмоционально сдержан в письме'

    # Pitches vs casual gap
    pitches = samples.get('pitch_templates', [])
    casual  = samples.get('casual_replies_sample', [])
    p_avg   = sum(len(p) for p in pitches) / max(len(pitches), 1)
    c_avg   = sum(len(c) for c in casual)  / max(len(casual), 1)
    facade_gap = 'Сильный разрыв' if p_avg > c_avg * 3 else 'Умеренный разрыв' if p_avg > c_avg else 'Консистентен'

    return {
        'style': style,
        'style_description': style_desc,
        'reply_rate': rr,
        'avg_length': avg_len,
        'vocab_signal': vocab_signal,
        'emotional_profile': emotional,
        'facade_vs_casual': f'{facade_gap} между профессиональным образом и живой речью',
        'self_promoter': sigs.get('is_self_promoter', False),
    }


def detect_social_graph(chats_data: dict, cont: dict) -> dict:
    """Analyze reach, depth, and quality of connections."""
    unique  = chats_data.get('total_unique_chats', 0)
    top10   = chats_data.get('top_10', [])
    cat_dist = chats_data.get('category_distribution', {})
    domains = cont.get('top_domains_shared', {})

    # Concentration: does one chat dominate?
    if top10:
        top_count  = top10[0]['count'] if top10 else 0
        all_counts = sum(c['count'] for c in top10)
        top_ratio  = top_count / max(all_counts, 1)
    else:
        top_ratio = 0

    if top_ratio > 0.4:
        concentration = 'Высокая — один чат доминирует (тесное сообщество)'
    elif top_ratio > 0.2:
        concentration = 'Средняя — 2-3 ключевых чата'
    else:
        concentration = 'Низкая — активность размазана по многим чатам'

    # Reach category
    if unique > 100:
        reach = f'Широкий охват ({unique} чатов) — может быть KOL в нише'
    elif unique > 50:
        reach = f'Средний охват ({unique} чатов)'
    else:
        reach = f'Узкий охват ({unique} чатов) — tight community'

    # Dominant platform/domain from domains
    top_dom = list(domains.keys())[:3] if domains else []

    # Category profile
    promo_chats  = cat_dist.get('активность / взаимный', 0) + cat_dist.get('активность / взаимный пиар', 0)
    biz_chats    = cat_dist.get('бизнес / нетворкинг', 0)
    freelance_ch = cat_dist.get('freelance / работа', 0)
    design_ch    = cat_dist.get('дизайн / визуал', 0)

    category_insights = []
    if promo_chats > 10:
        category_insights.append(f'Взаимный пиар — {promo_chats} чатов: ищет видимость через обмен')
    if biz_chats > 5:
        category_insights.append(f'Нетворкинг — {biz_chats} чатов: строит деловые связи')
    if freelance_ch > 5:
        category_insights.append(f'Фриланс/работа — {freelance_ch} чатов: активно ищет заказы')

    # Anomalies in domains
    domain_anomalies = []
    if 'behance.net' in domains and 'instagram.com' not in domains:
        domain_anomalies.append('Behance активен, Instagram не упоминается — противоречие с pitch')
    if domains.get('t.me', 0) > 50:
        domain_anomalies.append(f't.me ссылок: {domains["t.me"]} — активный Telegram-нетворкер')

    return {
        'unique_chats': unique,
        'reach_assessment': reach,
        'connection_concentration': concentration,
        'top_platforms': top_dom,
        'category_insights': category_insights,
        'domain_anomalies': domain_anomalies,
        'likely_role': _infer_community_role(unique, top_ratio, cat_dist),
    }


def _infer_community_role(unique, top_ratio, cats) -> str:
    promo = cats.get('активность / взаимный', 0) + cats.get('активность / взаимный пиар', 0)
    if unique > 80 and promo > 10:
        return 'Активный промоутер (широкий охват, акцент на взаимный пиар)'
    elif unique > 100 and top_ratio < 0.15:
        return 'Сеть-строитель (много слабых связей, нет core community)'
    elif top_ratio > 0.35:
        return 'Ядро сообщества (глубокое участие в 1-2 ключевых чатах)'
    else:
        return 'Участник (средняя вовлечённость в нескольких сообществах)'


def detect_content_signals(cont: dict, meta: dict) -> dict:
    """Analyze content topics, interests, and publishing patterns."""
    words   = cont.get('top_40_words', {})
    emojis  = cont.get('top_emojis', {})
    domains = cont.get('top_domains_shared', {})
    media   = cont.get('media_usage', {})

    # Topic clusters from words
    topic_clusters = _cluster_topics(words)

    # Most-used emoji signal
    top_emoji = list(emojis.keys())[:3] if emojis else []
    emoji_vibe = _emoji_vibe(top_emoji)

    # Media preferences
    doc_heavy  = media.get('document', 0) > 50
    voice_user = media.get('voice_message', 0) > 10
    link_user  = media.get('link_preview', 0) > 30

    media_signal = []
    if doc_heavy:   media_signal.append('Активно шарит файлы/документы')
    if voice_user:  media_signal.append('Использует войсы — склонен к аудиальному контакту')
    if link_user:   media_signal.append('Много ссылок — контент-шарер, куратор')

    # Portfolio/promo signal
    portfolio_words = {'портфолио', 'portfolio', 'behance', 'dribbble', 'gallery', 'sayt', 'сайт'}
    portfolio_score = sum(words.get(w, 0) for w in portfolio_words)

    return {
        'topic_clusters': topic_clusters,
        'top_emoji_signal': emoji_vibe,
        'media_preferences': media_signal,
        'portfolio_focus_score': portfolio_score,
        'content_type': _infer_content_type(words, meta),
    }


def _cluster_topics(words: dict) -> list:
    clusters = {
        'Дизайн/Визуал':     ['дизайн','design','графич','웹','behance','визуал','логотип','бренд','шрифт'],
        'Фотография':        ['фотограф','съемк','снимал','фотосессия','модель','портрет','студия'],
        'Маркетинг/SMM':     ['маркетинг','таргет','smm','реклам','контент','охват','продвиж'],
        'Фриланс/Продажи':   ['фриланс','заказ','клиент','услуг','портфолио','стоимость','цена'],
        'IT/Разработка':     ['программ','код','python','javascript','разработ','сайт','веб'],
        'Бизнес/Нетворкинг': ['бизнес','партнер','нетворк','инвест','проект'],
    }
    result = []
    for name, kws in clusters.items():
        score = sum(words.get(k, 0) for k in kws)
        if score > 0:
            result.append({'cluster': name, 'score': score})
    result.sort(key=lambda x: x['score'], reverse=True)
    return result[:4]


def _emoji_vibe(top3: list) -> str:
    warm   = {'🫶','❤️','🙏','😊','💕','🥰','💫','✨'}
    energy = {'🔥','⚡','💪','🚀','😎','🤙'}
    biz    = {'💼','📊','✅','💡','🎯','📈'}
    for e in top3:
        if e in warm:   return f'Тёплый/эмпатичный тон (emoji: {" ".join(top3)})'
        if e in energy: return f'Энергичный/драйвовый тон (emoji: {" ".join(top3)})'
        if e in biz:    return f'Деловой/профессиональный тон (emoji: {" ".join(top3)})'
    return f'Нейтральный или смешанный ({" ".join(top3)})'


def _infer_content_type(words: dict, meta: dict) -> str:
    avg_len = meta.get('avg_msg_length_chars', 0)
    if avg_len > 200:
        return 'Long-form — пишет развёрнуто, объяснения и описания'
    elif avg_len < 60:
        return 'Short-form — чаты, быстрые реакции, реплики'
    else:
        return 'Mid-form — смешанный: бывает развёрнуто, бывает коротко'


def detect_anomalies(digest: dict) -> list:
    """Find contradictions and non-obvious signals worth Claude's attention."""
    meta   = digest.get('meta', {})
    act    = digest.get('activity', {})
    chats  = digest.get('chats', {})
    cont   = digest.get('content', {})
    sigs   = digest.get('signals', {})
    samp   = digest.get('samples', {})

    anomalies = []
    rr       = meta.get('reply_rate_pct', 0)
    avg_len  = meta.get('avg_msg_length_chars', 0)
    unique_c = chats.get('total_unique_chats', 0)
    pitches  = samp.get('pitch_templates', [])
    words    = cont.get('top_40_words', {})
    doms     = cont.get('top_domains_shared', {})
    peak_hrs = act.get('peak_hours_utc', [])

    # Contradiction: high reach + low reply = broadcast spam
    if unique_c > 80 and rr < 30 and sigs.get('is_self_promoter'):
        anomalies.append({
            'type': 'CONTRADICTION',
            'signal': f'{unique_c} чатов + reply_rate={rr}% + promoter',
            'interpretation': 'Массовая рассылка с минимальным вовлечением — антиконверсионная стратегия'
        })

    # Night activity spike
    h = {int(k): v for k, v in act.get('hour_distribution', {}).items()}
    night = sum(h.get(i, 0) for i in list(range(23, 24)) + list(range(0, 5)))
    total_h = max(sum(h.values()), 1)
    if night/total_h > 0.15:
        anomalies.append({
            'type': 'STRESS_SIGNAL',
            'signal': f'Ночная активность {int(night/total_h*100)}%',
            'interpretation': 'Повышенная ночная активность — возможный стресс, нестабильный режим или timezone шифт'
        })

    # Behance heavy but no Instagram
    behance = doms.get('behance.net', 0)
    instagram = doms.get('instagram.com', 0)
    if behance > 20 and instagram < 5:
        anomalies.append({
            'type': 'PLATFORM_MISMATCH',
            'signal': f'Behance={behance} ссылок, Instagram={instagram}',
            'interpretation': 'Декларирует Instagram-присутствие в pitch но реально живёт на Behance'
        })

    # Very short avg message but many pitches — copy-paste spammer
    p_avg_len = sum(len(p) for p in pitches) / max(len(pitches), 1) if pitches else 0
    if p_avg_len > 200 and avg_len < 80 and len(pitches) >= 2:
        anomalies.append({
            'type': 'PERSONA_SPLIT',
            'signal': f'pitch_avg={int(p_avg_len)}ch vs general_avg={int(avg_len)}ch',
            'interpretation': 'Профессиональный образ существует ТОЛЬКО в копипаст-питче, реальная коммуникация очень короткая'
        })

    # High caps + high profanity together
    caps = meta.get('caps_rage_msgs', 0)
    prof = meta.get('profanity_count', 0)
    total_txt = meta.get('text_messages', 1)
    if caps/total_txt > 0.04 and prof > 10:
        anomalies.append({
            'type': 'HIGH_VOLATILITY',
            'signal': f'caps={caps} ({int(caps/total_txt*100)}%) + profanity={prof}',
            'interpretation': 'Высокая эмоциональная лабильность — реагирует остро; чувствителен к тону обращения'
        })

    # Peak hour anomaly: active in unusual hours
    if peak_hrs and len(peak_hrs) >= 1:
        peak = peak_hrs[0]
        if 2 <= peak <= 5:
            anomalies.append({
                'type': 'TIMEZONE_ANOMALY',
                'signal': f'Peak UTC={peak}h',
                'interpretation': 'Пик в 2-5 UTC — либо глубокая ночь по МСК (бессонница/нестандартный режим) либо нестандартный часовой пояс'
            })

    return anomalies


# ── Linguistic pattern analysis ───────────────────────────────────────────────

def detect_linguistic_patterns(digest: dict) -> dict:
    """
    Analyse actual message corpus for linguistic errors, code-switching,
    filler words, sentence structure, and education-level signals.
    """
    samp  = digest.get('samples', {})
    meta  = digest.get('meta', {})
    cont  = digest.get('content', {})

    pitches = samp.get('pitch_templates', [])
    casual  = samp.get('casual_replies_sample', [])
    all_samples = pitches + casual
    full_text = ' '.join(all_samples)

    # ── 1. Common Russian spelling/grammar errors ─────────────────────────────
    error_checks = [
        (r'\bвообщем\b',            'вообщем → вообще'),
        (r'\bпошол\b',               'пошол → пошёл'),
        (r'\bдля\s+того\s+что\b',   'для того что → для того чтобы'),
        (r'\bнехватает\b',           'нехватает → не хватает'),
        (r'\bнесмотря\s+на\s+то\b', 'несмотря на то → норм, check agreement'),
        (r'\bодеть\b',               'одеть → надеть (частая ошибка)'),
        (r'\bложить\b',              'ложить → класть'),
        (r'\b(я|мы|ты|он|она)\s+(боюс|смеюс|надеюс)\b', 'мягкий знак в -сь формах'),
    ]
    found_errors = []
    for pattern, note in error_checks:
        if re.search(pattern, full_text, re.IGNORECASE):
            found_errors.append(note)

    # ── 2. Missing punctuation signal ────────────────────────────────────────
    no_punct_ratio = sum(1 for s in casual if s and not re.search(r'[.!?,]', s)) / max(len(casual), 1)
    if no_punct_ratio > 0.7:
        punct_signal = f'Почти без пунктуации ({int(no_punct_ratio*100)}%) — поток сознания'
    elif no_punct_ratio > 0.4:
        punct_signal = f'Умеренное игнорирование пунктуации ({int(no_punct_ratio*100)}%)'
    else:
        punct_signal = 'Использует пунктуацию — структурированный стиль'

    # ── 3. Code-switching ────────────────────────────────────────────────────
    ru_words = re.findall(r'[а-яёА-ЯЁ]{3,}', full_text)
    en_words = re.findall(r'[a-zA-Z]{3,}', full_text)
    total_w  = max(len(ru_words) + len(en_words), 1)
    en_ratio = len(en_words) / total_w
    if en_ratio > 0.25:
        codesw = f'Активный code-switching ({int(en_ratio*100)}% англ.) — бизнес/IT среда'
    elif en_ratio > 0.1:
        codesw = f'Умеренный ({int(en_ratio*100)}% англ.) — профессиональная терминология'
    else:
        codesw = f'Преимущественно русский ({int((1-en_ratio)*100)}%)'

    # ── 4. Filler words / speech parasites ───────────────────────────────────
    filler_words = ['ну ', 'короче', 'типа ', 'как бы', 'вот ', 'блин ', 'окей', 'ладно']
    filler_counts = [(f.strip(), len(re.findall(r'\b' + re.escape(f.strip()) + r'\b',
                      full_text.lower()))) for f in filler_words]
    filler_counts = [(f, c) for f, c in filler_counts if c > 0]
    total_fillers = sum(c for _, c in filler_counts)
    if total_fillers > 10:
        filler_signal = f'Много паразитов ({total_fillers}): ' + ', '.join(f'{f}({c})' for f, c in sorted(filler_counts, key=lambda x: -x[1])[:3])
    elif total_fillers > 2:
        filler_signal = 'Умеренно: ' + ', '.join(f'{f}({c})' for f, c in sorted(filler_counts, key=lambda x: -x[1])[:3])
    else:
        filler_signal = 'Мало паразитов — чистая речь'

    # ── 5. Question frequency ────────────────────────────────────────────────
    q_count = full_text.count('?')
    q_ratio = q_count / max(meta.get('text_messages', 1), 1)
    if q_ratio > 0.12:
        q_signal = f'Часто задаёт вопросы ({int(q_ratio*100)}%) — вовлекает/curious'
    elif q_ratio > 0.04:
        q_signal = f'Нормальная частота вопросов ({int(q_ratio*100)}%)'
    else:
        q_signal = f'Редко спрашивает ({int(q_ratio*100)}%) — больше транслирует'

    # ── 6. Self-reference (narcissism marker) ────────────────────────────────
    self_words = ['я ', 'меня', 'мне', 'мой', 'моя', 'моё']
    self_count = sum(full_text.lower().count(w) for w in self_words)
    word_total = max(len(full_text.split()), 1)
    self_ratio = self_count / word_total
    if self_ratio > 0.08:
        self_signal = f'Высокая самореференция ({int(self_ratio*100)}% слов = я/мне/моё) — нарциссизм-маркер'
    elif self_ratio > 0.04:
        self_signal = f'Нормальная самореференция ({int(self_ratio*100)}%)'
    else:
        self_signal = 'Низкая — ориентирован на других'

    # ── 7. Repetitive phrases / template detection ────────────────────────────
    three_grams = Counter()
    for msg in casual + pitches:
        ws = msg.lower().split()
        for i in range(len(ws) - 2):
            gram = ' '.join(ws[i:i+3])
            if len(gram) > 8:
                three_grams[gram] += 1
    repeated = [(g, c) for g, c in three_grams.most_common(5) if c >= 2]
    if len(repeated) > 3:
        template_signal = f'Высокая шаблонность — {len(repeated)} повторяющихся конструкций'
    elif repeated:
        template_signal = 'Умеренная шаблонность: ' + '; '.join(f'"{g}"({c}x)' for g, c in repeated[:2])
    else:
        template_signal = 'Аутентичная речь — низкая шаблонность'

    # ── 8. Sentence complexity ───────────────────────────────────────────────
    sentences = [s.strip() for s in re.split(r'[.!?]+', full_text) if s.strip()]
    avg_sw = sum(len(s.split()) for s in sentences) / max(len(sentences), 1)
    if avg_sw > 15:
        complexity = f'Сложные предложения ({avg_sw:.0f} слов ср.) — развёрнутое мышление'
    elif avg_sw > 7:
        complexity = f'Средняя сложность ({avg_sw:.0f} слов)'
    else:
        complexity = f'Фрагментарно ({avg_sw:.0f} слов) — телеграф-стиль'

    # ── 9. Education estimate ────────────────────────────────────────────────
    ttr = meta.get('vocab_richness_ttr', 0)
    unique_v = meta.get('unique_vocab_size', 0)
    if ttr > 0.22 and unique_v > 1000 and len(found_errors) < 2:
        edu = 'Высшее образование (богатый словарь + мало грамматических ошибок)'
    elif ttr > 0.15 and len(found_errors) < 3:
        edu = 'Среднее/незаконченное высшее'
    else:
        edu = 'Образование невысокое или намеренно пишет неформально'

    return {
        'grammar_errors':      found_errors,
        'punct_signal':        punct_signal,
        'code_switching':      codesw,
        'filler_words':        filler_signal,
        'question_frequency':  q_signal,
        'self_reference':      self_signal,
        'template_level':      template_signal,
        'sentence_complexity': complexity,
        'education_estimate':  edu,
    }


# ── Smart sample deduplication & signal selection ────────────────────────────

def _deduplicate_samples(samples: list, max_out: int = 8) -> list:
    """
    Remove exact and near-duplicate messages.
    Keep only signal-rich ones based on emotional/behavioural markers.
    """
    seen, unique = set(), []
    for s in samples:
        if not s or len(s) < 5:
            continue
        norm = re.sub(r'\s+', ' ', s.lower().strip())[:60]
        if norm in seen:
            continue
        seen.add(norm)
        unique.append(s)

    def _score(msg: str) -> float:
        score, m = 0.0, msg.lower()
        # Emotional highlights
        if any(w in m for w in ['блять', 'бля', 'пизд', 'нах', 'ебат', 'охуе']): score += 3
        if any(e in msg for e in ['😭','🔥','💔','😂','🥺','🤯']): score += 2
        if '?' in msg: score += 1.5
        if 20 < len(msg) < 130: score += 1
        # Reveals aspirations/plans
        if any(w in m for w in ['хочу', 'мечтаю', 'планирую', 'куплю', 'займусь', 'собираюсь']): score += 2
        # Reveals life context
        if any(w in m for w in ['муж', 'жена', 'мама', 'папа', 'ребён', 'парень', 'подруг']): score += 1.5
        # Self-revealing
        if re.search(r'\bя \b|\bмне \b|\bменя \b', m): score += 0.5
        # Generic / noise — penalise
        if m.strip().rstrip('!?. ') in ('спасибо', 'ок', 'хорошо', 'ладно', 'понял', 'да', 'нет', 'окей'): score -= 3
        return score

    return sorted(unique, key=_score, reverse=True)[:max_out]


def _select_best_pitch(pitches: list) -> str:
    """Pick most informative pitch — one with name, service, price signal."""
    if not pitches:
        return 'НЕТ'
    best, best_score = pitches[0], 0
    for p in pitches:
        s, pl = 0, p.lower()
        if re.search(r'зовут|меня|имя', pl): s += 2
        if re.search(r'\d+', p): s += 1
        if re.search(r'услуг|помог|предлаг|занима|специализ', pl): s += 2
        if 80 < len(p) < 400: s += 1
        if s > best_score:
            best_score, best = s, p
    return best[:280]


def build_interpreted_brief(digest: dict, json_path: str) -> str:
    """
    Builds a ~600-800 token INTERPRETED brief.
    Python already does the pattern recognition. Claude only adds marketing layer.
    """
    meta   = digest.get('meta', {})
    act    = digest.get('activity', {})
    chats  = digest.get('chats', {})
    cont   = digest.get('content', {})
    sigs   = digest.get('signals', {})
    samp   = digest.get('samples', {})

    chrono   = detect_chronotype(act.get('hour_distribution', {}), act.get('day_distribution', {}), act.get('peak_hours_utc', []))
    comm     = detect_communication_style(meta, sigs, samp)
    social   = detect_social_graph(chats, cont)
    content  = detect_content_signals(cont, meta)
    anomalies = detect_anomalies(digest)

    uid = re.search(r'user-(\d+)', Path(json_path).stem)
    uid_str = uid.group(1) if uid else Path(json_path).stem

    # ── Linguistic patterns ───────────────────────────────────────────────────
    ling = detect_linguistic_patterns(digest)

    # ── Deduplicated, signal-ranked samples ──────────────────────────────────
    pitches_raw = samp.get('pitch_templates', [])
    casual_raw  = samp.get('casual_replies_sample', [])

    best_pitch  = _select_best_pitch(pitches_raw)
    best_casual = _deduplicate_samples(casual_raw, max_out=7)
    casual_s    = ' || '.join(f'"{m}"' for m in best_casual)

    # ── Compact reference stats ───────────────────────────────────────────────
    top_words = list(cont.get('top_40_words', {}).keys())[:12]
    emojis    = ''.join(list(cont.get('top_emojis', {}).keys())[:6])
    domains   = ', '.join(f'{d}:{c}' for d, c in list(cont.get('top_domains_shared', {}).items())[:5])

    lines = [
        f"╔═══════════════════════════════════════════════╗",
        f"  BANANA PRE-ANALYSIS: USER {uid_str}",
        f"  Python уже обнаружил паттерны — добавь маркетинговый слой.",
        f"╚═══════════════════════════════════════════════╝",
        "",
        "── STATS ─────────────────────────────────────────",
        f"{meta.get('total_messages')}msg | txt={meta.get('text_messages')} | reply={meta.get('reply_rate_pct')}% | "
        f"chats={chats.get('total_unique_chats')} | avg_len={meta.get('avg_msg_length_chars')}ch | "
        f"TTR={meta.get('vocab_richness_ttr')} | caps={meta.get('caps_rage_msgs')} | "
        f"profanity={meta.get('profanity_count')} | span={meta.get('date_range',{}).get('span_days')}d",
        f"words({len(top_words)}): {', '.join(top_words)}",
        f"emoji: {emojis} | domains: {domains}",
        "",
        "── ХРОНОТИП ──────────────────────────────────────",
        f"{chrono['type']} | {chrono['description']}",
        f"График: {chrono['schedule']} | Лучший: {chrono['best_day']} | Худший: {chrono['worst_day']}",
        f"Окна: {'; '.join(chrono.get('activity_slots', []))}",
        f"Утро {chrono['morning_pct']}% / Вечер {chrono['evening_pct']}% / Ночь {chrono['night_pct']}%",
        "",
        "── СТИЛЬ КОММУНИКАЦИИ ────────────────────────────",
        f"{comm['style']} — {comm['style_description']}",
        f"Словарь: {comm['vocab_signal']}",
        f"Эмоции: {comm['emotional_profile']}",
        f"Фасад vs реальность: {comm['facade_vs_casual']}",
        "",
        "── ЛИНГВИСТИКА ───────────────────────────────────",
        f"Образование: {ling['education_estimate']}",
        f"Code-switching: {ling['code_switching']}",
        f"Пунктуация: {ling['punct_signal']}",
        f"Паразиты речи: {ling['filler_words']}",
        f"Вопросы: {ling['question_frequency']}",
        f"Самореференция: {ling['self_reference']}",
        f"Шаблонность: {ling['template_level']}",
        f"Сложность: {ling['sentence_complexity']}",
    ]
    if ling['grammar_errors']:
        lines.append(f"Грамматика: ОШИБКИ: {'; '.join(ling['grammar_errors'])}")

    lines += [
        "",
        "── СОЦИАЛЬНЫЙ ГРАФ ───────────────────────────────",
        f"{social['reach_assessment']}",
        f"Концентрация: {social['connection_concentration']}",
        f"Роль: {social['likely_role']}",
    ]
    if social['category_insights']:
        lines.append('; '.join(social['category_insights']))
    if social['domain_anomalies']:
        lines.append('Аномалии: ' + '; '.join(social['domain_anomalies']))

    lines += [
        "",
        "── КОНТЕНТ ───────────────────────────────────────",
        f"{content['content_type']} | {content['top_emoji_signal']}",
    ]
    for tc in content['topic_clusters'][:3]:
        lines.append(f"  cluster={tc['cluster']} score={tc['score']}")
    if content['media_preferences']:
        lines.append('; '.join(content['media_preferences']))

    if anomalies:
        lines += ["", "── АНОМАЛИИ И ПРОТИВОРЕЧИЯ ───────────────────────"]
        for a in anomalies:
            lines += [f"[{a['type']}] {a['signal']}", f"  → {a['interpretation']}"]

    lines += [
        "",
        "── ОБРАЗЦЫ РЕЧИ (дедуплицированы, отобраны по сигналу) ─",
        f"BEST_PITCH: {best_pitch}",
        f"CASUAL_TOP7: {casual_s}",
        "",
        "════════════════════════════════════════════════════════",
        "ЗАДАЧА CLAUDE: напиши 7 HTML-блоков маркетингового анализа.",
        "Используй CSS классы ai-card / ai-verdict. Язык: русский.",
        "Блоки: 1)Психолингвистика 2)Скрытые боли 3)Покупатель",
        "4)Соцграф 5)Тайминг 6)Маркетинговый бриф 7)Вердикт",
        "════════════════════════════════════════════════════════",
    ]
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description='Banana Persona Interpreter — pre-analysis engine')
    parser.add_argument('json_path', help='Path to user-*-messages.json')
    parser.add_argument('--format', choices=['text', 'json'], default='text',
                        help='Output format: text (for Claude) or json (structured data)')
    args = parser.parse_args()

    print(f'[interpreter] Loading digest...', file=sys.stderr)
    digest = load_digest(args.json_path)

    if args.format == 'json':
        meta   = digest.get('meta', {})
        act    = digest.get('activity', {})
        chats  = digest.get('chats', {})
        cont   = digest.get('content', {})
        sigs   = digest.get('signals', {})
        result = {
            'chronotype':    detect_chronotype(act.get('hour_distribution',{}), act.get('day_distribution',{}), act.get('peak_hours_utc',[])),
            'communication': detect_communication_style(meta, sigs, digest.get('samples',{})),
            'social_graph':  detect_social_graph(chats, cont),
            'content':       detect_content_signals(cont, meta),
            'anomalies':     detect_anomalies(digest),
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        brief = build_interpreted_brief(digest, args.json_path)
        print(brief)


if __name__ == '__main__':
    main()
