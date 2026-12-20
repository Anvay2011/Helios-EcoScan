# Architecture

## Backend (FastAPI, `backend/main.py`)

| Endpoint | Job |
|---|---|
| `POST /capture/` | Analyse a webcam frame (base64) with Gemini |
| `POST /analyze/` | Analyse an uploaded image: plant, bill or product |
| `GET /weather/` | Live weather from OpenWeather |
| `POST /chat/` | EcoChat; detects reminder requests |
| `POST /set-reminder` | Parse a natural-language time and schedule a WhatsApp message |
| `GET /get-reminders` | List reminders |
| `GET /get-daily-tip` | Weather-based care tip |

## Plant check prompt

The image is sent to Gemini together with the current soil moisture, temperature, humidity and wind speed. The answer covers the plant's name, watering frequency, soil type and tips.

## Moisture sensor

- ESP32 reads an analog soil-moisture sensor and sends the raw value once a second as a Bluetooth LE notification.
- The backend connects with `bleak` in a background thread and keeps the latest value.
- `firmware/moisture_sensor.py` is the earlier USB-serial version.

## Reminders

`dateparser` turns phrases such as "in 2 hours" or "tomorrow morning" into a time. APScheduler fires a job at that time, and Twilio sends the WhatsApp message.

## Keys

All keys come from `backend/.env` (see `.env.example`). Nothing secret is stored in the code.
