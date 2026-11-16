import os
import sys
import asyncio
from pathlib import Path
from telethon import TelegramClient
from app.config import config

async def interactive_login(
    api_id: int = None,
    api_hash: str = None,
    phone: str = None,
    session_name: str = None,
):
    """Interactive authentication helper for Telethon userbot."""
    api_id = api_id or config.telegram_api_id
    api_hash = api_hash or config.telegram_api_hash
    phone = phone or config.telegram_phone
    session_name = session_name or config.telegram_session_name

    if not api_id:
        val = input("Enter your Telegram API ID (from https://my.telegram.org): ").strip()
        api_id = int(val)

    if not api_hash:
        api_hash = input("Enter your Telegram API HASH: ").strip()

    if not phone:
        phone = input("Enter your Phone Number with international code (e.g. +919876543210): ").strip()

    session_path = Path(config.base_dir) / f"{session_name}.session"
    print(f"\nAuthenticating Telethon userbot...")
    print(f"Session will be stored at: {session_path}")

    client = TelegramClient(str(session_path), api_id, api_hash)
    await client.start(phone=phone)

    me = await client.get_me()
    print(f"\nSuccessfully logged in as: {me.first_name} (@{me.username or 'no_username'}) [ID: {me.id}]")
    print(f"Session saved: {session_path}")
    await client.disconnect()

def main():
    print("=" * 60)
    print(" DealBot — Telegram Userbot Interactive Authentication")
    print("=" * 60)
    try:
        asyncio.run(interactive_login())
    except KeyboardInterrupt:
        print("\nAuthentication cancelled by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\nAuthentication failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
