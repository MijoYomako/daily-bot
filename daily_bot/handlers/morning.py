from datetime import datetime, timedelta

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.base import BaseStorage, StorageKey
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from daily_bot.config import MSK, Settings
from daily_bot.services.notion import NotionService

router = Router()


class MorningStates(StatesGroup):
    awaiting_checkboxes = State()
    awaiting_mood = State()
    awaiting_plans = State()


CHECKBOX_ORDER = ["sport", "meditation", "vitamins", "diary", "work", "no_smoking"]
CHECKBOX_LABELS = {
    "sport": "Спорт",
    "meditation": "Медитация",
    "vitamins": "Витамины",
    "diary": "Дневник",
    "work": "Работа 4ч+",
    "no_smoking": "Без курения",
}

MOOD_OPTIONS = [
    ("good", "😊 Good"),
    ("productive", "⚡ Productive"),
    ("could_be_better", "🤔 Could be better"),
    ("bad", "😞 Bad"),
    ("relaxing", "🌿 Relaxing"),
]
MOOD_TO_NOTION = {
    "good": "Good",
    "productive": "Productive",
    "could_be_better": "Could be better",
    "bad": "Bad",
    "relaxing": "Relaxing",
}


def build_checkbox_keyboard(checkboxes: dict[str, bool]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(CHECKBOX_ORDER), 2):
        row = []
        for key in CHECKBOX_ORDER[i : i + 2]:
            icon = "☑" if checkboxes[key] else "☐"
            row.append(
                InlineKeyboardButton(
                    text=f"{icon} {CHECKBOX_LABELS[key]}",
                    callback_data=f"chk:{key}",
                )
            )
        rows.append(row)
    rows.append([InlineKeyboardButton(text="✅ Готово", callback_data="chk:done")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_mood_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=label, callback_data=f"mood:{key}")]
            for key, label in MOOD_OPTIONS
        ]
    )


async def send_morning_message(
    bot: Bot,
    notion: NotionService,
    settings: Settings,
    storage: BaseStorage,
) -> None:
    today = datetime.now(MSK).date()
    yesterday = today - timedelta(days=1)
    await notion.find_or_create_day_page(today)
    await notion.find_or_create_day_page(yesterday)

    initial_checkboxes = {key: False for key in CHECKBOX_ORDER}
    key = StorageKey(
        bot_id=bot.id,
        chat_id=settings.user_chat_id,
        user_id=settings.user_chat_id,
    )
    state = FSMContext(storage=storage, key=key)
    await state.set_state(MorningStates.awaiting_checkboxes)
    await state.update_data(checkboxes=initial_checkboxes)

    await bot.send_message(
        chat_id=settings.user_chat_id,
        text="Доброе утро. Чекни вчерашний день:",
        reply_markup=build_checkbox_keyboard(initial_checkboxes),
    )


@router.callback_query(MorningStates.awaiting_checkboxes, F.data.startswith("chk:"))
async def on_checkbox_callback(
    query: CallbackQuery,
    state: FSMContext,
    notion: NotionService,
) -> None:
    assert query.data is not None
    action = query.data.split(":", 1)[1]
    data = await state.get_data()
    checkboxes: dict[str, bool] = data["checkboxes"]

    if action == "done":
        yesterday = (datetime.now(MSK) - timedelta(days=1)).date()
        page_id = await notion.find_or_create_day_page(yesterday)
        await notion.set_checkboxes(page_id, checkboxes)
        await query.message.edit_text("Чекбоксы за вчера сохранены ✓")
        await query.message.answer(
            "Каким был вчерашний день?",
            reply_markup=build_mood_keyboard(),
        )
        await state.set_state(MorningStates.awaiting_mood)
        await query.answer()
        return

    if action not in checkboxes:
        await query.answer()
        return
    checkboxes[action] = not checkboxes[action]
    await state.update_data(checkboxes=checkboxes)
    await query.message.edit_reply_markup(reply_markup=build_checkbox_keyboard(checkboxes))
    await query.answer()


@router.callback_query(MorningStates.awaiting_mood, F.data.startswith("mood:"))
async def on_mood_callback(
    query: CallbackQuery,
    state: FSMContext,
    notion: NotionService,
) -> None:
    assert query.data is not None
    key = query.data.split(":", 1)[1]
    if key not in MOOD_TO_NOTION:
        await query.answer()
        return
    yesterday = (datetime.now(MSK) - timedelta(days=1)).date()
    yesterday_page_id = await notion.find_or_create_day_page(yesterday)
    await notion.set_mood(yesterday_page_id, MOOD_TO_NOTION[key])
    await query.message.edit_text(f"Вчера: {MOOD_TO_NOTION[key]} ✓")

    today = datetime.now(MSK).date()
    today_page_id = await notion.find_or_create_day_page(today)
    existing = await notion.read_section(today_page_id, "plans")
    if existing:
        prompt = (
            "Уже запланировано на сегодня:\n\n"
            f"{existing}\n\n"
            "Что добавить? Пиши текстом, или жми «Пропустить»."
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="⏭ Пропустить", callback_data="plans:skip")]]
        )
        await query.message.answer(prompt, reply_markup=kb)
    else:
        await query.message.answer(
            "Какие планы на сегодня? Пиши свободным текстом или строками."
        )
    await state.set_state(MorningStates.awaiting_plans)
    await query.answer()


@router.callback_query(MorningStates.awaiting_plans, F.data == "plans:skip")
async def on_plans_skip(query: CallbackQuery, state: FSMContext) -> None:
    await query.message.edit_text("День начался ✓")
    await state.clear()
    await query.answer()


@router.message(MorningStates.awaiting_plans)
async def on_plans_text(
    message: Message,
    state: FSMContext,
    notion: NotionService,
) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer("Пусто. Напиши планы текстом.")
        return
    today = datetime.now(MSK).date()
    page_id = await notion.find_or_create_day_page(today)
    await notion.append_to_section(page_id, "plans", text)
    await message.answer("Сохранил. День начался ✓")
    await state.clear()


@router.message(F.text == "/trigger_morning")
async def cmd_trigger_morning(
    message: Message,
    bot: Bot,
    notion: NotionService,
    settings: Settings,
    state: FSMContext,
) -> None:
    storage = state.storage
    await send_morning_message(bot, notion, settings, storage)


@router.message(F.text == "/trigger_digest")
async def cmd_trigger_digest(
    message: Message,
    bot: Bot,
    notion: NotionService,
    settings: Settings,
) -> None:
    import json
    import pathlib

    from daily_bot.services.digest import send_weekly_digest
    from daily_bot.storage import StateStore

    store = StateStore(settings.state_path)
    p = pathlib.Path(settings.state_path)
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
        data.pop("last_digest_week", None)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    await send_weekly_digest(bot, notion, settings, store)
