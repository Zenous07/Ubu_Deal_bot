import asyncio
from pathlib import Path
from telethon import TelegramClient
from telethon.tl.types import Channel, Chat
from app.config import config

async def list_user_dialogs():
    """List all Telegram channels, supergroups, and groups with their IDs and titles."""
    session_file = Path(config.base_dir) / f"{config.telegram_session_name}.session"
    if not session_file.exists():
        print(f"❌ Session file not found at {session_file}. Please run authentication first:")
        print("   python -m app.telegram.auth")
        return

    client = TelegramClient(
        str(session_file),
        config.telegram_api_id,
        config.telegram_api_hash,
    )

    await client.connect()
    if not await client.is_user_authorized():
        print("❌ Telegram session is not authorized. Run python -m app.telegram.auth")
        await client.disconnect()
        return

    print("\n" + "=" * 70)
    print(" 📋 YOUR TELEGRAM CHANNELS AND GROUPS")
    print("=" * 70)
    print(f"{'TYPE':<12} | {'CHANNEL ID':<16} | {'USERNAME':<18} | {'TITLE'}")
    print("-" * 70)

    count = 0
    async for dialog in client.iter_dialogs():
        entity = dialog.entity
        if isinstance(entity, (Channel, Chat)):
            chat_type = "Channel" if getattr(entity, "broadcast", False) else "Group"
            username = f"@{entity.username}" if getattr(entity, "username", None) else "-"
            # Telegram channel IDs for API are prefixed with -100
            chan_id = str(dialog.id)
            title = dialog.title or "Untitled"
            print(f"{chat_type:<12} | {chan_id:<16} | {username:<18} | {title}")
            count += 1

    print("-" * 70)
    print(f"Total found: {count} channels/groups.")
    print("=" * 70 + "\n")
    print("👉 To add a channel in your Dashboard (http://localhost:8000/channels):")
    print("   • Channel ID: Copy the CHANNEL ID or USERNAME from above")
    print("   • Label: Give it any name you like (e.g. 'Flipkart Deals')")
    print("   • Direction: 'Source' for channels you monitor, 'Destination' for your own channel\n")

    await client.disconnect()

def main():
    asyncio.run(list_user_dialogs())

if __name__ == "__main__":
    main()
