"""Персональный планировщик AI Compass: недельный план, следующие шаги, статистика дневника и угол компаса."""

from __future__ import annotations

import datetime as dt
from typing import Any

# Цели знакомства при первом входе
ONBOARDING_GOALS: list[dict[str, str]] = [
    {
        "key": "discover",
        "title_ru": "Найти свои интересы",
        "title_kk": "Өз қызығушылықтарымды табу",
        "desc_ru": "Попробовать разные темы короткими шагами без давления.",
        "desc_kk": "Қысымсыз қысқа қадамдармен түрлі тақырыптарды байқап көру.",
    },
    {
        "key": "habit",
        "title_ru": "Выстроить мягкий ритм",
        "title_kk": "Жұмсақ ырғақ қалыптастыру",
        "desc_ru": "Уделять 5–15 минут в день себе и маленьким открытиям.",
        "desc_kk": "Өзіме және шағын жаңалықтарға күніне 5–15 минут бөлу.",
    },
    {
        "key": "clarity",
        "title_ru": "Лучше понимать себя",
        "title_kk": "Өзімді жақсырақ түсіну",
        "desc_ru": "Замечать, что даёт энергию, через тесты и дневник.",
        "desc_kk": "Тесттер мен күнделік арқылы не қуат беретінін байқау.",
    },
    {
        "key": "gentle_steps",
        "title_ru": "Вернуть вдохновение",
        "title_kk": "Шабытты қайта ояту",
        "desc_ru": "Начать с одного лёгкого эксперимента на этой неделе.",
        "desc_kk": "Осы аптада бір жеңіл тәжірибеден бастау.",
    },
]

# Базовые интересы для выбора при знакомстве
ONBOARDING_INTERESTS: list[dict[str, str]] = [
    {
        "slug": "languages",
        "title_ru": "Языки и общение",
        "title_kk": "Тілдер және қарым-қатынас",
        "icon_key": "globe",
        "accent_color": "mint",
    },
    {
        "slug": "travel",
        "title_ru": "Путешествия",
        "title_kk": "Саяхат",
        "icon_key": "map",
        "accent_color": "yellow",
    },
    {
        "slug": "learning",
        "title_ru": "Обучение",
        "title_kk": "Оқу және даму",
        "icon_key": "book",
        "accent_color": "indigo",
    },
    {
        "slug": "content",
        "title_ru": "Создание контента",
        "title_kk": "Контент жасау",
        "icon_key": "camera",
        "accent_color": "peach",
    },
    {
        "slug": "style",
        "title_ru": "Одежда и стиль",
        "title_kk": "Киім және стиль",
        "icon_key": "shirt",
        "accent_color": "lavender",
    },
    {
        "slug": "cars",
        "title_ru": "Автомобили",
        "title_kk": "Автокөліктер",
        "icon_key": "car",
        "accent_color": "teal",
    },
]

