# DealBot — Low-Level Design (LLD) Architecture

This document details the classes, module interfaces, sequence interactions, database schema, deal lifecycle states, and web API routing of **DealBot**.

---

## 1. Class & Module Architecture

```mermaid
classDiagram
    class DealBotOrchestrator {
        +Path db_path
        +TelegramBotClient telegram_client
        +DealQueuePublisher publisher
        +WhatsAppBridge whatsapp_bridge
        +process_incoming_deal(payload: DealPayload) None
        +start() None
        +stop() None
    }

    class TelegramBotClient {
        +Path db_path
        +TelegramClient client
        +Callable deal_handler
        +start_listening() None
        +send_deal(destinations: List~str~, text: str, photo_path: str, max_retries: int) bool
        +stop() None
    }

    class WhatsAppBridge {
        +Callable deal_handler
        +Path db_path
        +Path media_dir
        +Process process
        +handle_stdout_line(line_text: str) None
        +start() None
        +stop() None
    }

    class DealQueuePublisher {
        -Queue~DealPayload~ _queue
        +Callable sender_callback
        +Path db_path
        +float last_post_time
        +push(deal: DealPayload) None
        +process_next() bool
        +start() None
        +stop() None
        -_cleanup_media(deal: DealPayload) None
        -_run_loop() None
    }

    class DealPayload {
        +str source_channel
        +str raw_text
        +str original_url
        +str expanded_url
        +str platform
        +str affiliate_url
        +str product_name
        +str price
        +str original_price
        +bool has_photo
        +str photo_path
        +datetime created_at
        +str status
    }

    class DealRecord {
        +int id
        +str source_channel
        +str platform
        +str product_name
        +str price
        +str original_price
        +str original_url
        +str affiliate_url
        +bool has_photo
        +str status
        +datetime created_at
        +datetime posted_at
    }

    class ChannelRecord {
        +int id
        +str messaging_platform
        +str channel_id
        +str label
        +str direction
        +bool enabled
    }

    class AffiliateTagRecord {
        +int id
        +str platform_name
        +str domain
        +str param_name
        +str tag_value
        +bool enabled
    }

    class Config {
        +int telegram_api_id
        +str telegram_api_hash
        +str dashboard_host
        +int dashboard_port
        +int min_gap_seconds
        +int freshness_window_minutes
        +int duplicate_window_hours
        +bool bot_paused
        +Path db_path
        +Path media_temp_dir
    }

    DealBotOrchestrator *-- TelegramBotClient
    DealBotOrchestrator *-- WhatsAppBridge
    DealBotOrchestrator *-- DealQueuePublisher
    DealBotOrchestrator ..> DealPayload : processes
    DealBotOrchestrator ..> Config : reads
    DealQueuePublisher o-- DealPayload : queues
    TelegramBotClient ..> DealPayload : emits
    WhatsAppBridge ..> DealPayload : emits
```

---

## 2. End-to-End Pipeline & IPC Sequence

```mermaid
sequenceDiagram
    autonumber
    participant SRC as Source Chat (TG / WA)
    participant LIS as TelegramBotClient / WhatsAppBridge
    participant ORCH as DealBotOrchestrator
    participant EXT as extractor.py
    participant DET as platform_detector.py
    participant TAG as tag_replacer.py
    participant DUP as duplicate_checker.py
    participant PAR as parser.py
    participant DB as database.py (SQLite)
    participant PUB as DealQueuePublisher
    participant FMT as formatter.py

    alt Telegram Message
        SRC->>LIS: events.NewMessage
        LIS->>DB: get_channels(direction="source", platform="telegram")
        LIS->>LIS: download_media() to media_temp_dir
    else WhatsApp Message
        SRC->>LIS: listener.js stdout JSON line
        LIS->>DB: get_channels(direction="source", platform="whatsapp")
        LIS->>LIS: decode media_base64 to media_temp_dir
    end

    LIS->>ORCH: process_incoming_deal(DealPayload)
    ORCH->>EXT: extract_urls(raw_text)
    EXT-->>ORCH: urls[0]
    ORCH->>EXT: expand_url(first_url) [HEAD / GET fallback]
    EXT-->>ORCH: expanded_url

    ORCH->>DET: detect_platform(expanded_url)
    DET->>DB: get_affiliate_tags()
    DB-->>DET: List[AffiliateTagRecord]
    DET-->>ORCH: tag_record (or None)

    alt Unsupported Platform
        ORCH->>DB: insert_deal(status="unsupported_platform")
    else Supported Platform
        ORCH->>TAG: replace_affiliate_tag(expanded_url, tag_record)
        TAG-->>ORCH: tagged_url
        ORCH->>DUP: is_duplicate_deal(tagged_url)
        DUP->>DB: get_config_value("duplicate_window_hours") & check_duplicate_deal()
        DB-->>DUP: bool

        alt Duplicate Deal
            ORCH->>DB: insert_deal(status="duplicate")
        else Unique Deal
            ORCH->>PAR: parse_product_details(raw_text)
            PAR-->>ORCH: product_name, price, original_price
            ORCH->>PUB: push(payload)
        end
    end

    loop Every 1s in _run_loop()
        PUB->>DB: get_config_value("bot_paused")
        alt Not Paused & Queue Non-Empty
            PUB->>DB: get_config_value("freshness_window_minutes")
            alt Age > freshness_window
                PUB->>DB: insert_deal(status="stale")
                PUB->>PUB: _cleanup_media(deal)
            else Fresh Deal
                PUB->>DB: get_config_value("min_gap_seconds")
                PUB->>PUB: await asyncio.sleep(wait_time)
                PUB->>FMT: format_deal_message(...)
                FMT-->>PUB: formatted_message
                PUB->>DB: get_channels(direction="destination", enabled_only=True)
                PUB->>LIS: send_deal(dests, formatted_message, photo_path)
                LIS-->>PUB: success (with FloodWaitError retry)
                PUB->>DB: insert_deal(status="posted" | "failed")
                PUB->>PUB: _cleanup_media(deal)
            end
        end
    end
```

