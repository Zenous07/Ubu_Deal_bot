# DealBot — Personal Affiliate Deal Bot

**Version:** 1.5 · Local Ubuntu Edition  
*Automated deal reposting across Telegram and WhatsApp with affiliate tag replacement, product parsing, media forwarding, duplicate prevention, and a local web dashboard.*

---

## ⚡ Overview

DealBot is a personal automation service that monitors deal-sharing groups on **Telegram** and **WhatsApp**, intercepts product links from **Amazon India, Flipkart, Meesho, Ajio, Myntra** (or any custom platform), swaps their affiliate tags for your own ID, and immediately re-posts the deal with:
- Parsed product title
- Current discounted price & original MRP
- Product photo (leveraging your local unmetered broadband)
- Your monetised affiliate link

It runs silently in the background on your **local Ubuntu laptop** as a `systemd` user service, with **zero cloud costs or recurring server bills**.

---

## 🚀 Key Features

- **6-Stage Processing Pipeline:**
  1. **Message Listener:** Telethon userbot (listens as your user account without needing group admin rights) + WhatsApp companion bridge (`whatsapp-web.js`).
  2. **URL Extractor & Expander:** Regex URL scanner and async HTTP `HEAD` redirect follower for shorteners (`amzn.to`, `fkrt.ly`, `bit.ly`, etc.).
  3. **Platform Detection:** Matches domains against SQLite `affiliate_tags`.
  4. **Tag Replacement:** Clean query parameter rewriting using standard `urllib.parse`.
  5. **Duplicate Prevention:** 24-hour configurable lookback window to prevent reposting the same deal.
  6. **Rate-Limited Publisher:** In-memory queue enforcing a **30-second minimum gap** between posts and a **10-minute freshness window** to discard stale deals after laptop wake or sleep.
- **Local Web Dashboard (`http://localhost:8000`):**
  - **Live Deal Feed:** Auto-refreshing table (every 30s) showing deals, status, and direct links.
  - **Affiliate Tag Manager:** Hot-reloadable CRUD for e-commerce domains and affiliate codes.
  - **Channel Manager:** Add/toggle source and destination channels for Telegram and WhatsApp.
  - **Bot Settings & Controls:** Adjust rate limits and pause/resume bot instantly.
  - **System Logs:** Last 50 operational and error events.
- **Laptop-Optimized:**
  - Lightweight (<80 MB RAM, <1% idle CPU).
  - Background `systemd` user service with crash recovery and auto-start on boot.

---

## 📁 Project Structure

```
├── app/
│   ├── config.py              # Environment configuration & path resolver
│   ├── database.py            # SQLite schema, seeds, and CRUD operations
│   ├── models.py              # Pydantic data schemas
│   ├── pipeline/
│   │   ├── extractor.py       # URL extractor and async HEAD expander
│   │   ├── platform_detector.py # Domain & platform matcher
│   │   ├── tag_replacer.py    # Affiliate parameter replacer
│   │   ├── duplicate_checker.py # 24h duplicate window verification
│   │   ├── parser.py          # Regex product name and price extractor
│   │   ├── formatter.py       # Output message layout builder
│   │   └── queue_publisher.py # In-memory queue, freshness check & publisher
│   ├── telegram/
│   │   ├── auth.py            # Interactive CLI authentication for Telethon
│   │   └── client.py          # Telegram userbot listener & sender
│   ├── whatsapp/
│   │   ├── listener.js        # Node.js whatsapp-web.js listener
│   │   ├── package.json       # Node dependencies
│   │   └── bridge.py          # Python-Node subprocess pipe bridge
│   ├── web/
│   │   ├── server.py          # FastAPI application server
│   │   ├── routes.py          # Dashboard endpoints & REST API
│   │   ├── templates/         # Jinja2 HTML templates
│   │   └── static/            # Dashboard CSS and JavaScript
│   └── main.py                # Main application orchestrator
├── systemd/
│   └── dealbot.service        # Systemd user service unit definition
├── scripts/
│   ├── setup.sh               # Complete Ubuntu setup script
│   ├── run.sh                 # Linux startup script
│   └── run.bat                # Windows startup script
├── tests/                     # Comprehensive pytest test suite
├── requirements.txt           # Python production dependencies
├── requirements-dev.txt       # Development & testing dependencies
└── prd.md                     # Product Requirements Document
```

---

## 🛠️ Quickstart Installation (Ubuntu 22.04 / 24.04 LTS)

### 1. Clone & Run Setup Script
```bash
git clone <repo-url> ~/dealbot
cd ~/dealbot
chmod +x scripts/*.sh
./scripts/setup.sh
```
The setup script creates the virtual environment, installs Python packages, sets up Node.js dependencies for WhatsApp, initializes SQLite `data/dealbot.db`, and configures the `systemd` user service.

### 2. Configure Credentials (`.env`)
Edit `.env` and provide your Telegram API credentials (obtainable from https://my.telegram.org) for reading source channels as a user, and your Bot Token (from `@BotFather`) for posting to destination channels as a bot:
```env
TELEGRAM_API_ID=1234567
TELEGRAM_API_HASH=your_api_hash_here
TELEGRAM_PHONE=+919876543210
TELEGRAM_BOT_TOKEN=123456789:your_bot_token_here
```

### 3. One-Time Telegram Authentication
Authenticate your Telegram account to generate `dealbot.session`:
```bash
source venv/bin/activate
python -m app.telegram.auth
```
Follow the prompt to enter your phone number, login code sent to Telegram, and 2FA password (if enabled).

### 4. (Optional) WhatsApp Web Pairing
If you wish to monitor WhatsApp groups:
Ensure Node.js 18+ is installed:
```bash
cd app/whatsapp
npm install
```
When DealBot runs, it will print a QR code in the terminal or error log on first run. Scan it using WhatsApp on a dedicated secondary device.

---

## 💻 Running DealBot

### Option A: Via systemd (Recommended for persistent background running)
```bash
# Enable lingering so service runs without an active SSH/GUI session
loginctl enable-linger $USER

# Start and enable DealBot on boot
systemctl --user daemon-reload
systemctl --user enable --now dealbot

# Check status
systemctl --user status dealbot

# View live logs
journalctl --user -u dealbot -f
```

### Option B: Interactive Run
```bash
./scripts/run.sh
```
Or on Windows:
```cmd
scripts\run.bat
```

Once running, access the web dashboard in your browser:
👉 **`http://localhost:8000`**

---

## 🔋 Recommended Laptop Settings (Ubuntu)

To keep DealBot running continuously without getting suspended when closing your laptop lid:

1. **Disable Auto-Suspend on AC Power:**
   Open Ubuntu Settings -> **Power** -> set **Automatic Suspend** to **Off** when plugged in.

2. **Ignore Lid Close Action:**
   Edit `/etc/systemd/logind.conf`:
   ```bash
   sudo nano /etc/systemd/logind.conf
   ```
   Set:
   ```ini
   HandleLidSwitch=ignore
   HandleLidSwitchExternalPower=ignore
   ```
   Restart the systemd login daemon:
   ```bash
   sudo systemctl restart systemd-logind
   ```

---

## 🧪 Running Tests

A comprehensive test suite covering all pipeline stages, database operations, rate limiting, and web endpoints is included:

```bash
source venv/bin/activate
pytest -v
```

---

## 📄 License
Personal Use License. Built according to PRD v1.5 Local Ubuntu Edition.