# Конкретные шаги (5–15 минут) по интересам
INTEREST_MICRO_ACTIONS: dict[str, list[dict[str, Any]]] = {
    "languages": [
        {
            "action_key": "lang_5_phrases",
            "title_ru": "Выучи 5 живых фраз на новом языке",
            "title_kk": "Жаңа тілде 5 жанды сөз тіркесін жатта",
            "desc_ru": "Прочитай вслух 5 простых приветствий или фраз из разговорника и отметь, какая звучит приятнее.",
            "desc_kk": "Тілашардан 5 қарапайым сәлемдесуді дауыстап оқып, қайсысы көбірек ұнайтынын байқа.",
            "duration_minutes": 5,
        },
        {
            "action_key": "lang_dialogue_10",
            "title_ru": "Послушай 10-минутный диалог носителей",
            "title_kk": "Тіл иелерінің 10 минуттық диалогын тыңда",
            "desc_ru": "Включи короткий подкаст или видео с субтитрами, не стараясь понять каждое слово — просто поймай ритм.",
            "desc_kk": "Әр сөзді аударуға тырыспай, субтитрі бар қысқа видео не подкаст қосып, сөйлеу ырғағын сезін.",
            "duration_minutes": 10,
        },
        {
            "action_key": "lang_note_15",
            "title_ru": "Напиши 3 предложения о своём дне на изучаемом языке",
            "title_kk": "Үйреніп жүрген тілде күнің туралы 3 сөйлем жаз",
            "desc_ru": "Не проверяй строго грамматику — просто попробуй передать настроение простыми словами.",
            "desc_kk": "Грамматиканы қатал тексермей, көңіл күйіңді қарапайым сөздермен жеткізіп көр.",
            "duration_minutes": 15,
        },
    ],
    "travel": [
        {
            "action_key": "travel_micro_walk",
            "title_ru": "Мини-маршрут по незнакомой улице",
            "title_kk": "Таныс емес көшемен шағын серуен",
            "desc_ru": "Сверни на новую дорогу или открой панорамы города мечты на 10 минут и найди 2 уютных места.",
            "desc_kk": "Жаңа көшеге бұрыл немесе армандаған қаланың картасын 10 минут қарап, 2 жайлы орын тап.",
            "duration_minutes": 10,
        },
        {
            "action_key": "travel_wishlist_5",
            "title_ru": "Сохрани 3 места, куда хочется заглянуть",
            "title_kk": "Барғың келетін 3 орынды белгілеп қой",
            "desc_ru": "Выпиши 3 необычных кафе, парка или города и коротко отметь, что именно в них притягивает.",
            "desc_kk": "3 ерекше саябақ, кафе немесе қаланы жазып алып, олардың несімен баурайтынын белгіле.",
            "duration_minutes": 5,
        },
        {
            "action_key": "travel_culture_15",
            "title_ru": "Короткий очерк о культуре другой страны",
            "title_kk": "Басқа елдің мәдениеті туралы қысқа шолу",
            "desc_ru": "Посмотри 15-минутное видео о повседневной жизни в другой стране и выпиши одну удивившую деталь.",
            "desc_kk": "Өзге елдің күнделікті өмірі туралы 15 минуттық видео көріп, таңғалдырған бір детальды түртіп ал.",
            "duration_minutes": 15,
        },
    ],
    "learning": [
        {
            "action_key": "learn_3_theses",
            "title_ru": "Идея в 3 тезисах за 10 минут",
            "title_kk": "10 минутта бір идеяны 3 тезиспен жазу",
            "desc_ru": "Прочитай короткую заметку или посмотри ролик по новой теме и сформулируй 3 главные мысли своими словами.",
            "desc_kk": "Жаңа тақырып бойынша қысқа жазба оқып, 3 басты ойды өз сөзіңмен түйінде.",
            "duration_minutes": 10,
        },
        {
            "action_key": "learn_curiosity_5",
            "title_ru": "Один вопрос, на который давно хотелось узнать ответ",
            "title_kk": "Бұрыннан білгің келген бір сұраққа жауап тап",
            "desc_ru": "Удели 5 минут поиску ясного объяснения одного явления, которое вызывало любопытство.",
            "desc_kk": "Қызығушылығыңды оятқан бір құбылыстың қарапайым түсіндірмесін табуға 5 минут бөл.",
            "duration_minutes": 5,
        },
        {
            "action_key": "learn_sketch_15",
            "title_ru": "Сделай простую схему новой темы",
            "title_kk": "Жаңа тақырыптың қарапайым сызбасын сыз",
            "desc_ru": "Нарисуй на листе 4–5 ключевых блоков, чтобы увидеть, как идеи связаны между собой.",
            "desc_kk": "Ойлардың өзара байланысын көру үшін қағазға 4–5 негізгі бөліктен сызба жаса.",
            "duration_minutes": 15,
        },
    ],
    "style": [
        {
            "action_key": "style_accent_5",
            "title_ru": "Собери смелый цветовой акцент",
            "title_kk": "Образдағы батыл түс үйлесімін таңда",
            "desc_ru": "Попробуй сочетать 2 оттенка или деталь гардероба, которые обычно не ставишь рядом.",
            "desc_kk": "Әдетте бірге кимейтін 2 реңкті немесе детальды үйлестіріп көр.",
            "duration_minutes": 5,
        },
        {
            "action_key": "style_moodboard_10",
            "title_ru": "Мини-подборка из 5 вдохновляющих образов",
            "title_kk": "Шабыт беретін 5 образ топтамасы",
            "desc_ru": "Сохрани 5 примеров стиля, в которых тебе хочется чувствовать себя свободно и уверенно.",
            "desc_kk": "Өзіңді еркін әрі сенімді сезінгің келетін 5 стиль үлгісін сақтап ал.",
            "duration_minutes": 10,
        },
    ],
    "cars": [
        {
            "action_key": "cars_design_10",
            "title_ru": "Разбери детали дизайна одной модели",
            "title_kk": "Бір модельдің дизайн детальдарын қарап шық",
            "desc_ru": "Сравни салон и линии кузова двух разных автомобилей — что вызывает больше симпатии и почему?",
            "desc_kk": "Екі түрлі көліктің салоны мен пішінін салыстырып, қайсысы несімен ұнайтынын байқа.",
            "duration_minutes": 10,
        },
        {
            "action_key": "cars_tech_5",
            "title_ru": "Познакомься с одной новой автотехнологией",
            "title_kk": "Бір жаңа автотехнологиямен таныс",
            "desc_ru": "Почитай 5 минут про ассистенты водителя или электромобили и отметь, что кажется полезным.",
            "desc_kk": "Жүргізуші көмекшілері немесе электромобильдер туралы 5 минут оқып, пайдалы тұсын белгіле.",
            "duration_minutes": 5,
        },
    ],
    "content": [
        {
            "action_key": "content_5_frames",
            "title_ru": "Сними 5 кадров о своём дне",
            "title_kk": "Күнің туралы 5 кадр түсір",
            "desc_ru": "Сделай 5 простых фото деталей вокруг: свет из окна, чашка, улица — без постановки и фильтров.",
            "desc_kk": "Айналаңдағы қарапайым сәттерді сүзгісіз 5 фотоға түсір: терезе жарығы, шыныаяқ, көше.",
            "duration_minutes": 10,
        },
        {
            "action_key": "content_micro_story",
            "title_ru": "Набросай короткую историю в 4 строках",
            "title_kk": "4 жолдан тұратын қысқа оқиға жаз",
            "desc_ru": "Опиши одну маленькую мысль или наблюдение так, как рассказала бы близкой подруге.",
            "desc_kk": "Бір шағын ойыңды немесе байқағаныңды жақын досыңа айтып бергендей жазып көр.",
            "duration_minutes": 5,
        },
    ],
}

