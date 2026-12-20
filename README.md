# EcoScan: smart plant-care assistant

![EcoScan scan history](docs/images/scan_history.jpg)

EcoScan helps you look after your plants. Photograph a plant and Google Gemini checks its health. It combines live soil moisture from a Bluetooth sensor with today's weather to tell you whether to water. You can set reminders in plain language ("water the plant at 7 pm") and get them on WhatsApp.

**Special mention, Helios, National Public School Koramangala (2025).**

▶️ **[Watch the demo video](media/ecoscan_demo.mp4)**

> Built July 2025, improved until early 2026. Published to GitHub in December 2026.

## Features

| Feature | How it works |
|---|---|
| **Plant check** | Upload a photo or capture one from the webcam. Gemini identifies the plant and diagnoses its health, using the live moisture and weather readings |
| **Bill and product check** | The same image analysis for a shop bill or a product label |
| **Soil moisture** | An ESP32 with a moisture sensor sends readings over Bluetooth LE; the backend reads them with `bleak` |
| **Weather** | Temperature, humidity and wind from OpenWeather, plus a daily care tip |
| **EcoChat** | Chat with a plant assistant; it understands reminder requests |
| **Reminders** | Natural-language times are parsed with `dateparser`, scheduled with APScheduler and sent to WhatsApp through Twilio |
| **History** | Every scan is saved and can be reviewed |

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
| `firmware/` | ESP32 Bluetooth LE moisture sensor, and a serial version (`moisture_sensor.py`) |
| `media/` | Demo video |

## Setup

1. `cd backend && pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and add your own Gemini, OpenWeather and Twilio keys.
3. `python main.py`
4. In another terminal: `cd frontend && npm install && npm start`
5. Flash `firmware/esp_bleutooth_moisture/esp_bleutooth_moisture.ino` to an ESP32 with an analog soil-moisture sensor.

## Author

**Anvay Varshney** ([@Anvay2011](https://github.com/Anvay2011))

## Licence

[MIT](LICENSE) © 2025 Anvay Varshney
