# DealBot Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a complete, production-ready DealBot (Local Ubuntu Edition) that intercepts deal links from Telegram and WhatsApp, expands URLs, replaces affiliate tags, checks duplicates, parses product/price details, and publishes formatted deals with photos through an in-memory rate-limited queue, accompanied by a local FastAPI web dashboard, SQLite database, and systemd service.

**Architecture:** A unified local application architecture combining an event-driven listener (Telethon userbot and WhatsApp Node.js bridge) with a 6-stage deal processing pipeline. Deals are extracted, expanded via async HTTP HEAD, matched to configured affiliate platforms, tagged, checked against SQLite for duplicates, parsed with regex/HTML fallback, queued with timestamp-based freshness validation, and published with a 30s rate-limiting gap. A FastAPI + Jinja2 web dashboard runs concurrently on `127.0.0.1:8000` to provide live monitoring, tag/channel CRUD, and configuration hot-reloading.

**Tech Stack:** Python 3.11+, Telethon, httpx, BeautifulSoup4, FastAPI, Uvicorn, Jinja2, SQLite (sqlite3), Node.js (whatsapp-web.js), pytest, pytest-asyncio, systemd.

---

### Task 1: Project Setup and Dependencies
**Files:**
- Create: `.gitignore`
- Create: `requirements.txt`
- Create: `requirements-dev.txt`
- Create: `.env.example`
- Create: `app/__init__.py`
- Create: `app/config.py`
- Test: `tests/test_config.py`

**Step 1: Write the failing test**
Create `tests/test_config.py` testing config loading from defaults and environment variables, path resolutions, and default values.
**Step 2: Run test to verify it fails**
`pytest tests/test_config.py` fails because `app.config` does not exist.
**Step 3: Write minimal implementation**
Write `app/config.py`, `.gitignore`, `requirements.txt`, `.env.example`.
**Step 4: Run test to verify it passes**
`pytest tests/test_config.py` passes.
**Step 5: Commit**
`git commit -m "feat: project configuration and environment setup"`

---

### Task 2: Database Layer & Preloaded Data
**Files:**
- Create: `app/database.py`
- Create: `app/models.py`
- Test: `tests/test_database.py`

**Step 1: Write the failing test**
Create `tests/test_database.py` testing:
- Creation of tables: `deals`, `channels`, `affiliate_tags`, `config`.
- Default seeding of `affiliate_tags` (Amazon India, Flipkart, Meesho, Ajio, Myntra) and `config` (min_gap_seconds=30, freshness_window_minutes=10, duplicate_window_hours=24, bot_paused=0).
- CRUD helper functions for deals, channels, tags, and config.
**Step 2: Run test to verify it fails**
`pytest tests/test_database.py` fails.
**Step 3: Write minimal implementation**
Implement SQLite schema initialization and data access functions in `app/database.py` and data models in `app/models.py`.
**Step 4: Run test to verify it passes**
`pytest tests/test_database.py` passes.
**Step 5: Commit**
`git commit -m "feat: sqlite database schema, default seed data, and crud operations"`

---

### Task 3: Stage 2 — URL Extractor & Asynchronous Expander
**Files:**
- Create: `app/pipeline/extractor.py`
- Test: `tests/test_extractor.py`

**Step 1: Write the failing test**
Create `tests/test_extractor.py` testing:
- URL regex extraction from text with mixed content (single URL, multiple URLs, no URL).
- Async URL expansion via HTTP HEAD request following redirects (e.g., `amzn.to/*`, `fkrt.ly/*`, `bit.ly/*`).
- Graceful handling of network timeouts or 404/405/fallback to GET with stream=True or original URL.
**Step 2: Run test to verify it fails**
`pytest tests/test_extractor.py` fails.
**Step 3: Write minimal implementation**
Implement URL extraction regex and async `expand_url` in `app/pipeline/extractor.py` using `httpx.AsyncClient`.
**Step 4: Run test to verify it passes**
`pytest tests/test_extractor.py` passes.
**Step 5: Commit**
`git commit -m "feat: url extractor and async redirect expander"`

---

### Task 4: Stage 3 & 4 — Platform Detection & Affiliate Tag Replacer
**Files:**
- Create: `app/pipeline/platform_detector.py`
- Create: `app/pipeline/tag_replacer.py`
- Test: `tests/test_platform_detector.py`
- Test: `tests/test_tag_replacer.py`

