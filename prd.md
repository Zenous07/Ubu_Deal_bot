# DealBot — Product Requirements Document

**Version:** 1.5 · Local Ubuntu Edition  
**Prepared:** November 2026

---

## Table of Contents

1. [Overview](#1-overview)
2. [Goals and Non-Goals](#2-goals-and-non-goals)
3. [How It Works — Full Pipeline](#3-how-it-works--full-pipeline)
4. [Affiliate Platform Support](#4-affiliate-platform-support)
5. [Queue, Rate Limiting and Duplicate Prevention](#5-queue-rate-limiting-and-duplicate-prevention)
6. [Tech Stack](#6-tech-stack)
7. [Output Message Format](#7-output-message-format)
8. [Web Dashboard](#8-web-dashboard)
9. [Database Schema](#9-database-schema)
10. [Local Hosting & Laptop Setup](#10-local-hosting--laptop-setup)
11. [Build Phases](#11-build-phases)
12. [Risks and Mitigations](#12-risks-and-mitigations)
13. [Out of Scope for v1](#13-out-of-scope-for-v1)
14. [Glossary](#14-glossary)

---

## 1. Overview

### 1.1 What is DealBot?

DealBot is a personal automation bot that monitors deal-sharing groups on Telegram and WhatsApp, intercepts product links from Amazon, Flipkart, Meesho, Ajio, Myntra, or any other platform you configure, replaces the affiliate tag with your own ID, and immediately re-posts the deal — with the product name, price, product photo, and your monetised link — to your own destination channel or group.

The bot runs **locally in the background on your Ubuntu laptop** as a `systemd` service, processing deals automatically whenever your laptop is powered on and connected to the internet.

### 1.2 The problem it solves

Large Indian deal communities post hundreds of deals every day across Amazon, Flipkart, Meesho, Ajio, and more. Every link already carries an affiliate tag belonging to whoever runs that channel. If you reshare that link, they earn the commission — not you. DealBot intercepts those links the moment they arrive, swaps the affiliate tag for yours, and posts to your own audience automatically. You earn on every purchase your audience makes, with zero manual effort.

### 1.3 Who is this for?

- A single person running their own Telegram channel or WhatsApp group for deals.
- Someone who is a member of source deal channels but does not own or admin them.
- Personal use only — running locally on your own machine without cloud accounts or recurring server fees.

### 1.4 Positioning

> **"India's first AI-assisted affiliate deal bot"** — fully automated deal reposting across multiple platforms, with intelligent product parsing and media forwarding, running locally on Ubuntu.

---

## 2. Goals and Non-Goals

### 2.1 Goals

- Monitor one or more source Telegram channels and WhatsApp groups for new deal posts.
- Extract product links from incoming messages and expand shortened URLs (`amzn.to`, `fkrt.ly`, `bit.ly`, etc.) to their full canonical form.
- Detect which platform the link belongs to (Amazon, Flipkart, Meesho, Ajio, Myntra, or any custom platform you add) and replace the affiliate tag with your configured ID for that platform.
- Parse the product name and price from the message text using regex pattern matching.
- Download and forward the product photo if one is attached to the original message (leveraging your unmetered local broadband instead of cloud egress caps).
- Prevent duplicate posts — do not repost the same product URL within a configurable window (default: 24 hours).
- Queue incoming deals in memory and post them one by one respecting a minimum gap between posts (default: 30 seconds) to prevent burst flooding of the destination channel.
- Automatically discard any queued deal older than a configurable freshness window (default: 10 minutes) so stale deals are never posted after a sleep/wake cycle or sale spike.
- Run silently in the background on your local Ubuntu laptop with auto-start on boot and crash recovery via `systemd`.
- Provide a local web dashboard (`http://localhost:8000`) to view live deal activity, manage affiliate tags per platform, manage source and destination channels, and control the bot.

### 2.2 Non-Goals

- Multi-user support or SaaS features. This is personal software for one person.
- Cloud deployment, Docker containers, or remote server administration.
- Analytics, click tracking, or affiliate earnings reporting.
- A mobile app. The dashboard is accessed via your local browser (or over your home LAN/Tailscale if desired).
- Category or price filters. Every deal that passes the duplicate and freshness checks goes out.
- Telegram bot account mode (bot token). The bot always runs as a userbot.

---

## 3. How It Works — Full Pipeline

Every incoming message flows through six stages. Each stage is a focused Python function running inside a single local Python process.

```
Incoming message
      │
      ▼
Stage 1 — Message Listener        Telethon / whatsapp-web.js
      │
      ▼
Stage 2 — URL Extract + Expand    Regex + httpx HEAD request
      │
      ▼
Stage 3 — Platform Detection      Match domain → affiliate_tags table
      │
      ▼
Stage 4 — Affiliate Tag Replace   urllib.parse query string swap
      │
      ▼
Stage 5 — Duplicate Check         Query deals table, configurable window
      │
      ▼
Stage 6 — Queue, Parse + Publish  In-memory queue + Regex + Telethon send_file/send_message
```

---

### Stage 1 — Message Listener

The bot logs in as your personal Telegram account using Telethon and subscribes to new messages in every source channel or group you have configured. When a new message arrives, the full message object — text, media, sender, timestamp — is passed to Stage 2.

For WhatsApp (Phase 3), a companion local Node.js process using `whatsapp-web.js` listens to configured WA groups and pipes each incoming message as a JSON line to the Python bot via `subprocess.Popen`.

> **Why Telethon (userbot) and not a regular Telegram Bot?**  
> A Telegram bot account can only receive messages in groups where it has been explicitly added as an admin. Since you are only a *member* of the source channels — not an owner — you cannot add a bot to them. A Telethon userbot listens as your real user account, exactly the way you would read messages manually.

---

### Stage 2 — URL Extractor and Expander

A regex scans the full message text for any URL. If a URL is a shortened link (`amzn.to`, `fkrt.ly`, `dl.flipkart.com`, `bit.ly`, or any other shortener), the bot sends an HTTP `HEAD` request to follow the redirect chain and recover the final destination URL. The resolved full URL is then passed to Stage 3.

If no URL is found in the message, the message is silently ignored.

> **Why HTTP HEAD and not GET?**  
> A `HEAD` request retrieves only the response headers (`Location`) without downloading the page body. This makes it extremely fast (typically under 200ms) and avoids triggering bot-detection systems on your home IP address.

---

### Stage 3 — Platform Detection

The bot takes the final resolved URL, extracts its domain, and looks it up in the local SQLite `affiliate_tags` table to determine which platform it belongs to and which affiliate parameter to use.

Examples:
- `amazon.in` → Amazon → `tag` parameter
- `flipkart.com` → Flipkart → `affid` parameter
- `meesho.com` → Meesho → `referral_code` parameter
- `ajio.com` → Ajio → UTM parameters
- Any domain you add via the dashboard → your custom parameter

If the domain does not match any configured platform, the deal is **skipped and logged** as `unsupported_platform`.

---

### Stage 4 — Affiliate Tag Replacer

Once the platform is identified, the bot rewrites the affiliate portion of the URL using Python's built-in `urllib.parse`:

1. Parse the URL into its components (scheme, host, path, query string).
2. Remove the existing affiliate parameter from the query string (e.g. strip `tag=someoneelses-21`).
3. Insert your configured tag value for that platform (e.g. append `tag=yourtag-21`).
4. Reconstruct the full URL.

If the original URL has no affiliate parameter, your tag is simply appended. If a platform has no tag configured yet in your dashboard, the URL is posted as-is.

---

### Stage 5 — Duplicate Check

Before queuing or parsing, the bot queries the `deals` table: does a row exist with the same canonical product URL posted within the last 24 hours? If yes, the deal is logged as `duplicate` and dropped.

The duplicate window is configurable in the dashboard (default: 24 hours). Setting it to `0` disables duplicate checking entirely.

> **Why compare URLs after tag replacement, not before?**  
> Two source channels may carry the same product with different affiliate tags. Comparing after your tag has been injected normalises the URLs so the same product is always caught regardless of which source channel it came from.

---

### Stage 6 — Queue, Product Parser, and Publisher

**Queuing** — Deals that pass Stage 5 are pushed into an in-memory queue with their arrival timestamp.

**Parsing** — A background publisher loop pulls the next deal off the queue and extracts three fields from the original message text using regex:
- **Product name:** the first non-empty line that is not a URL and does not begin with `₹`.
- **Discounted price:** the first `₹` amount found in the text.
- **Original / MRP price:** the second `₹` amount, or any amount preceded by `MRP`, `was`, `M.R.P`, or wrapped in a strikethrough marker.

**Freshness & Gap Checks** — Before sending, the publisher checks:
1. Has this deal been waiting longer than the freshness window (default: 10 minutes)? If yes, discard it and log as `stale`. (This also protects your channel if your laptop wakes from sleep and Telethon fetches a backlog of missed messages.)
2. Has the minimum gap (default: 30 seconds) elapsed since the last post? If not, wait out the remainder.

**Publishing** — If the source message had a photo attached, Telethon downloads it to `/tmp` (or memory buffer), sends it with the formatted caption via `send_file`, and immediately deletes the temporary file. Text-only deals are sent via `send_message`. The deal is then written to the `deals` table with status `posted`.

---

## 4. Affiliate Platform Support

### 4.1 Pre-configured platforms

The following platforms are pre-loaded into the `affiliate_tags` table on first run:

| Platform | Domain | Affiliate parameter | Example tag format |
|---|---|---|---|
| Amazon India | `amazon.in` | `tag` | `yourtag-21` |
| Flipkart | `flipkart.com` | `affid` | Flipkart Affiliate ID |
| Meesho | `meesho.com` | `referral_code` | Meesho referral code |
| Ajio | `ajio.com` | `utm_source`, `utm_medium` | UTM-based tracking |
| Myntra | `myntra.com` | `ef_id` | Affiliate network parameter |

### 4.2 Adding a custom platform

From the local dashboard's Affiliate Tag Manager, click **Add Platform** and fill in:
- **Platform name** (e.g. `Nykaa`)
- **Domain** (e.g. `nykaa.com`)
- **Affiliate parameter** (e.g. `utm_source`)
- **Your tag value** (your affiliate code)

Changes take effect immediately without restarting the service.

### 4.3 Disabling a platform

Each platform has an `enabled` toggle. If disabled, links from that domain are still detected and posted, but without tag replacement.

---

## 5. Queue, Rate Limiting and Duplicate Prevention

### 5.1 What is NOT used

- **Posts-per-hour cap** — not used, so peak sale events (Big Billion Days, Great Indian Festival) are never artificially throttled.
- **Quiet hours** — not used. The bot runs whenever your Ubuntu laptop is awake.

### 5.2 Time-bounded in-memory queue

```
Deal arrives → pushed into in-memory queue
                      │
              Publisher loop (runs every second)
                      │
              Is queue empty?  → yes → sleep
                      │ no
              Pop next deal from queue
                      │
              Is deal older than freshness window (10m)?
                      │ yes → discard, log as `stale`
                      │ no
              Has minimum gap (30s) elapsed since last post?
                      │ no → wait remainder
                      │ yes
              Post the deal (with photo if present) → log as `posted`
```

**Why in-memory and not a database queue?**  
If you reboot your laptop or restart the service during a busy period, the queue clears automatically so your channel isn't flooded with outdated deals on boot.

### 5.3 Configuration Summary

| Setting | Default | Configurable via dashboard |
|---|---|---|
| Minimum gap between posts | 30 seconds | Yes (minimum 15s recommended) |
| Deal freshness window | 10 minutes | Yes |
| Duplicate window | 24 hours | Yes (set to 0 to disable) |
| Posts per hour cap | None | No |

---

## 6. Tech Stack

Minimal, lightweight, and tailored for a local Ubuntu desktop/laptop environment so it consumes negligible RAM and CPU while you use your machine for other tasks.

| Library / Tool | Job | Why this one |
|---|---|---|
| **Python 3.11+** | Runtime | Pre-installed or trivially available via `apt` on Ubuntu. |
| **Telethon** | Telegram userbot | Mature Python library for Telegram user accounts; handles session persistence, media downloads, `FloodWait` errors, and network reconnects automatically. |
| **httpx** | HTTP client | Used for fast async `HEAD` requests to expand short URLs. |
| **BeautifulSoup4** | HTML parser | Fallback only — scrapes product title/price if missing from message text. |
| **FastAPI + Uvicorn** | Local web server | Serves the dashboard UI and API on `127.0.0.1:8000` with minimal memory footprint (~30–50 MB RAM). |
| **Jinja2** | Dashboard templates | Plain server-side HTML templates. Zero Node.js/npm build overhead. |
| **SQLite** | Database | Single local file (`dealbot.db`). Zero background daemon, zero configuration. |
| **urllib.parse** | URL manipulation | Python standard library for query parameter replacement. |
| **whatsapp-web.js** | WhatsApp listener | Phase 3 only. Local Node.js process piped into Python via `subprocess.Popen`. |
| **systemd** | Process management | Built into Ubuntu. Runs DealBot silently in the background on boot and restarts it on crash. |

### What was deliberately excluded

- **Docker / Redis / Postgres / Celery:** Completely unnecessary overhead on a local Ubuntu machine for a single-user tool. Running directly in a Python `venv` uses under 80 MB of RAM total.
- **LLM APIs:** Regex handles 95%+ of deal formats instantaneously with zero API costs.

---

## 7. Output Message Format

Every outgoing deal post follows this exact format:

```
boAt Rockerz 255 Pro+
₹999  ~~₹1,999~~
🛒 Buy now → https://amzn.to/yourafflink
```

| Element | Source | Notes |
|---|---|---|
| **Product name** | Parsed from message text | First non-URL, non-price line of the source message. |
| **Discounted price** | Parsed from message text | First `₹` amount found. |
| **Original MRP** | Parsed from message text | Second `₹` amount or value after `MRP`. Rendered with `~~strikethrough~~`. Omitted if not found. |
| **Affiliate link** | Generated in Stage 4 | Your tag-injected URL. Prefixed with 🛒 and `Buy now →`. |
| **Photo** | Forwarded from source message | Downloaded temporarily and attached as the post image if present in the source message. Omitted if source was text-only. |

> **Why photos are included in the Local Ubuntu Edition:**  
> Cloud free tiers restrict outbound bandwidth to 1 GB/month, making image forwarding impractical. Because your laptop runs on your local broadband/Wi-Fi connection without strict egress metering, DealBot downloads and re-uploads product images cleanly—hiding the original source channel's identity while giving your audience rich visual posts.

---

## 8. Web Dashboard

The dashboard is a locally hosted web interface served by FastAPI at `http://localhost:8000`. By default, it binds to `127.0.0.1` so it is only accessible on your laptop (with optional Basic Auth if you expose it over your local network or Tailscale).

### 8.1 Live Feed
- Table of the most recent 100 deals processed, auto-refreshed every 30 seconds.
- Columns: **Product name**, **Platform**, **Price**, **Source channel**, **Status** (`posted`, `duplicate`, `stale`, `failed`, `unsupported_platform`), and **Time**.

### 8.2 Affiliate Tag Manager
- View, edit, toggle on/off, add, or delete e-commerce platforms and their affiliate tags with instant hot-reload (no service restart required).

### 8.3 Channel Manager
- Add, toggle, or remove Telegram and WhatsApp source/destination channels by username, group JID, or numeric ID.

### 8.4 Bot Settings
- Configure **Minimum gap between posts** (default: 30s), **Deal freshness window** (default: 10m), and **Duplicate window** (default: 24h).

### 8.5 Bot Controls
- **Global pause / resume** toggle.
- **Stats strip** (deals posted today, this week, all time; duplicates skipped).
- **Error log** (last 20 error entries).

---

## 9. Database Schema

Stored locally in `~/dealbot/data/dealbot.db` using SQLite.

### `deals`
| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment primary key. |
| `source_channel` | TEXT | Label of the source channel. |
| `platform` | TEXT | Matched platform name (e.g. `Amazon`). Null if unrecognised. |
| `product_name` | TEXT | Parsed product name. |
| `price` | TEXT | Discounted price string (e.g. `₹999`). |
| `original_price` | TEXT | MRP / original price string. |
| `original_url` | TEXT | Full expanded URL from the source message. |
| `affiliate_url` | TEXT | URL with your affiliate tag injected. |
| `has_photo` | BOOLEAN | Whether a product photo was attached and forwarded. |
| `status` | TEXT | `posted`, `duplicate`, `stale`, `failed`, or `unsupported_platform`. |
| `created_at` | DATETIME | When the deal was detected. |
| `posted_at` | DATETIME | When it was published. Null if not posted. |

### `channels`
| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment primary key. |
| `messaging_platform` | TEXT | `telegram` or `whatsapp`. |
| `channel_id` | TEXT | Telegram channel/group ID or WhatsApp group JID. |
| `label` | TEXT | Human-readable name. |
| `direction` | TEXT | `source` or `destination`. |
| `enabled` | BOOLEAN | Default: `true`. |

### `affiliate_tags`
| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment primary key. |
| `platform_name` | TEXT | Human-readable label (e.g. `Amazon`). |
| `domain` | TEXT | Domain to match (e.g. `amazon.in`). |
| `param_name` | TEXT | Query parameter to replace (e.g. `tag`). |
| `tag_value` | TEXT | Your affiliate ID. |
| `enabled` | BOOLEAN | If false, links post without tag replacement. |

### `config`
| Key | Default | Description |
|---|---|---|
| `min_gap_seconds` | `30` | Minimum seconds between consecutive outgoing posts. |
| `freshness_window_minutes` | `10` | Maximum minutes a deal can wait in the queue before being discarded as stale. |
| `duplicate_window_hours` | `24` | Hours before a posted URL can be reposted (`0` = disabled). |
| `bot_paused` | `false` | Global pause flag. |

---

## 10. Local Hosting & Laptop Setup

| Item | Detail |
|---|---|
| **Host Machine** | Your local Ubuntu laptop (Ubuntu 22.04 / 24.04 LTS) |
| **Directory Layout** | `~/dealbot/` containing `venv/`, `app/`, `dealbot.db`, and `dealbot.session` |
| **Cost** | ₹0 (uses existing hardware and home internet) |
| **Resource Footprint** | ~60–90 MB RAM, <1% idle CPU |
| **Dashboard Access** | `http://localhost:8000` (bound to `127.0.0.1` for local security) |
| **Process Management** | `systemd` user service (`systemctl --user enable --now dealbot`) — starts automatically when you log in and restarts on crash |
| **Power & Sleep Policy** | Configure Ubuntu power settings so the laptop does not suspend when plugged into AC power (or lid-close action set to `ignore` when acting as a server) |
| **Backups** | Local copy or automated `cron` backup of `dealbot.session` and `dealbot.db` to an external drive or private cloud folder |

### Local Laptop Considerations
- **Lid-Close / Suspend Behaviour:** Unlike a cloud VM, a laptop will pause background processes if it enters sleep/suspend mode. When running DealBot continuously, keep the laptop plugged into power and set Ubuntu's power profile to **Performance / Balanced** with automatic suspend disabled while on AC power.
- **Network Drops & Wake Recovery:** Home Wi-Fi occasionally drops or the laptop may be closed while traveling. Telethon automatically reconnects when internet returns, and the **10-minute freshness window** ensures any backlog of old deals received during offline periods is discarded rather than dumped into your channel all at once.
- **Dual-Boot Note:** If your laptop dual-boots another OS, DealBot will only run while booted into Ubuntu.

---

## 11. Build Phases

### Phase 1 — Core bot, Telegram only

**Goal:** Deals flow from source channel to your destination channel with your affiliate tag and photo, running locally on Ubuntu.

1. Create project directory `~/dealbot`, set up a Python virtual environment (`python3 -m venv venv`), and install `telethon`, `httpx`, and `beautifulsoup4`.
2. Run a one-time interactive login script to authenticate Telethon with your Telegram account and save `dealbot.session`.
3. Hard-code one source channel ID and one destination channel ID in a local config file to test.
4. Implement URL extractor (regex) and URL expander (`httpx` async `HEAD` requests).
5. Implement platform detection and `urllib.parse` affiliate tag replacement.
6. Implement SQLite duplicate checker (`deals` table).
7. Implement regex product/price parser and media downloader (`/tmp` temporary storage with cleanup after upload).
8. Implement the in-memory queue and publisher loop enforcing the 10-minute freshness window and 30-second minimum gap.
9. Test with 20 real messages from a source channel and verify text formatting, photos, and affiliate links.
10. Create a `systemd` user service (`~/.config/systemd/user/dealbot.service`) and enable lingering (`loginctl enable-linger $USER`) so the bot runs persistently in the background.

### Phase 2 — Local Web Dashboard

**Goal:** A local browser UI at `http://localhost:8000` to monitor and configure the bot without editing files or using the terminal.

1. Migrate hard-coded channels, affiliate tags, and settings into SQLite tables (`channels`, `affiliate_tags`, `config`).
2. Update the bot to read configuration dynamically from SQLite on each incoming message.
3. Install `fastapi`, `uvicorn`, and `jinja2` into `~/dealbot/venv`.
4. Build the **Live Feed**, **Affiliate Tag Manager**, **Channel Manager**, **Bot Settings**, and **Bot Controls** pages.
5. Bind Uvicorn to `127.0.0.1:8000` inside the same Python process (or run alongside the Telethon event loop via `asyncio`).

### Phase 3 — WhatsApp Support

**Goal:** Monitor WhatsApp groups locally alongside Telegram.

1. Install Node.js 18+ on Ubuntu via `nvm` or `apt` and install `whatsapp-web.js`.
2. Write a lightweight Node.js listener script that connects to WhatsApp Web (using a secondary phone number) and prints incoming group messages as JSON lines to `stdout`.
3. Launch the Node.js script from Python via `subprocess.Popen` and feed normalised messages into Stage 2 of the existing pipeline.
4. Manage WhatsApp group JIDs directly through the local Channel Manager dashboard.

---

## 12. Risks and Mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| Laptop goes to sleep / lid closed | Common | Disable auto-suspend when plugged into AC power in Ubuntu Settings (`gnome-control-center power`) or configure `HandleLidSwitch=ignore` in `/etc/systemd/logind.conf`. |
| Home Wi-Fi disconnects temporarily | Medium | Telethon handles automatic reconnection. On reconnect, the 10-minute freshness window drops stale messages so your channel isn't spammed with old deals. |
| Telegram issues a `FloodWait` | Low | Telethon catches `FloodWait` and sleeps automatically; the 30-second minimum gap keeps posting well within safe thresholds. |
| WhatsApp restricts the session number | Medium | Use a dedicated secondary SIM/number for `whatsapp-web.js`, never your primary personal number. |
| Source channel changes message format | Low–Medium | Deal is logged as `failed` and skipped; update the regex pattern in one function without losing database history. |
| Duplicate deal across multiple channels | Common | Stage 5 duplicate check catches identical canonical URLs within the 24-hour window before queuing. |
| Local `.session` or `.db` file lost | Low | Keep a local backup copy (e.g., `~/dealbot/backups/`) or sync to Google Drive/Git (excluding `.session` from public repos). |

---

## 13. Out of Scope for v1

- Multi-user support or public SaaS deployment.
- Cloud hosting (Oracle Cloud / GCP / AWS).
- Category filtering or discount percentage thresholds.
- Price history tracking or deal quality scoring.
- Click analytics or affiliate commission reporting.
- Desktop notifications or mobile push alerts.
- Deal aggregator URL support (CashKaro, GoPaisa, etc.).

---

## 14. Glossary

| Term | Definition |
|---|---|
| **Affiliate tag** | A unique query parameter in a product URL that credits a purchase to your affiliate account (e.g., `tag=yourtag-21`). |
| **Userbot** | A Telegram client authenticated as a real user account via Telethon, allowing you to read channels you are a member of without needing admin rights. |
| **Freshness window** | Maximum time (default: 10 minutes) a deal can sit in the in-memory queue before being discarded as `stale`—critical for preventing outdated deals after laptop sleep/wake cycles. |
| **Minimum gap** | Configurable delay (default: 30 seconds) between consecutive posts to prevent burst flooding. |
| **systemd user service** | Ubuntu's built-in service manager (`systemctl --user`) used to keep DealBot running silently in the background without requiring root privileges. |
| **Localhost (`127.0.0.1`)** | Your laptop's internal loopback network address, ensuring the web dashboard is private to your machine unless explicitly shared. |

---

*End of Document · DealBot PRD v1.5 · Local Ubuntu Edition*