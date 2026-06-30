from datetime import datetime

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from daily_bot.config import MSK
from daily_bot.services.notion import NotionService

router = Router()

USAGE = "Использование: /note <текст заметки>"


@router.message(Command("note"))
async def cmd_note(message: Message, notion: NotionService) -> None:
    text = (message.text or "").removeprefix("/note").strip()
    if not text:
        await message.answer(USAGE)
        return
    today = datetime.now(MSK).date()
    page_id = await notion.find_or_create_day_page(today)
    await notion.append_to_section(page_id, "journal", text)
    await message.answer("✓ записал")