---

## 3. Database Schema (`data/dealbot.db`)

```mermaid
erDiagram
    deals {
        INTEGER id PK
        TEXT source_channel
        TEXT platform
        TEXT product_name
        TEXT price
        TEXT original_price
        TEXT original_url
        TEXT affiliate_url
        INTEGER has_photo
        TEXT status
        DATETIME created_at
        DATETIME posted_at
    }

    channels {
        INTEGER id PK
        TEXT messaging_platform
        TEXT channel_id
        TEXT label
        TEXT direction
        INTEGER enabled
    }

    affiliate_tags {
        INTEGER id PK
        TEXT platform_name
        TEXT domain UK
        TEXT param_name
        TEXT tag_value
        INTEGER enabled
    }

    config {
        TEXT key PK
        TEXT value
    }

    logs {
        INTEGER id PK
        TEXT level
        TEXT message
        DATETIME created_at
    }
```

---

## 4. Deal Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> IncomingMessage : Telegram / WhatsApp event
    IncomingMessage --> Ignored : No HTTP(S) URL in text
    IncomingMessage --> Pending : URL extracted & expanded

    Pending --> unsupported_platform : Domain not in affiliate_tags
    Pending --> duplicate : Affiliate URL seen within duplicate_window_hours
    Pending --> Queued : Product/price parsed & pushed to DealQueuePublisher

    Queued --> Queued : bot_paused == true
    Queued --> stale : Age > freshness_window_minutes
    Queued --> Publishing : Fresh & min_gap_seconds elapsed

    Publishing --> posted : send_deal() succeeds
    Publishing --> failed : send_deal() fails after retries

    Ignored --> [*]
    unsupported_platform --> [*]
    duplicate --> [*]
    stale --> [*]
    posted --> [*]
    failed --> [*]
```

---

## 5. Web Dashboard & REST API Architecture (`app/web/`)

```mermaid
flowchart LR
    CLIENT["Browser / HTTP Client"] --> APP["FastAPI (create_app in server.py)"]
    APP --> STATIC["/static (app.css, app.js)"]
    APP --> ROUTER["APIRouter (routes.py)"]

    subgraph UI["HTML Pages (Jinja2Templates)"]
        P1["GET / (index.html - Live Feed)"]
        P2["GET /tags (tags.html)"]
        P3["GET /channels (channels.html)"]
        P4["GET /settings (settings.html)"]
        P5["GET /logs (logs.html)"]
    end

    subgraph API["JSON REST Endpoints"]
        A1["GET /api/deals"]
        A2["POST /api/pause & /api/resume"]
        A3["GET/POST /api/tags & /api/tags/{id}/toggle|delete"]
        A4["GET/POST /api/channels & /api/channels/{id}/toggle|delete"]
        A5["GET/POST /api/settings"]
        A6["GET /api/logs"]
    end

    ROUTER --> UI
    ROUTER --> API
    UI --> DB[("app/database.py (SQLite)")]
    API --> DB
```
