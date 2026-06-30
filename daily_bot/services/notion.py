from datetime import date

from notion_client import AsyncClient

from daily_bot.config import Settings

CHECKBOX_PROP_NAMES = {
    "sport": "Спорт",
    "meditation": "Медитация",
    "vitamins": "Витамины",
    "diary": "Писать (дневник)",
    "work": "Работа (4ч+)",
    "no_smoking": "Без курения",
}

SECTION_HEADING_NAMES = {
    "plans": "Планы на день",
    "journal": "Journal",
}


class NotionService:
    def __init__(self, settings: Settings):
        self._client = AsyncClient(auth=settings.notion_token)
        # NOTION_DATABASE_ID env hold the data_source_id (post 2025-09-03 Notion API).
        self._data_source_id = settings.notion_database_id
        self._template_id = settings.notion_day_template_id

    async def verify_connection(self) -> None:
        await self._client.data_sources.retrieve(self._data_source_id)

    async def find_or_create_day_page(self, target_date: date) -> str:
        result = await self._client.data_sources.query(
            data_source_id=self._data_source_id,
            filter={"property": "Date", "date": {"equals": target_date.isoformat()}},
        )
        if result["results"]:
            return result["results"][0]["id"]
        page = await self._client.pages.create(
            parent={"type": "data_source_id", "data_source_id": self._data_source_id},
            properties={
                "Name": {"title": [{"text": {"content": "My Day"}}]},
                "Date": {"date": {"start": target_date.isoformat()}},
            },
            children=[
                {
                    "object": "block",
                    "type": "heading_2",
                    "heading_2": {
                        "rich_text": [{"type": "text", "text": {"content": "Планы на день"}}],
                        "color": "blue_background",
                        "is_toggleable": True,
                    },
                },
                {
                    "object": "block",
                    "type": "heading_2",
                    "heading_2": {
                        "rich_text": [{"type": "text", "text": {"content": "Journal"}}],
                        "color": "gray_background",
                        "is_toggleable": True,
                    },
                },
            ],
        )
        return page["id"]

    async def set_checkboxes(self, page_id: str, checkboxes: dict[str, bool]) -> None:
        properties = {
            CHECKBOX_PROP_NAMES[key]: {"checkbox": value}
            for key, value in checkboxes.items()
        }
        await self._client.pages.update(page_id=page_id, properties=properties)

    async def set_mood(self, page_id: str, mood: str) -> None:
        await self._client.pages.update(
            page_id=page_id,
            properties={"My day was": {"select": {"name": mood}}},
        )

    async def read_section(self, page_id: str, section: str) -> str:
        target_heading = SECTION_HEADING_NAMES[section]
        children = await self._client.blocks.children.list(block_id=page_id)
        for block in children["results"]:
            if block["type"] != "heading_2":
                continue
            rich = block["heading_2"]["rich_text"]
            if not rich or rich[0]["plain_text"] != target_heading:
                continue
            paras = await self._client.blocks.children.list(block_id=block["id"])
            lines: list[str] = []
            for para in paras["results"]:
                if para["type"] != "paragraph":
                    continue
                text = "".join(r["plain_text"] for r in para["paragraph"]["rich_text"]).strip()
                if text:
                    lines.append(text)
            return "\n".join(lines)
        return ""

    async def append_to_section(self, page_id: str, section: str, text: str) -> None:
        target_heading = SECTION_HEADING_NAMES[section]
        children = await self._client.blocks.children.list(block_id=page_id)
        for block in children["results"]:
            if block["type"] != "heading_2":
                continue
            rich = block["heading_2"]["rich_text"]
            if not rich:
                continue
            if rich[0]["plain_text"] == target_heading:
                await self._client.blocks.children.append(
                    block_id=block["id"],
                    children=[{
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [{"type": "text", "text": {"content": text}}],
                        },
                    }],
                )
                return
        raise RuntimeError(f"Section heading '{target_heading}' not found in page {page_id}")

    async def query_week_pages(self, start: date, end: date) -> list[dict]:
        result = await self._client.data_sources.query(
            data_source_id=self._data_source_id,
            filter={
                "and": [
                    {"property": "Date", "date": {"on_or_after": start.isoformat()}},
                    {"property": "Date", "date": {"on_or_before": end.isoformat()}},
                ]
            },
        )
        return result["results"]