# Углы поворота стрелки компаса для каждого фокуса (в градусах)
FOCUS_ANGLES: dict[str, float] = {
    "languages": -52.0,
    "travel": -14.0,
    "learning": 26.0,
    "content": 64.0,
    "style": 106.0,
    "cars": -96.0,
    "general": -42.0,
}


def should_reduce_motion(user_reduce_animations: bool, system_reduced: bool = False) -> bool:
    """Определяет, нужно ли показывать статичное состояние вместо анимаций."""
    return bool(user_reduce_animations) or bool(system_reduced)


def compute_compass_angle(focus_slug: str, interests: list[dict[str, Any]] | None = None) -> float:
    """Вычисляет целевой угол стрелки компаса для текущего фокуса или интереса."""
    slug = (focus_slug or "").strip().lower()
    if slug in FOCUS_ANGLES:
        return FOCUS_ANGLES[slug]
    if interests:
        for idx, item in enumerate(interests):
            if str(item.get("slug", "")).lower() == slug:
                return -75.0 + (idx % 6) * 34.0
    if slug:
        # Детерминированный плавный угол для пользовательских интересов
        total = sum(ord(ch) for ch in slug)
        return float(-85 + (total % 170))
    return FOCUS_ANGLES["general"]


def resolve_active_focus(
    interests: list[dict[str, Any]],
    daily_task: dict[str, Any] | None = None,
    diary_entries: list[dict[str, Any]] | None = None,
    preferred_slug: str = "",
) -> dict[str, Any]:
    """Определяет текущий активный фокус пользователя, его название на RU/KK и угол для компаса."""
    slug = (preferred_slug or "").strip()
    if not slug and daily_task:
        task_slug = str(daily_task.get("interest_slug") or "").strip()
        if task_slug and task_slug != "general":
            slug = task_slug

    if not slug:
        focus_interest = _select_focus_interest(interests, diary_entries or [])
        if focus_interest is not None:
            slug = str(focus_interest.get("slug") or "").strip()

    if not slug and daily_task:
        slug = str(daily_task.get("interest_slug") or "").strip()

    if not slug:
        slug = "general"

    matched = next((it for it in interests if str(it.get("slug", "")).strip() == slug), None)
    title_ru = str(matched.get("title_ru") or "") if matched else ""
    title_kk = str(matched.get("title_kk") or "") if matched else ""

    return {
        "slug": slug,
        "title_ru": title_ru,
        "title_kk": title_kk,
        "angle": compute_compass_angle(slug, interests),
    }


