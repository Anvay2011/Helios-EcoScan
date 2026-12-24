# EcoScan: smart plant-care assistant

[![Tests](https://github.com/Anvay2011/Helios-EcoScan/actions/workflows/tests.yml/badge.svg)](https://github.com/Anvay2011/Helios-EcoScan/actions/workflows/tests.yml)

![EcoScan scan history](docs/images/scan_history.jpg)

EcoScan helps you look after your plants. Photograph a plant and Google Gemini checks its health. It combines live soil moisture from a Bluetooth sensor with today's weather to tell you whether to water. You can set reminders in plain language ("water the plant at 7 pm") and get them on WhatsApp.

**Special mention, Helios, National Public School Koramangala (2025).**

▶️ **[Watch the demo video](https://youtu.be/BdKZwno7p0A)** ([file](media/ecoscan_demo.mp4))

> Built July 2025, improved until early 2026. Published to GitHub in December 2026.

## Features

| Feature | How it works |
|---|---|
| **Plant check** | Upload a photo or capture one from the webcam. Gemini identifies the plant and diagnoses its health, using the live moisture and weather readings |
| **Bill and product check** | The same image analysis for a shop bill or a product label |
| **Soil moisture** | An ESP32 with a moisture sensor sends readings over Bluetooth LE; the backend reads them with `bleak`. Without a sensor, the app says so |
| **Weather** | Temperature, humidity and wind from OpenWeather, plus a daily care tip |
| **EcoChat** | Chat with a plant assistant; it understands reminder requests |
| **Reminders** | Times such as "at 7 pm", "in 2 hours" or "tomorrow morning" are scheduled with APScheduler and sent to WhatsApp through Twilio |
| **History** | Every scan is saved in the browser and can be reviewed |

<p align="center"><img src="docs/images/ecochat.jpg" width="70%" alt="EcoChat setting a reminder"></p>

## Architecture

```
ESP32 + moisture sensor ─► Bluetooth LE ─┐
OpenWeather API ─────────────────────────┤
Google Gemini ◄──────────────────────────┼─► FastAPI backend ◄──► React frontend
Twilio WhatsApp ◄── reminders ───────────┘
```

Endpoints and data flow: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## What's in this repo

| Folder | Contents |
|---|---|
| `backend/` | FastAPI server (`main.py`) |
| `frontend/` | React app |
| `firmware/` | ESP32 Bluetooth LE moisture sensor |
| `archive/` | The first version, for Windows: moisture over a USB cable, a webcam and a desktop window |
| `media/` | Demo video |

## Setup

1. `cd backend && pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and add your own keys. Photo checks and chat need Gemini, and weather needs OpenWeather. Twilio (WhatsApp) and the moisture sensor are optional.
3. `python main.py`, then open http://localhost:8000/docs to see the API
4. In another terminal: `cd frontend && npm install && npm start` (Node 22.12 or newer)
5. Flash `firmware/esp_bluetooth_moisture/esp_bluetooth_moisture.ino` to an ESP32 with an analog soil-moisture sensor on pin 13. Use the ESP32 board package **3.x**: version 4.0 removed the `BLEDevice.h` library this sketch uses. Then put the board's Bluetooth address in `ESP32_MAC_ADDRESS`.

Tests: `python -m unittest` in `backend/`, `npm test` in `frontend/`.

## Limits

- Reminders are kept in memory, so restarting the backend clears them.
- The watering thresholds were set by hand for our sensor and are not calibrated. Check which way yours reads: some sensors give a lower number for wetter soil.
- The backend has no login. Run it on your own computer, not on a public server.

## Author

**Anvay Varshney** ([@Anvay2011](https://github.com/Anvay2011))

## Licence

[MIT](LICENSE) © 2025 Anvay Varshney
