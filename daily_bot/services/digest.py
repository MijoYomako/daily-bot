from datetime import date, datetime, timedelta

from aiogram import Bot

from daily_bot.config import MSK, Settings
from daily_bot.services.notion import NotionService
from daily_bot.storage import StateStore

CHECKBOX_PROPS = ["Спорт", "Медитация", "Витамины", "Писать (дневник)", "Работа (4ч+)", "Без курения"]
HABIT_LABELS = {
    "Спорт": "Спорт",
    "Медитация": "Медитация",
    "Витамины": "Витамины",
    "Писать (дневник)": "Дневник",
    "Работа (4ч+)": "Работа 4ч+",
    "Без курения": "Без курения",
}
MOOD_ORDER = [
    ("Good", "😊 Good"),
    ("Productive", "⚡ Productive"),
    ("Could be better", "🤔 Could be better"),
    ("Bad", "😞 Bad"),
    ("Relaxing", "🌿 Relaxing"),
]


def _format_date_range(start: date, end: date) -> str:
    months = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря",
    ]
    if start.month == end.month:
        return f"{start.day}–{end.day} {months[start.month - 1]}"
    return f"{start.day} {months[start.month - 1]} – {end.day} {months[end.month - 1]}"


def build_weekly_digest(pages: list[dict], week_start: date, week_end: date) -> str:
    counts = {prop: 0 for prop in CHECKBOX_PROPS}
    mood_counts = {name: 0 for name, _ in MOOD_ORDER}

    for page in pages:
        props = page.get("properties", {})
        for prop in CHECKBOX_PROPS:
            cell = props.get(prop) or {}
            if cell.get("checkbox") is True:
                counts[prop] += 1
        mood_cell = props.get("My day was") or {}
        mood_select = mood_cell.get("select") or {}
        mood_name = mood_select.get("name")
        if mood_name in mood_counts:
            mood_counts[mood_name] += 1

    week_label = _format_date_range(week_start, week_end)
    _, iso_week, _ = week_start.isocalendar()

    lines = [f"📊 Неделя {iso_week} ({week_label})", "", "Привычки:"]
    for prop in CHECKBOX_PROPS:
        label = HABIT_LABELS[prop]
        lines.append(f"✓ {label:<14} {counts[prop]}/7")
    lines.append("")
    lines.append("Настроение:")
    mood_segments = [f"{label} × {mood_counts[name]}" for name, label in MOOD_ORDER if mood_counts[name] > 0]
    lines.append("   ".join(mood_segments) if mood_segments else "—")
    return "\n".join(lines)


async def send_weekly_digest(
    bot: Bot,
    notion: NotionService,
    settings: Settings,
    state_store: StateStore,
) -> None:
    if state_store.was_digest_sent_this_week():
        return
    today = datetime.now(MSK).date()
    week_end = today
    week_start = today - timedelta(days=6)
    pages = await notion.query_week_pages(week_start, week_end)
    text = build_weekly_digest(pages, week_start, week_end)
    await bot.send_message(chat_id=settings.user_chat_id, text=text)
    state_store.mark_digest_sent_this_week()
