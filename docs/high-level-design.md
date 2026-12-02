# DealBot — High-Level Design (HLD) Architecture

This document describes the high-level architecture, end-to-end data flow, and deployment topology of **DealBot (v1.5 · Local Ubuntu Edition)**.

---

## 1. System Context & Component Architecture

DealBot operates as a self-hosted local automation service that ingests deal messages from Telegram and WhatsApp, enriches and monetizes product links via a 6-stage pipeline, and republishes deals to destination channels while exposing a local web dashboard.

```mermaid
flowchart TB
    subgraph External["External Platforms & Users"]
        TG_SRC["Telegram Source Channels"]
        WA_SRC["WhatsApp Source Groups"]
        SHORT["URL Shorteners (amzn.to, fkrt.ly, bit.ly)"]
        ECOM["E-Commerce Sites (Amazon, Flipkart, Meesho, Ajio, Myntra)"]
        TG_DST["Telegram Destination Channels"]
        USER["User Browser (http://127.0.0.1:8000)"]
    end

    subgraph Host["Local Host (Ubuntu systemd / Windows)"]
        subgraph Ingestion["Ingestion Layer"]
            TG_CLIENT["TelegramBotClient (Telethon Userbot)"]
            WA_NODE["WhatsApp Listener (listener.js / whatsapp-web.js)"]
            WA_BRIDGE["WhatsAppBridge (Subprocess Pipe Reader)"]
        end

        subgraph Core["Orchestration & 6-Stage Pipeline"]
            ORCH["DealBotOrchestrator (app/main.py)"]
            PIPE["Pipeline Stages (Extract, Detect, Tag, Dedup, Parse)"]
            QUEUE["DealQueuePublisher (In-Memory Queue & Rate Limiter)"]
        end

        subgraph Storage["Local Storage"]
            DB[("SQLite Database (data/dealbot.db, WAL Mode)")]
            MEDIA["Temp Media Dir (dealbot_media/)"]
        end

        subgraph Web["Presentation Layer"]
            FASTAPI["FastAPI Web Dashboard & REST API (uvicorn)"]
        end
    end

    TG_SRC -->|"NewMessage Events"| TG_CLIENT
    WA_SRC -->|"Chromium WebSocket"| WA_NODE
    WA_NODE -->|"JSON Lines (stdout)"| WA_BRIDGE

    TG_CLIENT -->|"DealPayload"| ORCH
    WA_BRIDGE -->|"DealPayload"| ORCH
    TG_CLIENT -.->|"Download Photo"| MEDIA
    WA_BRIDGE -.->|"Decode Base64 Photo"| MEDIA

    ORCH --> PIPE
    PIPE <-->|"HTTP HEAD / GET Redirects"| SHORT
    SHORT -.->|"Canonical URL"| ECOM
    PIPE <-->|"Read Tags, Config & Dedup Window"| DB
    PIPE -->|"Valid DealPayload"| QUEUE

    QUEUE -->|"Check Pause, Freshness, Rate Limit & Destinations"| DB
    QUEUE -->|"Formatted Deal + Photo"| TG_CLIENT
    QUEUE -->|"Record Status & Logs"| DB
    QUEUE -.->|"Cleanup Temp Photo"| MEDIA
    TG_CLIENT -->|"Send Message / File"| TG_DST

    USER <-->|"HTTP / Jinja2 / JSON API"| FASTAPI
    FASTAPI <-->|"CRUD Deals, Tags, Channels, Settings, Logs"| DB
```

---

## 2. High-Level Deal Processing Flow

```mermaid
flowchart LR
    A["1. Message Listener (Telegram / WhatsApp)"] --> B["2. URL Extractor & Async Expander"]
    B -->|"No URL found"| X1["Silently Ignore"]
    B -->|"Expanded URL"| C["3. Platform Detector"]
    C -->|"No domain match"| X2["Log as unsupported_platform"]
    C -->|"Matched AffiliateTagRecord"| D["4. Affiliate Tag Replacer"]
    D --> E["5. Duplicate Checker (24h Window)"]
    E -->|"Already posted"| X3["Log as duplicate"]
    E -->|"Unique deal"| F["6. Product & Price Parser"]
    F --> G["In-Memory Queue (DealQueuePublisher)"]
    G --> H{"Paused or Stale?"}
    H -->|"Paused"| G
    H -->|"Older than freshness window"| X4["Log as stale & Cleanup Media"]
    H -->|"Fresh"| I["Rate Limiter (30s Min Gap)"]
    I --> J["Message Formatter & Telegram Dispatch"]
    J --> K["Persist Deal (posted / failed) & Cleanup Media"]
```

---

## 3. Process & Deployment Topology

DealBot runs without cloud infrastructure using a single Python `asyncio` event loop that supervises the web server, Telegram client, publisher loop, and the optional Node.js WhatsApp subprocess.

```mermaid
flowchart TB
    SYS["systemd User Service (dealbot.service) / run.sh / run.bat"] --> PY["Python 3 Process (python -m app.main)"]

    subgraph PY_LOOP["Python asyncio Event Loop"]
        UVI["uvicorn.Server (FastAPI Dashboard on :8000)"]
        TELE["Telethon Update Loop (dealbot.session)"]
        PUB["DealQueuePublisher._run_loop (1s Tick)"]
        SUB["WhatsAppBridge._read_stream (Subprocess Manager)"]
    end

    PY --> PY_LOOP
    SUB -->|"spawn & pipe stdout/stderr"| NODE["Node.js Process (app/whatsapp/listener.js)"]
    NODE --> CHROME["Headless Chromium (.wwebjs_auth)"]

    PY_LOOP <-->|"sqlite3 WAL"| SQLITE[("data/dealbot.db")]
```