def compute_diary_stats(
    diary_entries: list[dict[str, Any]],
    reference_date: dt.date | None = None,
) -> dict[str, int]:
    """Раздельно вычисляет общее число дней с записями и текущую непрерывную серию календарных дней."""
    today = reference_date or dt.date.today()
    unique_dates: set[dt.date] = set()
    for entry in diary_entries:
        d = entry.get("entry_date")
        if isinstance(d, dt.datetime):
            unique_dates.add(d.date())
        elif isinstance(d, dt.date):
            unique_dates.add(d)
        elif isinstance(d, str) and d:
            try:
                unique_dates.add(dt.date.fromisoformat(d[:10]))
            except ValueError:
                pass

    total_days = len(unique_dates)
    if not unique_dates:
        return {"total_days": 0, "current_streak": 0, "entries_count": len(diary_entries)}

    # Серия считается непрерывной, если последняя запись сделана сегодня или вчера
    if today in unique_dates:
        cursor = today
    elif (today - dt.timedelta(days=1)) in unique_dates:
        cursor = today - dt.timedelta(days=1)
    else:
        return {
            "total_days": total_days,
            "current_streak": 0,
            "entries_count": len(diary_entries),
        }

    streak = 0
    while cursor in unique_dates:
        streak += 1
        cursor -= dt.timedelta(days=1)

    return {
        "total_days": total_days,
        "current_streak": streak,
        "entries_count": len(diary_entries),
    }


