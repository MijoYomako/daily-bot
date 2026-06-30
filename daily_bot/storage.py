import json
from datetime import datetime
from pathlib import Path

from daily_bot.config import MSK


class StateStore:
    """Single-file JSON store. ISO-date strings for last-sent flags."""

    def __init__(self, path: str) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def _read(self) -> dict[str, str]:
        if not self._path.exists():
            return {}
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def _write(self, data: dict[str, str]) -> None:
        self._path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def was_morning_sent_today(self) -> bool:
        today = datetime.now(MSK).date().isoformat()
        return self._read().get("last_morning_sent") == today

    def mark_morning_sent_today(self) -> None:
        data = self._read()
        data["last_morning_sent"] = datetime.now(MSK).date().isoformat()
        self._write(data)

    def was_digest_sent_this_week(self) -> bool:
        today = datetime.now(MSK).date()
        iso_year, iso_week, _ = today.isocalendar()
        marker = f"{iso_year}-W{iso_week:02d}"
        return self._read().get("last_digest_week") == marker

    def mark_digest_sent_this_week(self) -> None:
        today = datetime.now(MSK).date()
        iso_year, iso_week, _ = today.isocalendar()
        marker = f"{iso_year}-W{iso_week:02d}"
        data = self._read()
        data["last_digest_week"] = marker
        self._write(data)