**Step 1: Write the failing tests**
Test domain extraction (`amazon.in`, `www.amazon.in`, `flipkart.com`, etc.) and matching against configured platforms.
Test tag replacement using `urllib.parse`:
- Replacing existing tag (`tag=other-21` -> `tag=mytag-21`).
- Appending new tag when absent.
- Preserving other query parameters and URL paths.
- Handling disabled platforms or missing tags (posted as-is).
- Flagging unsupported platforms.
**Step 2: Run tests to verify they fail**
`pytest tests/test_platform_detector.py tests/test_tag_replacer.py` fails.
**Step 3: Write minimal implementation**
Implement `app/pipeline/platform_detector.py` and `app/pipeline/tag_replacer.py`.
**Step 4: Run tests to verify they pass**
`pytest tests/test_platform_detector.py tests/test_tag_replacer.py` passes.
**Step 5: Commit**
`git commit -m "feat: platform detection and affiliate tag replacement"`

---

### Task 5: Stage 5 — Duplicate Checker
**Files:**
- Create: `app/pipeline/duplicate_checker.py`
- Test: `tests/test_duplicate_checker.py`

**Step 1: Write the failing test**
Test checking if a deal with the same canonical/affiliate URL has been recorded in `deals` within `duplicate_window_hours` (default 24h).
Test window=0 disabling duplicate check.
**Step 2: Run test to verify it fails**
`pytest tests/test_duplicate_checker.py` fails.
**Step 3: Write minimal implementation**
Implement `app/pipeline/duplicate_checker.py` querying SQLite.
**Step 4: Run test to verify it passes**
`pytest tests/test_duplicate_checker.py` passes.
**Step 5: Commit**
`git commit -m "feat: duplicate deal detection with configurable time window"`

---

### Task 6: Stage 6 — Product Parser & Output Formatter
**Files:**
- Create: `app/pipeline/parser.py`
- Create: `app/pipeline/formatter.py`
- Test: `tests/test_parser.py`
- Test: `tests/test_formatter.py`

**Step 1: Write the failing tests**
Test product title extraction (first non-URL, non-₹ line).
Test discounted price parsing (first ₹ amount).
Test original MRP parsing (second ₹ amount or MRP / was pattern).
Test HTML fallback via BeautifulSoup4 when text is minimal.
Test message formatting matching PRD Section 7:
```
{product_name}
{price}  ~~{original_price}~~
🛒 Buy now → {affiliate_url}
```
**Step 2: Run tests to verify they fail**
`pytest tests/test_parser.py tests/test_formatter.py` fails.
**Step 3: Write minimal implementation**
Implement parser in `app/pipeline/parser.py` and message formatter in `app/pipeline/formatter.py`.
**Step 4: Run tests to verify they pass**
`pytest tests/test_parser.py tests/test_formatter.py` passes.
**Step 5: Commit**
`git commit -m "feat: product/price regex parser and deal message formatter"`

---

### Task 7: Stage 6 — In-Memory Queue, Freshness Check & Rate-Limited Publisher
**Files:**
- Create: `app/pipeline/queue_publisher.py`
- Test: `tests/test_queue_publisher.py`

**Step 1: Write the failing test**
Test queue push and FIFO consumption.
Test freshness check: deals older than `freshness_window_minutes` (default 10m) discarded with status `stale`.
Test rate limit gap: publisher enforces `min_gap_seconds` (default 30s) between outgoing posts.
Test bot pause check: respects `bot_paused` flag.
Test photo download to temp dir and automatic cleanup after publish.
**Step 2: Run test to verify it fails**
`pytest tests/test_queue_publisher.py` fails.
**Step 3: Write minimal implementation**
Implement `DealQueuePublisher` in `app/pipeline/queue_publisher.py` with mockable sender callback.
**Step 4: Run test to verify it passes**
`pytest tests/test_queue_publisher.py` passes.
**Step 5: Commit**
`git commit -m "feat: in-memory queue with freshness window and rate-limited publisher"`

---

### Task 8: Telegram Userbot Listener & Sender (Telethon)
**Files:**
- Create: `app/telegram/client.py`
- Create: `app/telegram/auth.py`
- Test: `tests/test_telegram_client.py`

**Step 1: Write the failing test**
Create test with mocked Telethon events, testing channel filtering (only listening to enabled source channels), downloading media, passing deals into the pipeline, and sending to destination channels with FloodWait handling.
**Step 2: Run test to verify it fails**
`pytest tests/test_telegram_client.py` fails.
**Step 3: Write minimal implementation**
Implement `app/telegram/client.py` and interactive auth script `app/telegram/auth.py`.
**Step 4: Run test to verify it passes**
`pytest tests/test_telegram_client.py` passes.
**Step 5: Commit**
`git commit -m "feat: telethon telegram userbot listener and sender"`

---

