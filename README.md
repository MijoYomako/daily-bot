# Daily Bot

Personal Telegram bot for daily habit tracking. Sends a morning check-list, asks
for yesterday's mood, asks for today's plans, accepts free-form journal notes
and lets you schedule plans into the future. All data lives in your own Notion
database.

Designed for single-user usage (one Telegram chat, one Notion workspace). To
deploy for friends, each person runs their own copy.

## Features

- **09:00 MSK every day**: checklist for yesterday (6 habits) → mood → today's plans
- `/note <text>` — append a journal entry to today's page
- `/plan <date> <text>` — schedule plans on any future day; appears in the
  morning prompt when that day arrives. Date formats: `today`, `tomorrow`, `+N`,
  `YYYY-MM-DD`, `DD.MM[.YYYY]`
- **Sunday 21:00 MSK**: weekly digest with habit counts and mood distribution
- All times in `Europe/Moscow`; change in `daily_bot/config.py` if you live elsewhere

## Stack

- Python 3.11
- `aiogram` 3 (Telegram long polling)
- `apscheduler` (cron jobs)
- `notion-client` (Notion API)
- Hosted on Railway (or any container host)

## Setup

### 1. Notion

Create a database called whatever you want. Add these properties (names must
match exactly — they are hardcoded in `daily_bot/services/notion.py`):

| Property         | Type     |
|------------------|----------|
| `Name`           | Title    |
| `Date`           | Date     |
| `Спорт`          | Checkbox |
| `Медитация`      | Checkbox |
| `Витамины`       | Checkbox |
| `Писать (дневник)` | Checkbox |
| `Работа (4ч+)`   | Checkbox |
| `Без курения`    | Checkbox |
| `My day was`     | Select with options: `Good`, `Productive`, `Could be better`, `Bad`, `Relaxing` |

If you want different habits, rename the property names in code and labels in
`daily_bot/handlers/morning.py` and `daily_bot/services/digest.py`.

Create a page template for the database with two empty toggle headings (`heading_2` with `is_toggleable: true`):

- `Планы на день` (blue background)
- `Journal` (gray background)

The bot writes new pages with this structure automatically — but if you want
templated pages from the Notion UI, set this up once.

Create a Notion integration: <https://www.notion.so/profile/integrations> → New
integration → internal → copy the token. In the database menu (`⋯`) →
**Connections** → add your integration.

Take note of:
- `NOTION_TOKEN` — integration secret (`ntn_…`)
- `NOTION_DATABASE_ID` — actually the `data_source_id` (find via Notion API
  `search` or copy from URL; both look like 32-hex with dashes)
- `NOTION_DAY_TEMPLATE_ID` — kept for parity; not strictly required since pages
  are created via API

### 2. Telegram bot

Open [@BotFather](https://t.me/BotFather) → `/newbot` → name + username → copy
token.

Get your own `chat_id`: send any message to [@userinfobot](https://t.me/userinfobot)
or [@JsonDumpBot](https://t.me/JsonDumpBot).

### 3. Clone and configure

```bash
git clone <this-repo-url> daily-bot
cd daily-bot
cp .env.example .env
```

Fill `.env`:

```
BOT_TOKEN=<from BotFather>
NOTION_TOKEN=<from Notion integrations>
NOTION_DATABASE_ID=<data_source_id of your database>
NOTION_DAY_TEMPLATE_ID=<template page id>
USER_CHAT_ID=<your numeric Telegram id>
STATE_PATH=data/state.json
```

`USER_CHAT_ID` acts as a whitelist — only that user can interact with the bot.

### 4. Run locally

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .
python -m daily_bot.main
```

Send `/start` to your bot. If you see `Telegram OK / Notion OK / Starting
polling` in the logs, you're set.

### 5. Deploy to Railway

```bash
brew install railway   # or: https://docs.railway.com/guides/cli
railway login
railway init
railway add --service bot
railway volume add --mount-path /app/data
railway variables \
  --set "BOT_TOKEN=…" \
  --set "NOTION_TOKEN=…" \
  --set "NOTION_DATABASE_ID=…" \
  --set "NOTION_DAY_TEMPLATE_ID=…" \
  --set "USER_CHAT_ID=…" \
  --set "STATE_PATH=/app/data/state.json" \
  --set "TZ=Europe/Moscow"
railway up
railway logs
```

Stop the local bot before `railway up` or you'll get a `409 Conflict` from
Telegram (two polling clients).

## Commands

| Command | What it does |
|---------|--------------|
| `/start` | Help text |
| `/note <text>` | Append a paragraph under today's `Journal` toggle |
| `/plan <date> <text>` | Append a paragraph under that day's `Планы на день` toggle (creates the page if missing) |
| `/trigger_morning` | Manually fire the morning flow (dev) |
| `/trigger_digest` | Manually fire the weekly digest (dev) |

## Layout

```
daily_bot/
├── main.py              # entrypoint: aiogram polling + APScheduler
├── config.py            # env vars + Europe/Moscow timezone
├── middleware.py        # whitelist (single-user)
├── storage.py           # JSON flags for morning/digest dedup
├── handlers/
│   ├── start.py         # /start
│   ├── note.py          # /note
│   ├── plan.py          # /plan
│   └── morning.py       # FSM: checkboxes → mood → plans
└── services/
    ├── notion.py        # Notion data_sources API wrapper
    └── digest.py        # weekly stats builder
```

## Notes

- Notion API used: `2025-09-03` (`data_sources` resource). `notion-client>=3.0`.
- FSM state is in-memory (`MemoryStorage`). After a restart you'll receive a
  fresh morning prompt at 09:00 — old buttons stop working silently.
- `state.json` is volume-backed on Railway so morning/digest aren't duplicated
  across restarts.

## License

MIT
