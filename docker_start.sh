#!/bin/bash
set -e

echo "==========================================="
echo "  Acumeet Docker Bot - Starting Services"
echo "==========================================="

# --- 1. Start Xvfb (Virtual Display) ---
export DISPLAY=:99
echo "[1/3] Starting Xvfb on display $DISPLAY..."
Xvfb $DISPLAY -screen 0 1280x720x24 -ac -nolisten tcp &
sleep 3
echo "  ✓ Xvfb is running."

# --- 2. Start PulseAudio (Virtual Audio) ---
echo "[2/3] Starting PulseAudio..."
export PULSE_SERVER=/tmp/pulse-socket

# Clean up stale files
rm -f /tmp/pulse-socket /tmp/pulse-*.pid 2>/dev/null || true
rm -rf ~/.config/pulse ~/.pulse ~/.pulse-cookie 2>/dev/null || true

mkdir -p ~/.config/pulse
cat > ~/.config/pulse/default.pa << 'EOF'
.fail
load-module module-native-protocol-unix auth-anonymous=1 socket=/tmp/pulse-socket
load-module module-null-sink sink_name=VirtualSink sink_properties=device.description="Virtual_Audio_Sink"
load-module module-remap-source master=VirtualSink.monitor source_name=VirtualSource source_properties=device.description="Virtual_Audio_Source"
set-default-sink VirtualSink
set-default-source VirtualSource
.nofail
EOF

pulseaudio -D --exit-idle-time=-1 --system=false --file=~/.config/pulse/default.pa
sleep 3

# Verify audio
TIMEOUT=30
COUNTER=0
until pactl --server="$PULSE_SERVER" info &>/dev/null; do
    sleep 1
    COUNTER=$((COUNTER + 1))
    if [ $COUNTER -ge $TIMEOUT ]; then
        echo "  ✗ PulseAudio failed to start!" >&2
        exit 1
    fi
done
echo "  ✓ PulseAudio is running."

export PULSE_SOURCE=VirtualSource
export PULSE_SINK=VirtualSink

# --- 3. Start FastAPI Server ---
echo "[3/3] Starting FastAPI server on port 8000..."
echo "==========================================="
echo "  🚀 Swagger UI: http://localhost:8000/docs"
echo "==========================================="

exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