### Task 9: Phase 3 — WhatsApp Bridge & Subprocess Listener
**Files:**
- Create: `app/whatsapp/package.json`
- Create: `app/whatsapp/listener.js`
- Create: `app/whatsapp/bridge.py`
- Test: `tests/test_whatsapp_bridge.py`

**Step 1: Write the failing test**
Test WhatsApp bridge launching subprocess or processing JSON lines:
`{"platform": "whatsapp", "source": "group@g.us", "text": "...", "has_media": false}`
Feed into the deal pipeline.
**Step 2: Run test to verify it fails**
`pytest tests/test_whatsapp_bridge.py` fails.
**Step 3: Write minimal implementation**
Implement Node.js listener script using `whatsapp-web.js` with QR code terminal output, and Python bridge subprocess reader in `app/whatsapp/bridge.py`.
**Step 4: Run test to verify it passes**
`pytest tests/test_whatsapp_bridge.py` passes.
**Step 5: Commit**
`git commit -m "feat: whatsapp web listener and python subprocess bridge"`

---

### Task 10: Phase 2 — Web Dashboard (FastAPI + Jinja2 + Responsive UI)
**Files:**
- Create: `app/web/server.py`
- Create: `app/web/routes.py`
- Create: `app/web/templates/base.html`
- Create: `app/web/templates/index.html` (Live feed, stats, pause/resume)
- Create: `app/web/templates/tags.html` (Affiliate tag manager)
- Create: `app/web/templates/channels.html` (Channel manager)
- Create: `app/web/templates/settings.html` (Bot settings)
- Create: `app/web/templates/logs.html` (Error logs)
- Create: `app/web/static/app.css`
- Create: `app/web/static/app.js`
- Test: `tests/test_web_api.py`

**Step 1: Write the failing tests**
Test all web routes:
- GET `/`: Dashboard live feed, stats strip, pause status.
- POST `/api/pause` and `/api/resume`: Global pause toggle.
- GET `/tags`, POST `/api/tags`, POST `/api/tags/{id}/toggle`, POST `/api/tags/{id}/delete`.
- GET `/channels`, POST `/api/channels`, POST `/api/channels/{id}/toggle`, POST `/api/channels/{id}/delete`.
- GET `/settings`, POST `/api/settings` (update min_gap, freshness_window, duplicate_window).
- GET `/logs`: Error log list.
- GET `/api/deals`: JSON live feed for auto-refreshing table.
**Step 2: Run tests to verify they fail**
`pytest tests/test_web_api.py` fails.
**Step 3: Write minimal implementation**
Implement FastAPI app, Jinja2 templates, REST endpoints, and modern clean CSS/JS.
**Step 4: Run tests to verify they pass**
`pytest tests/test_web_api.py` passes.
**Step 5: Commit**
`git commit -m "feat: local web dashboard with live feed, tags, channels, settings, and stats"`

---

### Task 11: End-to-End Orchestrator, CLI, and Full Pipeline Integration
**Files:**
- Create: `app/main.py`
- Test: `tests/test_end_to_end.py`

**Step 1: Write the failing test**
Create end-to-end integration test simulating incoming deal messages (text + image), running through all 6 stages, verifying database records, rate-limited delivery, duplicate rejection, and stale rejection.
**Step 2: Run test to verify it fails**
`pytest tests/test_end_to_end.py` fails.
**Step 3: Write minimal implementation**
Implement orchestrator in `app/main.py` tying together Telegram, WhatsApp, Pipeline, Publisher, and FastAPI in an `asyncio` event loop.
**Step 4: Run test to verify it passes**
`pytest tests/test_end_to_end.py` passes.
**Step 5: Commit**
`git commit -m "feat: main bot orchestrator and full pipeline integration"`

---

### Task 12: Deployment, Systemd Service, Setup Scripts & Documentation
**Files:**
- Create: `systemd/dealbot.service`
- Create: `scripts/setup.sh`
- Create: `scripts/run.sh`
- Create: `scripts/run.bat`
- Create: `README.md`

**Step 1: Write systemd unit file, setup scripts, and runner scripts**
Implement systemd user service according to PRD section 10 and 11.
Write bash and batch scripts for easy setup and launch.
**Step 2: Validate service configuration and scripts**
Verify file syntax, paths, and environment bindings.
**Step 3: Update README.md with complete Ubuntu laptop setup guide**
Telethon login instructions, WhatsApp pairing, systemd service management, power & lid-close settings.
**Step 4: Run full test suite across the entire project**
Run `pytest` to ensure 100% test pass rate.
**Step 5: Commit**
`git commit -m "docs: add setup scripts, systemd unit, and complete documentation"`
