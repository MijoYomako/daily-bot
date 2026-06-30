import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo

MSK = ZoneInfo("Europe/Moscow")


@dataclass(frozen=True)
class Settings:
    bot_token: str
    notion_token: str
    notion_database_id: str
    notion_day_template_id: str
    user_chat_id: int
    state_path: str


def load_settings() -> Settings:
    return Settings(
        bot_token=os.environ["BOT_TOKEN"],
        notion_token=os.environ["NOTION_TOKEN"],
        notion_database_id=os.environ["NOTION_DATABASE_ID"],
        notion_day_template_id=os.environ["NOTION_DAY_TEMPLATE_ID"],
        user_chat_id=int(os.environ["USER_CHAT_ID"]),
        state_path=os.environ.get("STATE_PATH", "data/state.json"),
    )
