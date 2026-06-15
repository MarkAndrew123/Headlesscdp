# Headless Google Meet Bot (CDP + Playwright Bypass)

This repository serves as a successful **Proof of Concept (PoC)** for a fully headless Google Meet bot that successfully bypasses Google's BotGuard detection. 

It accomplishes this by using a raw Chrome subprocess, connecting via the Chrome DevTools Protocol (CDP), and utilizing Playwright to simulate human telemetry, all running inside a headless Docker environment with virtualized X11 display and PulseAudio.

## 🚀 The Breakthrough

Standard automation frameworks (like vanilla Selenium or Playwright) are instantly caught by Google Meet's BotGuard, resulting in a 403 `EndCause = 72` error ("You can't join this video call"). This happens because:
1. Connecting through tools like `chromedriver` injects detectable variables (e.g., `navigator.webdriver=true`).
2. Headless Chrome instances often rely on detectable `--use-fake-device-for-media-stream` flags.
3. BotGuard detects 0ms machine-like keystrokes and API-driven mouse clicks.

### How this PoC beats the detection:

1. **Subprocess Launching**: We launch `google-chrome-stable` exactly like the OS would, as a raw subprocess. We pass **zero** automation flags, only `--remote-debugging-port=9222`.
2. **Post-Launch CDP Connection**: We connect Playwright to the already-running Chrome instance over the debugging port. No `chromedriver` traces are ever injected.
3. **No Fake Media Stream Flags**: We removed `--use-fake-device-for-media-stream`, which generates a detectable test pattern. Instead, we map Chrome's audio to a virtual `PulseAudio` sink created dynamically in the Docker container.
4. **Human Telemetry Simulation**: Playwright handles humanized mouse movements, hover delays, and variable keystroke delays to satisfy BotGuard's CAPTCHA/human-check algorithms.

## 📦 Architecture

- **FastAPI**: Handles incoming join requests asynchronously.
- **Docker**: Containerized with `python:3.11-slim-bookworm` (or equivalent worker images).
- **Xvfb**: Provides a virtual display (`:99`) so Chrome can render the UI without a physical monitor.
- **PulseAudio**: Creates a `VirtualSink` and `VirtualSource` so the WebRTC engine has a valid audio interface without generating fake media streams.
- **Playwright**: Controls the CDP connection and simulates human interactions.

## 🛠️ Getting Started

### 1. Build the Docker Image
You can build the image using the provided `Dockerfile`.

```bash
docker build -t meet-bot-headless .
```

### 2. Run the Container
Run the container, exposing the API port. The `docker_start.sh` entrypoint will automatically initialize Xvfb and PulseAudio before launching the FastAPI server.

```bash
docker run -p 8000:8000 meet-bot-headless
```

### 3. Test the Bot
Navigate to the interactive Swagger UI to send a join request:
`http://localhost:8000/docs`

1. Expand the `POST /api/v1/join` endpoint.
2. Click **Try it out**.
3. Provide a valid Google Meet link and a bot name.
4. Click **Execute**.

The API will queue the task in the background and spawn the Chrome subprocess.

## 📁 Key Files

- `app/bot_diagnostic.py`: The core automation script containing the subprocess launch, CDP connection, and human telemetry simulation.
- `app/main.py`: The FastAPI server that handles requests and spawns isolated background bot processes.
- `docker_start.sh`: The container entrypoint that sets up the `Xvfb` display and `PulseAudio` virtual sink/source before starting the API.
- `Dockerfile`: The container specification installing real Google Chrome, X11 utils, and audio dependencies.

## ⚠️ Important Note on Porting to Production

When adapting this PoC into an existing codebase (like a Selenium-based commercial app), ensure you **do not** attach standard `chromedriver` to the subprocess port, as this will immediately reintroduce the automation fingerprint. Keep the Playwright CDP approach, or use a highly customized stealth driver.

---
*Created as part of the Acumeet V1 architecture upgrade.*
