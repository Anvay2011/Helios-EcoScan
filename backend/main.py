from fastapi import FastAPI, UploadFile, File, Form, Request
import uvicorn
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware
from PIL import Image
from google import genai
import io
import re
import base64
import requests
import threading
import asyncio
from bleak import BleakClient
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from datetime import datetime
import uuid
from typing import List, Dict, Optional
from twilio.rest import Client
from pydantic import BaseModel
import os
from dotenv import load_dotenv

from reminder_time import parse_reminder_time, wants_reminder

load_dotenv()

app = FastAPI()

# Pydantic Models
class WebcamRequest(BaseModel):
    image: str
    feature: str = "plant"

class ChatRequest(BaseModel):
    message: str

class ReminderRequest(BaseModel):
    message: str

# CORS
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000"
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Reminder system setup
reminders_db: List[Dict] = []
reminders_lock = threading.Lock()
scheduler = BackgroundScheduler()
scheduler.start()

# Twilio WhatsApp configuration
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
WHATSAPP_TO_NUMBER = os.getenv("WHATSAPP_TO_NUMBER", "")

# WhatsApp is optional. Without these settings, reminders only show in the app.
WHATSAPP_READY = bool(TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and WHATSAPP_TO_NUMBER)
twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN) if WHATSAPP_READY else None

def send_whatsapp_reminder(reminder_id: str, message: str, phone_number: str):
    """Send WhatsApp reminder using Twilio and remove from database"""
    if twilio_client is None:
        print(f"⏰ Reminder due (WhatsApp not set up): {message}")
        return
    try:
        # Send WhatsApp message immediately using Twilio
        twilio_client.messages.create(
            body=f"Reminder: {message}",
            from_=TWILIO_WHATSAPP_FROM,
            to=phone_number
        )
        print(f"✅ WhatsApp reminder sent: {message}")
        
        # Remove reminder from database after sending
        global reminders_db
        with reminders_lock:
            initial_count = len(reminders_db)
            reminders_db = [r for r in reminders_db if r["id"] != reminder_id]
            final_count = len(reminders_db)
        print(f"✅ Reminder {reminder_id} removed from database (count: {initial_count} -> {final_count})")
        
        # The job is already completed, so no need to remove from scheduler
        print(f"✅ Reminder job {reminder_id} completed successfully")
        
    except Exception as e:
        print(f"❌ WhatsApp reminder failed: {e}")
        # Keep reminder in database if sending failed

# Logging
logging.basicConfig(level=logging.INFO)
class RequestLoggerMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        logging.info(f"🔄 {request.method} {request.url.path}")
        response = await call_next(request)
        return response
app.add_middleware(RequestLoggerMiddleware)

# Gemini config. The app starts without a key; image checks and chat then
# answer with NO_GEMINI instead of crashing.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
NO_GEMINI = "Gemini is not set up. Add GEMINI_API_KEY to backend/.env and restart."

# Where the plants are. Bengaluru by default.
LATITUDE = float(os.getenv("LATITUDE", "12.9716"))
LONGITUDE = float(os.getenv("LONGITUDE", "77.5946"))

# BLE soil moisture sensor
ESP32_MAC = os.getenv("ESP32_MAC_ADDRESS", "")
CHARACTERISTIC_UUID = "beb5483e-36e1-4688-b7f5-ea07361b26a8"  # same as the firmware
BLE_RETRY_S = 15
soil_moisture: Optional[int] = None  # None until the sensor sends a reading

def notification_handler(sender, data):
    global soil_moisture
    try:
        decoded = data.decode().strip()
        print(f"🔵 BLE Received: {decoded}")
        soil_moisture = int(decoded)
    except Exception as e:
        print(f"❌ BLE data error: {e}")

async def connect_ble():
    """Stay connected to the sensor, and reconnect if it drops."""
    global soil_moisture
    while True:
        try:
            async with BleakClient(ESP32_MAC) as sensor:
                print(f"✅ Connected to ESP32 ({ESP32_MAC})")
                await sensor.start_notify(CHARACTERISTIC_UUID, notification_handler)
                while sensor.is_connected:
                    await asyncio.sleep(1)
                print("⚠️ Soil sensor disconnected")
        except Exception as e:
            print(f"⚠️ Soil sensor not reachable, retrying in {BLE_RETRY_S} s ({e})")
        soil_moisture = None  # an old reading is worse than none
        await asyncio.sleep(BLE_RETRY_S)

def start_ble_loop():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(connect_ble())
    except Exception as e:
        print(f"⚠️ BLE Subsystem ignored: {e}")

if ESP32_MAC:
    threading.Thread(target=start_ble_loop, daemon=True).start()
else:
    print("ℹ️ No ESP32_MAC_ADDRESS set: running without a soil sensor")

