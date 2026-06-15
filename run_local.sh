#!/bin/bash

# Exit on error
set -e

echo "=== Google Meet Bot Local Runner ==="

echo "[1/3] Stopping and removing any existing local containers..."
docker stop meet-bot-local 2>/dev/null || true
docker rm meet-bot-local 2>/dev/null || true

echo "[2/3] Building local Docker image (this will use your cache)..."
docker build -t meet-bot-local .

echo "[3/3] Starting local Docker container on port 8000..."
# --shm-size=2g is CRITICAL to prevent Chrome from crashing when navigating complex pages
docker run -d \
  -p 8000:8000 \
  --name meet-bot-local \
  --shm-size=2g \
  meet-bot-local

echo "========================================================"
echo "✅ Bot is now running locally!"
echo "👉 Swagger UI / API: http://localhost:8000/docs"
echo "🖼️ Screenshots: http://localhost:8000/screenshots/latest.png"
echo "========================================================"
echo "Showing live logs (Press Ctrl+C to exit logs but keep the bot running):"
echo ""

# Tail the logs
docker logs -f meet-bot-local
