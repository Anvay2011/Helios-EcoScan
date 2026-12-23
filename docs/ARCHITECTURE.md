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
| `DELETE /delete-reminder/{id}` | Cancel a reminder |
| `GET /get-daily-tip` | Weather-based care tip |

## Plant check prompt

The image is sent to Gemini together with the current soil moisture, temperature, humidity and wind speed. The answer covers the plant's name, watering frequency, soil type and tips.

## Moisture sensor

- ESP32 reads an analog soil-moisture sensor and sends the raw value once a second as a Bluetooth LE notification.
- The backend connects with `bleak` in a background thread and keeps the latest value. It reconnects if the link drops, and shows no reading while disconnected.
- When the link drops, the ESP32 starts advertising again so the backend can find it.
- `archive/ecoscan_v1_serial.py` is the first version, which read the sensor over a USB cable on Windows.

## Reminders

`backend/reminder_time.py` turns phrases such as "at 7 pm", "in 2 hours" or "tomorrow morning" into a time, with `dateparser` for plain dates. It also tells a reminder ("water the plant at 7 pm") from a question ("how often should I water it?"). APScheduler fires a job at that time, and Twilio sends the WhatsApp message.

## Keys

All keys come from `backend/.env` (see `.env.example`). Nothing secret is stored in the code.
