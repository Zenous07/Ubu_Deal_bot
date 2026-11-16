#!/usr/bin/env bash
# DealBot — Runner script for Linux / Ubuntu
set -e

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_DIR"

if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
fi

python3 -m app.main