# Weather API fetch
def get_weather_by_coordinates(api_key, lat, lon):
    if not api_key:
        return None
    base_url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "lat": lat,
        "lon": lon,
        "appid": api_key,
        "units": "metric"
    }
    try:
        response = requests.get(base_url, params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        # Not the exception itself: its text contains the API key.
        print(f"Weather API error: {type(e).__name__}")
    return None

# Plant prompt
def create_plant_prompt(moisture, weather):
    if weather:
        main = weather["main"]
        conditions = (
            f"Temperature {main['temp']} °C, humidity {main['humidity']}%, "
            f"wind speed {weather['wind']['speed']} m/s. "
        )
    else:
        conditions = "Weather: not available. "
    if moisture is None:
        conditions += "Soil moisture: no sensor connected. "
    else:
        conditions += f"Soil moisture (0-4095): {moisture}. "
    return (
       f"Tell me the scientific and common name of this plant. "
        f"Then, based on these conditions: "
        f"{conditions}"
        f"Do not guess any reading that is not available. "
        f"Suggest the following:\n"
        f"1) How frequently and how much to water the plant.\n"
        f"2) Recommended soil type.\n"
        f"3) Extra care tips.\n"
        f"4) If there is any disease.\n"
        f"Respond in this format and keep it concise:\n"
        f"* **Name:** Common Name (Scientifically Known as)\n"
        f"* **Soil Moisture:**\n* **Temperature:**\n* **Humidity:**\n* **Wind Speed:**\n"
        f"* **Frequency of Watering:**\n* **Soil Type:**\n* **Tips:**\n* **Disease:**"
    )

# Plant output clean
def clean_gemini_response(raw):
    raw = raw.strip()
    formatted = re.sub(r'\*{1,2}\s*([^\*\n]+?):\s*\*{1,2}', r'\n\1:', raw)
    formatted = re.sub(r'\*+', '', formatted)
    formatted = re.sub(r'[ \t]+', ' ', formatted)
    formatted = re.sub(r'\n+', '\n', formatted)
    return formatted.strip()

def clean_response(text):
    text = re.sub(r'[#*\-`]', '', text)
    text = text.replace('\n\n', '\n').strip()
    lines = text.splitlines()
    cleaned = [line.strip() for line in lines if line.strip()]
    return '\n'.join(cleaned[:6])

def build_prompt(feature: str) -> Optional[str]:
    """The Gemini prompt for one kind of photo, or None if it is unknown."""
    if feature == "plant":
        weather = get_weather_by_coordinates(
            os.getenv("OPENWEATHER_API_KEY", ""), LATITUDE, LONGITUDE)
        return create_plant_prompt(soil_moisture, weather)
    if feature == "bill":
        return (
            "Give me 3-5 short bullet points of sustainability of the products in the bill. "
            "Max 20 words per point. No intro."
        )
    if feature == "product":
        return (
            "Give me exactly 3 points:\n"
            "1. Sustainable? (Yes/No) (explain in 15 words)\n"
            "2. Better Alternative (max 20 words)\n"
        )
    return None


def ask_gemini(contents) -> Optional[str]:
    """Gemini's answer, or None if the request failed."""
    try:
        return client.models.generate_content(model=MODEL_ID, contents=contents).text or ""
    except Exception as e:
        logging.error("Gemini request failed: %s", e)
        return None


def analyse(image_bytes: bytes, feature: str) -> dict:
    if client is None:
        return {"result": NO_GEMINI}
    try:
        image = Image.open(io.BytesIO(image_bytes))
        image.load()
    except Exception:
        return {"result": "That file is not an image I can read."}

    prompt = build_prompt(feature)
    if prompt is None:
        return {"result": "Invalid feature selected."}

    answer = ask_gemini([image, prompt])
    if answer is None:
        return {"result": "Gemini could not answer. Try again in a minute."}
    if feature == "plant":
        return {"result": clean_gemini_response(answer)}
    return {"result": clean_response(answer)}


# Webcam image handler
@app.post("/capture/")
def analyze_webcam(data: WebcamRequest):
    try:
        image_bytes = base64.b64decode(data.image.split(",", 1)[1])
    except (IndexError, ValueError):
        return {"result": "No image received."}
    return analyse(image_bytes, data.feature.strip())


# File upload analyzer. A plain def, so FastAPI runs the slow work in a thread.
@app.post("/analyze/")
def analyze_image(feature: str = Form(...), file: UploadFile = File(...)):
    return analyse(file.file.read(), feature.strip())


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")


# Weather widget
@app.get("/weather/")
def get_weather_data():
    api_key = os.getenv("OPENWEATHER_API_KEY", "")
    weather = get_weather_by_coordinates(api_key, LATITUDE, LONGITUDE)

    if not weather:
        return JSONResponse(content={"error": "Failed to fetch weather"}, status_code=500)

    desc = weather["weather"][0]["main"].lower()
    icon = "☀️"
    if "rain" in desc:
        icon = "🌧️"
    elif "cloud" in desc:
        icon = "☁️"
    elif "clear" in desc:
        icon = "☀️"
    elif "partly" in desc:
        icon = "🌤️"
    temp = weather["main"]["temp"]
    moisture = soil_moisture

    # Improved soil moisture logic
    if moisture is None:
        recommendation = "🔌 No soil sensor connected"
    elif moisture >= 4000:  # Near maximum capacity - overwatered
        recommendation = "⚠️ Soil is overwatered! Reduce watering frequency"
    elif moisture > 3000:  # High moisture - no watering needed
        recommendation = "✅ No watering needed - soil is moist"
    elif moisture > 2000:  # Moderate moisture - check conditions
        if "clear" in desc and temp > 25:  # Hot sunny day
            recommendation = "🌡️ Consider light watering due to heat"
        else:
            recommendation = "✅ Soil moisture is adequate"
    elif moisture > 1000:  # Low moisture - needs watering
        recommendation = "💧 Water your plant - soil is getting dry"
    else:  # Very dry soil
        recommendation = "🚨 Urgent: Water your plant now - soil is very dry"

    return {
        "description": desc,
        "icon": icon,
        "temperature": temp,
        "moisture": moisture,
        "recommendation": recommendation
    }

def format_time(when: datetime) -> str:
    """'07:00 PM' for today, '07:00 PM on Thu 08 Jan' for any other day."""
    clock = when.strftime("%I:%M %p")
    if when.date() == datetime.now().date():
        return clock
    return f"{clock} on {when.strftime('%a %d %b')}"


def reminder_reply(when: datetime) -> str:
    reply = f"Got it! I'll remind you at {format_time(when)}."
    if not WHATSAPP_READY:
        reply += " WhatsApp isn't set up, so it will only be listed under My Reminders."
    return reply


def add_reminder(message: str, when: datetime) -> dict:
    """Store a reminder and schedule its WhatsApp message."""
    reminder = {
        "id": str(uuid.uuid4()),
        "message": message,
        "scheduled_time": when.isoformat(),
        "created_at": datetime.now().isoformat()
    }
    with reminders_lock:
        reminders_db.append(reminder)
    scheduler.add_job(
        send_whatsapp_reminder,
        DateTrigger(run_date=when),
        args=[reminder["id"], message, WHATSAPP_TO_NUMBER],
        id=reminder["id"]
    )
    return reminder


# Sustainability chat
@app.post("/chat/")
def chat(data: ChatRequest):
    message = data.message.strip()

    if not message:
        return {"result": "Please ask a valid question."}

    if wants_reminder(message):
        when = parse_reminder_time(message)
        if when is None:
            return {"result": "I couldn't understand the time. Please try formats like '7:30 PM', 'in 2 hours', or 'tomorrow morning'.", "scheduled": False}
        reminder = add_reminder(message, when)
        return {
            "result": reminder_reply(when),
            "scheduled": True,
            "reminder": {
                "id": reminder["id"],
                "scheduled_time": reminder["scheduled_time"],
                "formatted_time": format_time(when)
            }
        }

    if client is None:
        return {"result": NO_GEMINI, "scheduled": False}

    # Regular sustainability chat
    prompt = (
        "You are a sustainability chatbot. Answer briefly and clearly.\n"
        "Use max 4 short bullet points. Max 10 words each.\n"
        "Avoid intros and conclusions.\n"
        f"Question: {message}"
    )

    answer = ask_gemini(prompt)
    if answer is None:
        return {"result": "Gemini could not answer. Try again in a minute.", "scheduled": False}
    return {"result": clean_response(answer), "scheduled": False}

# Reminder system endpoints
@app.post("/set-reminder")
def set_reminder(data: ReminderRequest):
    message = data.message.strip()
    
    if not message:
        return {"error": "Message is required"}
    
    when = parse_reminder_time(message)
    if when is None:
        return {"error": "Could not parse time from message"}

    reminder = add_reminder(message, when)
    return {
        "success": True,
        "reminder_id": reminder["id"],
        "scheduled_time": reminder["scheduled_time"],
        "message": reminder_reply(when)
    }

@app.get("/get-reminders")
def get_reminders():
    # Filter out past reminders
    now = datetime.now()
    active_reminders = []
    
    with reminders_lock:
        for reminder in reminders_db:
            scheduled_time = datetime.fromisoformat(reminder["scheduled_time"])
            if scheduled_time > now:
                active_reminders.append({
                    "id": reminder["id"],
                    "message": reminder["message"],
                    "scheduled_time": reminder["scheduled_time"],
                    "formatted_time": format_time(scheduled_time),
                    "created_at": reminder["created_at"]
                })
    
    return {"reminders": active_reminders}

@app.delete("/delete-reminder/{reminder_id}")
def delete_reminder(reminder_id: str):
    # Remove from scheduler
    try:
        scheduler.remove_job(reminder_id)
    except:
        pass
    
    # Remove from database
    global reminders_db
    with reminders_lock:
        reminders_db = [r for r in reminders_db if r["id"] != reminder_id]
    
    return {"success": True, "message": "Reminder deleted"}

# Weather-based daily tip system
def generate_weather_tip(weather_data):
    """Generate plant care tip based on weather conditions and soil moisture"""
    temp = weather_data["main"]["temp"]
    humidity = weather_data["main"]["humidity"]
    description = weather_data["weather"][0]["main"].lower()
    
    tips = []
    
    # Soil moisture-based tips (priority)
    moisture = soil_moisture
    if moisture is None:
        pass  # no sensor: weather tips only
    elif moisture >= 4000:
        tips.append("⚠️ **Overwatered soil detected!** Stop watering and improve drainage")
        tips.append("🌱 Consider repotting with better drainage or reducing watering schedule")
    elif moisture > 3000:
        tips.append("💧 **Soil is well-moistened** - no immediate watering needed")
        tips.append("🌿 Monitor soil moisture before next watering")
    elif moisture < 1000:
        tips.append("🚨 **Dry soil alert!** Your plants need immediate watering")
        tips.append("💦 Water thoroughly and check for wilting signs")
    
    if "clear" in description or "sunny" in description:
        tips.append("☀️ **Sunny day!** Water your plants early morning to avoid evaporation")
        tips.append("🌱 Move delicate plants to partial shade during peak sun hours")
    elif "rain" in description:
        tips.append("🌧️ **Rainy day!** Skip watering - nature's doing it for you")
        tips.append("💧 Check soil drainage to prevent root rot")
    elif "cloud" in description:
        tips.append("☁️ **Cloudy day!** Perfect for transplanting or repotting")
        tips.append("🌿 Good day for plant maintenance and pruning")
    elif "storm" in description:
        tips.append("⛈️ **Stormy weather!** Move potted plants indoors")
        tips.append("🛡️ Secure outdoor plants and check for damage after")
    
    # Temperature-based tips (considering soil moisture)
    if temp > 30:
        if moisture is not None and moisture < 2000:  # Only suggest more water if soil isn't already wet
            tips.append(f"🌡️ **Hot day ({temp}°C)!** Consider extra watering due to heat")
        tips.append("🌿 Consider misting plants to increase humidity")
    elif temp < 15:
        if moisture is not None and moisture > 2000:  # Only suggest less water if soil is already moist
            tips.append(f"❄️ **Cool day ({temp}°C)!** Reduce watering frequency")
        tips.append("🏠 Bring sensitive plants indoors")
    
    # Humidity-based tips (considering soil moisture)
    if humidity > 70:
        if moisture is not None and moisture > 2500:  # High humidity + wet soil = overwatering risk
            tips.append(f"💧 **High humidity ({humidity}%)!** Avoid overwatering - soil is already moist")
        tips.append("🌬️ Ensure good air circulation around plants")
    elif humidity < 30:
        if moisture is not None and moisture < 1500:  # Low humidity + dry soil = urgent watering needed
            tips.append(f"🏜️ **Low humidity ({humidity}%)!** Plants need extra water immediately")
        tips.append("🌱 Consider using a humidity tray")
    
    return tips[0] if tips else "🌿 **General tip:** Check soil moisture before watering"

@app.get("/get-daily-tip")
def get_daily_tip():
    """Get weather-based daily plant care tip"""
    api_key = os.getenv("OPENWEATHER_API_KEY", "")
    weather = get_weather_by_coordinates(api_key, LATITUDE, LONGITUDE)
    
    if not weather:
        return {"error": "Failed to fetch weather data"}
    
    tip = generate_weather_tip(weather)
    
    return {
        "weather": weather["weather"][0]["main"],
        "temperature": weather["main"]["temp"],
        "humidity": weather["main"]["humidity"],
        "tip": tip,
        "icon": "☀️" if "clear" in weather["weather"][0]["main"].lower() else 
                "🌧️" if "rain" in weather["weather"][0]["main"].lower() else
                "☁️" if "cloud" in weather["weather"][0]["main"].lower() else "🌤️"
    }


if __name__ == "__main__":
    # Keep this last: every route above must exist before the server starts.
    uvicorn.run(app, host="127.0.0.1", port=8000)