def _select_focus_interest(
    interests: list[dict[str, Any]],
    diary_entries: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Выбирает наиболее актуальный интерес с учётом статуса, сохранений и дневника."""
    if not interests:
        return None

    diary_counts: dict[str, int] = {}
    for entry in diary_entries:
        s = str(entry.get("interest_slug") or "")
        if s:
            diary_counts[s] = diary_counts.get(s, 0) + 1

    def _priority(item: dict[str, Any]) -> tuple[int, int, int, int]:
        st = str(item.get("status", "new"))
        is_in_prog = 2 if st == "in_progress" else (1 if bool(item.get("is_saved")) else 0)
        slug = str(item.get("slug", ""))
        d_hits = diary_counts.get(slug, 0)
        lvl_rank = {"high": 3, "growing": 2, "exploring": 1}.get(str(item.get("level_key", "")), 0)
        # Предпочитаем интересы, где ещё остались шаги
        not_finished = 1 if int(item.get("progress_current", 0)) < int(item.get("progress_total", 5)) else 0
        return (is_in_prog, not_finished, d_hits, lvl_rank)

    return max(interests, key=_priority)


def get_interest_next_step(interest: dict[str, Any]) -> dict[str, Any]:
    """Возвращает конкретный следующий шаг (5–15 мин) для карточки интереса."""
    slug = str(interest.get("slug", ""))
    step_idx = max(0, int(interest.get("progress_current", 1)) - 1)
    pool = INTEREST_MICRO_ACTIONS.get(slug)
    if pool:
        chosen = pool[step_idx % len(pool)]
        return {
            "next_step_ru": chosen["title_ru"],
            "next_step_kk": chosen["title_kk"],
            "duration_minutes": int(chosen["duration_minutes"]),
        }

    title_ru = str(interest.get("title_ru") or "выбранной теме")
    title_kk = str(interest.get("title_kk") or "таңдалған тақырып")
    return {
        "next_step_ru": f"Удели 10 минут практике по теме «{title_ru}»",
        "next_step_kk": f"«{title_kk}» тақырыбына 10 минут тәжірибе бөл",
        "duration_minutes": 10,
    }


def _actions_for_interest(interest: dict[str, Any]) -> list[dict[str, Any]]:
    """Формирует список персональных действий с причиной рекомендации для заданного интереса."""
    slug = str(interest.get("slug", ""))
    title_ru = str(interest.get("title_ru") or "")
    title_kk = str(interest.get("title_kk") or "")
    reason_ru = f"Предлагаем это, потому что тебе интересна тема «{title_ru}»"
    reason_kk = f"Мұны ұсыну себебіміз — саған «{title_kk}» тақырыбы қызықты"

    pool = INTEREST_MICRO_ACTIONS.get(slug)
    if pool:
        return [
            {
                "action_key": item["action_key"],
                "interest_slug": slug,
                "title_ru": item["title_ru"],
                "title_kk": item["title_kk"],
                "desc_ru": item["desc_ru"],
                "desc_kk": item["desc_kk"],
                "reason_ru": reason_ru,
                "reason_kk": reason_kk,
                "duration_minutes": int(item["duration_minutes"]),
            }
            for item in pool
        ]

    safe_slug = slug or "custom"
    return [
        {
            "action_key": f"custom_step_{safe_slug}_1",
            "interest_slug": safe_slug,
            "title_ru": f"Мини-шаг по теме «{title_ru}» за 10 минут",
            "title_kk": f"«{title_kk}» тақырыбы бойынша 10 минуттық шағын қадам",
            "desc_ru": "Посмотри короткий пример или попробуй одно маленькое действие без ожиданий.",
            "desc_kk": "Қысқа мысал қарап немесе артық талапсыз бір шағын қадам жасап көр.",
            "reason_ru": reason_ru,
            "reason_kk": reason_kk,
            "duration_minutes": 10,
        },
        {
            "action_key": f"custom_step_{safe_slug}_2",
            "interest_slug": safe_slug,
            "title_ru": f"Заметка на 5 минут о теме «{title_ru}»",
            "title_kk": f"«{title_kk}» туралы 5 минуттық қысқа жазба",
            "desc_ru": "Запиши, что именно привлекает тебя в этом направлении прямо сейчас.",
            "desc_kk": "Дәл қазір осы бағыттың несімен баурайтынын қысқаша жазып ал.",
            "reason_ru": reason_ru,
            "reason_kk": reason_kk,
            "duration_minutes": 5,
        },
    ]


def build_personalized_daily_task(
    user: dict[str, Any] | None,
    interests: list[dict[str, Any]],
    tests: list[dict[str, Any]],
    diary_entries: list[dict[str, Any]],
    task_date: dt.date | None = None,
) -> dict[str, Any]:
    """Генерирует персональное задание на сегодня на основе интересов, тестов и дневника."""
    today = task_date or dt.date.today()
    pace = int((user or {}).get("daily_pace_minutes", 15) or 15)
    max_mins = max(5, min(15, pace))

    focus = _select_focus_interest(interests, diary_entries)
    if focus is not None:
        actions = _actions_for_interest(focus)
        # Меняем действие по календарному дню и прогрессу интереса
        pick_idx = (today.toordinal() + int(focus.get("experiments_count", 0))) % len(actions)
        chosen = dict(actions[pick_idx])
        chosen["duration_minutes"] = min(max_mins, int(chosen["duration_minutes"]))
        return chosen

    # Если интересов пока нет — проверяем тесты
    in_prog_test = next((t for t in tests if t.get("status") == "in_progress"), None)
    if in_prog_test is not None:
        return {
            "action_key": f"daily_test_{in_prog_test.get('slug', 'discover')}",
            "interest_slug": "general",
            "title_ru": f"Заверши тест «{in_prog_test.get('title_ru', '')}»",
            "title_kk": f"«{in_prog_test.get('title_kk', '')}» тестін аяқта",
            "desc_ru": "Достаточно 5 минут, чтобы дойти до конца и увидеть свои ведущие качества.",
            "desc_kk": "Соңына дейін өтіп, басты қасиеттеріңді көруге 5 минут жеткілікті.",
            "reason_ru": "Предлагаем это, потому что ты уже начала этот тест и осталось совсем немного.",
            "reason_kk": "Мұны ұсыну себебіміз — сен бұл тестті бастап қойдың және аяқтауға аз ғана қалды.",
            "duration_minutes": 5,
        }

    # Запасной вариант, если у пользователя пока мало данных
    return {
        "action_key": "fallback_curiosity_5",
        "interest_slug": "general",
        "title_ru": "Отметь 1 момент, который вызвал любопытство сегодня",
        "title_kk": "Бүгін қызығушылығыңды оятқан 1 сәтті белгіле",
        "desc_ru": "Это может быть фраза, место, фотография или идея — достаточно 5 минут без ожиданий.",
        "desc_kk": "Бұл сөз тіркесі, орын, фото немесе идея болуы мүмкін — небәрі 5 минут жеткілікті.",
        "reason_ru": "Хороший лёгкий старт, пока мы только знакомимся с твоими интересами.",
        "reason_kk": "Қызығушылықтарыңмен жаңа танысып жатқан кезге арналған жеңіл бастама.",
        "duration_minutes": 5,
    }


def build_candidate_pool(
    user: dict[str, Any] | None,
    interests: list[dict[str, Any]],
    tests: list[dict[str, Any]],
    diary_entries: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Собирает упорядоченный список персональных шагов на 5–15 минут для недельного плана."""
    candidates: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    def _add(item: dict[str, Any]) -> None:
        key = str(item["action_key"])
        if key not in seen_keys:
            seen_keys.add(key)
            candidates.append(item)

    # 1. Активные и сохранённые интересы
    prioritized_interests = sorted(
        interests,
        key=lambda x: (
            2 if x.get("status") == "in_progress" else (1 if x.get("is_saved") else 0),
            int(x.get("experiments_count", 0)),
        ),
        reverse=True,
    )
    for item in prioritized_interests:
        actions = _actions_for_interest(item)
        if actions:
            _add(actions[0])

    # 2. Незавершённый или следующий тест
    test_target = next((t for t in tests if t.get("status") == "in_progress"), None)
    if test_target is None:
        test_target = next((t for t in tests if t.get("status") == "not_started"), None)
    if test_target is not None:
        slug = str(test_target.get("slug", "discover_interests"))
        in_prog = test_target.get("status") == "in_progress"
        _add(
            {
                "action_key": f"weekly_test_{slug}",
                "interest_slug": "general",
                "title_ru": (
                    f"Допройди тест «{test_target.get('title_ru', '')}»"
                    if in_prog
                    else f"Пройди тест «{test_target.get('title_ru', '')}»"
                ),
                "title_kk": (
                    f"«{test_target.get('title_kk', '')}» тестін аяқта"
                    if in_prog
                    else f"«{test_target.get('title_kk', '')}» тестінен өт"
                ),
                "desc_ru": "5 минут, чтобы получить личный архетип и новые идеи для экспериментов.",
                "desc_kk": "Жеке архетипің мен тәжірибелерге жаңа идеялар алуға 5 минут жеткілікті.",
                "reason_ru": (
                    "Предлагаем это, потому что тест уже начат — остался финал."
                    if in_prog
                    else "Предлагаем это, чтобы лучше настроить твой внутренний компас."
                ),
                "reason_kk": (
                    "Мұны ұсыну себебіміз — тест басталып қойған, аяқтауға аз қалды."
                    if in_prog
                    else "Ішкі компасыңды дәлірек баптау үшін ұсынамыз."
                ),
                "duration_minutes": 5,
            }
        )

    # 3. Рефлексия по дневнику
    if diary_entries:
        last_entry = diary_entries[0]
        tag_ru = str(last_entry.get("interest_tag_ru") or "своих мыслях")
        tag_kk = str(last_entry.get("interest_tag_kk") or "өз ойларың")
        slug = str(last_entry.get("interest_slug") or "general")
        _add(
            {
                "action_key": "weekly_diary_reflect",
                "interest_slug": slug,
                "title_ru": "Короткая заметка о том, что дало энергию",
                "title_kk": "Қуат берген сәт туралы қысқа жазба",
                "desc_ru": "Открой дневник на 5 минут и отметь одну мысль, к которой хочется вернуться.",
                "desc_kk": "Күнделікті 5 минутқа ашып, қайта оралғың келетін бір ойды жазып ал.",
                "reason_ru": f"Предлагаем это, потому что в дневнике часто звучит тема «{tag_ru}».",
                "reason_kk": f"Мұны ұсыну себебіміз — күнделікте «{tag_kk}» тақырыбы жиі кездеседі.",
                "duration_minutes": 5,
            }
        )

    # 4. Дополнительные шаги по интересам (на случай замены)
    for item in prioritized_interests:
        for act in _actions_for_interest(item)[1:]:
            _add(act)

    # 5. Универсальные 5-минутные запасные шаги (если данных мало)
    fallback_items = [
        {
            "action_key": "weekly_fallback_breath",
            "interest_slug": "general",
            "title_ru": "5 минут тишины и 1 вопрос дня",
            "title_kk": "5 минут тыныштық және күннің 1 сұрағы",
            "desc_ru": "Сделай паузу с чаем и запиши, что сегодня показалось самым любопытным.",
            "desc_kk": "Бір сәт үзіліс жасап, бүгін ең қызықты көрінген нәрсені жазып ал.",
            "reason_ru": "Хороший шаг для мягкого знакомства с собой без перегрузки.",
            "reason_kk": "Артық жүктемесіз өзіңмен жұмсақ танысуға арналған жақсы қадам.",
            "duration_minutes": 5,
        },
        {
            "action_key": "weekly_fallback_explore",
            "interest_slug": "general",
            "title_ru": "Выбери 1 новый интерес на пробу",
            "title_kk": "Байқап көруге 1 жаңа қызығушылық таңда",
            "desc_ru": "Загляни в «Исследование» и сохрани тему, к которой потянет внимание.",
            "desc_kk": "«Зерттеу» бөліміне кіріп, назарыңды аударған тақырыпты сақтап қой.",
            "reason_ru": "Поможет собрать персональный маршрут, если ты только начинаешь.",
            "reason_kk": "Жаңа бастаған кезде жеке бағытыңды жинауға көмектеседі.",
            "duration_minutes": 5,
        },
        {
            "action_key": "weekly_fallback_format",
            "interest_slug": "general",
            "title_ru": "Посмотри 10-минутный ролик вне привычной темы",
            "title_kk": "Үйреншікті тақырыптан тыс 10 минуттық видео көр",
            "desc_ru": "Иногда неожиданный сюжет зажигает новое любопытство.",
            "desc_kk": "Кейде күтпеген тақырып жаңа қызығушылық оятады.",
            "reason_ru": "Простой эксперимент для расширения кругозора без усилий.",
            "reason_kk": "Қиындықсыз ой-өрісті кеңейтуге арналған қарапайым тәжірибе.",
            "duration_minutes": 10,
        },
    ]
    for fb in fallback_items:
        _add(fb)

    return candidates


def current_week_start(reference_date: dt.date | None = None) -> dt.date:
    """Возвращает понедельник текущей недели."""
    d = reference_date or dt.date.today()
    return d - dt.timedelta(days=d.weekday())


def build_weekly_plan(
    user: dict[str, Any] | None,
    interests: list[dict[str, Any]],
    tests: list[dict[str, Any]],
    diary_entries: list[dict[str, Any]],
    exclude_keys: set[str] | None = None,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Подбирает 2–3 небольших действия продолжительностью 5–15 минут для плана на неделю."""
    pool = build_candidate_pool(user, interests, tests, diary_entries)
    excluded = exclude_keys or set()
    filtered = [c for c in pool if c["action_key"] not in excluded]
    if len(filtered) < limit:
        filtered = pool
    chosen = filtered[: max(2, min(3, limit))]
    result: list[dict[str, Any]] = []
    for idx, item in enumerate(chosen):
        copy_item = dict(item)
        copy_item["position"] = idx
        copy_item["status"] = "pending"
        result.append(copy_item)
    return result


def pick_replacement_weekly_item(
    user: dict[str, Any] | None,
    interests: list[dict[str, Any]],
    tests: list[dict[str, Any]],
    diary_entries: list[dict[str, Any]],
    existing_keys: set[str],
) -> dict[str, Any]:
    """Подбирает новое действие на замену, которого ещё нет в плане этой недели."""
    pool = build_candidate_pool(user, interests, tests, diary_entries)
    for item in pool:
        if item["action_key"] not in existing_keys:
            return dict(item)

    # Если все стандартные варианты уже использованы, создаём уникальную вариацию
    suffix = len(existing_keys) + 1
    return {
        "action_key": f"weekly_fresh_step_{suffix}",
        "interest_slug": "general",
        "title_ru": f"Спонтанный мини-эксперимент #{suffix}",
        "title_kk": f"Еркін шағын тәжірибе #{suffix}",
        "desc_ru": "Попробуй 10 минут сделать что-то иначе, чем обычно, и прислушайся к ощущениям.",
        "desc_kk": "10 минут бойы бір істі әдеттегіден басқаша жасап, өз сезіміңе құлақ түр.",
        "reason_ru": "Свежая альтернатива вместо прежнего шага.",
        "reason_kk": "Алдыңғы қадамның орнына жаңа балама.",
        "duration_minutes": 10,
    }
