from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

router = Router()

HELP_TEXT = (
    "Утром в 09:00 МСК я пишу чек-лист за вчера и спрошу планы на сегодня.\n"
    "В воскресенье в 21:00 МСК — сводка по неделе.\n\n"
    "Команды:\n"
    "/note <текст> — добавить заметку в Journal сегодня\n"
    "/plan <дата> <текст> — запланировать на любой день\n"
    "    дата: today, tomorrow, +N, YYYY-MM-DD или DD.MM"
)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(HELP_TEXT)
