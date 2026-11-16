#!/usr/bin/env bash
# DealBot — Automated Setup Script for Ubuntu 22.04 / 24.04 LTS
set -e

echo "=========================================================="
echo "⚡ Setting up DealBot (Local Ubuntu Edition)"
echo "=========================================================="

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_DIR"

# 1. Check Python version
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 is not installed. Run: sudo apt update && sudo apt install -y python3 python3-venv python3-pip"
    exit 1
fi

echo "📦 1. Creating Python virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

echo "📥 2. Installing Python dependencies..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 3. Check Node.js for WhatsApp listener (Phase 3)
if command -v node &> /dev/null && command -v npm &> /dev/null; then
    echo "📦 3. Setting up WhatsApp companion listener dependencies..."
    cd app/whatsapp
    if [ ! -d "node_modules" ]; then
        npm install --production
    fi
    cd "$APP_DIR"
else
    echo "⚠️  Node.js or npm not detected. WhatsApp listener will be inactive until Node.js 18+ is installed."
fi

# 4. Initialize SQLite Database and seeded tags
echo "🗄️  4. Initializing SQLite database and preloaded platforms..."
python3 -c "from app.database import init_db; init_db(); print('✅ Database initialized successfully at data/dealbot.db')"

# 5. Copy environment file if missing
if [ ! -f ".env" ]; then
    echo "📝 5. Creating .env from .env.example..."
    cp .env.example .env
    echo "👉 Please edit .env with your Telegram API ID and Hash (from https://my.telegram.org)"
fi

# 6. Offer systemd user service setup
echo ""
echo "🚀 6. Systemd user service installation:"
SERVICE_DIR="$HOME/.config/systemd/user"
mkdir -p "$SERVICE_DIR"

# Generate tailored service with actual path
cat <<EOF > "$SERVICE_DIR/dealbot.service"
[Unit]
Description=DealBot — Local Ubuntu Edition
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/venv/bin/python -m app.main
Restart=always
RestartSec=10
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=default.target
EOF

echo "✅ Installed systemd service to: $SERVICE_DIR/dealbot.service"
echo ""
echo "To enable DealBot to run automatically on boot:"
echo "   systemctl --user daemon-reload"
echo "   systemctl --user enable --now dealbot"
echo "   loginctl enable-linger \$USER"
echo ""
echo "=========================================================="
echo "🎉 Setup complete! You can also start manually via:"
echo "   ./scripts/run.sh"
echo "   Dashboard: http://localhost:8000"
echo "=========================================================="
