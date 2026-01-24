from fastapi import FastAPI, UploadFile, File, Form, Request
import uvicorn
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from PIL import Image
import google.generativeai as ai
import io
import re
import base64
import requests
import threading
import asyncio
from bleak import BleakClient
import logging
import dateparser
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from datetime import datetime, timedelta
import json
import uuid
from typing import List, Dict, Optional
from twilio.rest import Client
from pydantic import BaseModel
import os
from dotenv import load_dotenv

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

# CORS s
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
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "YOUR_TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "YOUR_TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
WHATSAPP_TO_NUMBER = os.getenv("WHATSAPP_TO_NUMBER", "whatsapp:+91XXXXXXXXXX")

# Initialize Twilio client
twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

def send_whatsapp_reminder(reminder_id: str, message: str, phone_number: str):
    """Send WhatsApp reminder using Twilio and remove from database"""
    try:
        # Send WhatsApp message immediately using Twilio
        twilio_client.messages.create(
            body=f"Reminder: {message}",
            from_=TWILIO_WHATSAPP_FROM,
            to=WHATSAPP_TO_NUMBER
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

# Gemini config
# Gemini config
ai.configure(api_key=os.getenv("GEMINI_API_KEY", "YOUR_GEMINI_API_KEY"))
model = ai.GenerativeModel("gemini-2.5-flash-lite")
# BLE soil moisture set
esp32_mac = "68:25:DD:32:09:B6"  # Replace with your ESP32 MAC
characteristic_uuid = "beb5483e-36e1-4688-b7f5-ea07361b26a8"
soil_moisture = 1500  # default mock value

def notification_handler(sender, data):
    global soil_moisture
    try:
        decoded = data.decode().strip()
        print(f"🔵 BLE Received: {decoded}")
        soil_moisture = int(decoded)
    except Exception as e:
        print(f"❌ BLE data error: {e}")

async def connect_ble():
    try:
        async with BleakClient(esp32_mac) as client:
            print(f"✅ Connected to ESP32 ({esp32_mac})")
            await client.start_notify(characteristic_uuid, notification_handler)
            while True:
                await asyncio.sleep(1)
    except Exception as e:
        print(f"⚠️ BLE connection error: {e}")

def start_ble_loop():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(connect_ble())

threading.Thread(target=start_ble_loop, daemon=True).start()

# Weather API fetch
def get_weather_by_coordinates(api_key, lat, lon):
    base_url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "lat": lat,
        "lon": lon,
        "appid": api_key,
        "units": "metric"
    }
    try:
        response = requests.get(base_url, params=params)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Weather API error: {e}")
    return None

# Plant prompt
def create_plant_prompt(moisture, temp, humidity, wind):
    return (
       f"Tell me the scientific and common name of this plant. "
        f"Then, based on these conditions: "
        f"Weather stats (Temperature, Humidity, Wind Speed(m/s)): {[temp,humidity,wind]}, "
        f"Soil Moisture (0-4095): {moisture}, "
        f"Suggest the following:\n"
        f"1) How frequently and how much to water the plant.\n"
        f"2) Recommended soil type.\n"
        f"3) Extra care tips.\n"
        f"4) If there is any disease.\n"
        f"Respond in this format and keep it conscise:\n"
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

def clean_gemini_response_html(raw):
    return clean_gemini_response(raw).replace('\n', '<br>')

def clean_response(text):
    text = re.sub(r'[#*\-`]', '', text)
    text = text.replace('\n\n', '\n').strip()
    lines = text.splitlines()
    cleaned = [line.strip() for line in lines if line.strip()]
    return '\n'.join(cleaned[:6])

# Webcam image handler
@app.post("/capture/")
def analyze_webcam(data: WebcamRequest):
    base64_image = data.image
    feature = data.feature.strip()

    if not base64_image:
        return {"result": "No image received."}

    image_data = base64.b64decode(base64_image.split(",")[1])
    image = Image.open(io.BytesIO(image_data))

    if feature == "plant":
        lat, lon = 12.9716, 77.5946
        api_key = os.getenv("OPENWEATHER_API_KEY", "YOUR_OPENWEATHER_API_KEY")
        weather = get_weather_by_coordinates(api_key, lat, lon)
        if not weather:
            return {"result": "Weather unavailable. Try again."}

        temp = weather["main"]["temp"]
        humidity = weather["main"]["humidity"]
        wind = weather["wind"]["speed"]
        moisture = soil_moisture

        prompt = create_plant_prompt(moisture, temp, humidity, wind)
        response = model.generate_content([image, prompt])
        cleaned = clean_gemini_response_html(response.text)
        return {"result": cleaned}

    elif feature == "bill":
        prompt = (
            "Give me 3-5 short bullet points of sustainability of the products in the bill. "
            "Max 20 words per point. No intro."
        )
    elif feature == "product":
        prompt = (
            "Give me exactly 3 points:\n"
            "1. Sustainable? (Yes/No) (explain in 15 words)\n"
            "2. Better Alternative (max 20 words)\n"
        )
    else:
        return {"result": "Invalid feature selected."}

    response = model.generate_content([image, prompt])
    reply = clean_response(response.text)
    return {"result": reply}

# File upload analyzer
@app.post("/analyze/")
async def analyze_image(feature: str = Form(...), file: UploadFile = File(...)):
    contents = await file.read()
    image = Image.open(io.BytesIO(contents))

    if feature == "plant":
        lat, lon = 12.9716, 77.5946
        api_key = os.getenv("OPENWEATHER_API_KEY", "YOUR_OPENWEATHER_API_KEY")
        
        # Run synchronous blocking weather fetch in a thread
        weather = await asyncio.to_thread(get_weather_by_coordinates, api_key, lat, lon)
        if not weather:
            return {"result": "Weather unavailable. Try again."}

        temp = weather["main"]["temp"]
        humidity = weather["main"]["humidity"]
        wind = weather["wind"]["speed"]
        moisture = soil_moisture

        prompt = create_plant_prompt(moisture, temp, humidity, wind)
        # Run blocking model generation in a thread
        response = await asyncio.to_thread(model.generate_content, [image, prompt])
        cleaned = clean_gemini_response_html(response.text)
        return {"result": cleaned}

    elif feature == "bill":
        prompt = (
            "Give me 3-5 short bullet points of sustainability of the products in the bill. "
            "Max 20 words per point. No intro."
        )
    elif feature == "product":
        prompt = (
            "Give me exactly 3 points:\n"
            "1. Sustainable? (Yes/No) (explain in 15 words)\n"
            "2. Better Alternative (max 20 words)\n"
        )
    else:
        return {"result": "Invalid feature selected."}

    # Run blocking model generation in a thread
    response = await asyncio.to_thread(model.generate_content, [image, prompt])
    reply = clean_response(response.text)
    return {"result": reply}

# Weather widget
@app.get("/weather/")
def get_weather_data():
    lat, lon = 12.9716, 77.5946
    api_key = os.getenv("OPENWEATHER_API_KEY", "YOUR_OPENWEATHER_API_KEY")
    weather = get_weather_by_coordinates(api_key, lat, lon)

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
    if moisture >= 4000:  # Near maximum capacity - overwatered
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

# Sustainability chat
@app.post("/chat/")
def chat(data: ChatRequest):
    message = data.message.strip()

    if not message:
        return {"result": "Please ask a valid question."}

    # Check if message contains watering intent or reminder request
    text_lower = message.lower()
    watering_intent = bool(re.search(r"\bwater(ing)?\b.*\bplant(s)?\b|\bplant(s)?\b.*\bwater(ing)?\b", text_lower))
    reminder_keywords = ["remind me", "reminder", "remind", "set reminder", "schedule"]
    if watering_intent or any(keyword in text_lower for keyword in reminder_keywords):
        # Extract time and create reminder
        parsed_time = dateparser.parse(message)
        
        if not parsed_time:
            # Try to extract time manually with regex
            time_patterns = [
                r'(\d{1,2}):(\d{2})\s*(am|pm)?',
                r'at\s+(\d{1,2}):(\d{2})\s*(am|pm)?',
                r'(\d{1,2})\s*(am|pm)',
                r'in\s+(\d+)\s+hours?',
                r'in\s+(\d+)\s+minutes?'
            ]
            
            parsed_time = None
            for pattern in time_patterns:
                match = re.search(pattern, message, re.IGNORECASE)
                if match:
                    now = datetime.now()
                    if 'in' in pattern:
                        if 'hours' in message.lower():
                            hours = int(match.group(1))
                            parsed_time = now + timedelta(hours=hours)
                        elif 'minutes' in message.lower():
                            minutes = int(match.group(1))
                            parsed_time = now + timedelta(minutes=minutes)
                    else:
                        hour = int(match.group(1))
                        minute = int(match.group(2)) if len(match.groups()) > 1 and match.group(2) else 0
                        
                        if len(match.groups()) > 2 and match.group(3):
                            ampm = match.group(3).lower()
                            if ampm == 'pm' and hour != 12:
                                hour += 12
                            elif ampm == 'am' and hour == 12:
                                hour = 0
                        
                        parsed_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                        if parsed_time <= now:
                            parsed_time += timedelta(days=1)
                    break
        
        if parsed_time:
            # Create reminder
            reminder_id = str(uuid.uuid4())
            reminder = {
                "id": reminder_id,
                "message": message,
                "scheduled_time": parsed_time.isoformat(),
                "created_at": datetime.now().isoformat()
            }
            
            with reminders_lock:
                reminders_db.append(reminder)
            
            # Schedule WhatsApp notification
            scheduler.add_job(
                send_whatsapp_reminder,
                DateTrigger(run_date=parsed_time),
                args=[reminder_id, message, WHATSAPP_TO_NUMBER],
                id=reminder_id
            )
            
            return {
                "result": f"Got it! I will water the plants at {parsed_time.strftime('%I:%M %p')}.",
                "scheduled": True,
                "reminder": {
                    "id": reminder_id,
                    "scheduled_time": parsed_time.isoformat(),
                    "formatted_time": parsed_time.strftime('%I:%M %p')
                }
            }
        else:
            return {"result": "I couldn't understand the time. Please try formats like '7:30 PM', 'in 2 hours', or 'tomorrow morning'.", "scheduled": False}

    # Regular sustainability chat
    prompt = (
        "You are a sustainability chatbot. Answer briefly and clearly.\n"
        "Use max 4 short bullet points. Max 10 words each.\n"
        "Avoid intros and conclusions.\n"
        f"Question: {message}"
    )

    response = model.generate_content(prompt)
    reply = clean_response(response.text)

    return {"result": reply, "scheduled": False}

# Reminder system endpoints
@app.post("/set-reminder")
def set_reminder(data: ReminderRequest):
    message = data.message.strip()
    
    if not message:
        return {"error": "Message is required"}
    
    # Extract time using dateparser
    parsed_time = dateparser.parse(message)
    
    if not parsed_time:
        # Try to extract time manually with regex
        time_patterns = [
            r'(\d{1,2}):(\d{2})\s*(am|pm)?',
            r'at\s+(\d{1,2}):(\d{2})\s*(am|pm)?',
            r'(\d{1,2})\s*(am|pm)',
            r'in\s+(\d+)\s+hours?',
            r'in\s+(\d+)\s+minutes?'
        ]
        
        parsed_time = None
        for pattern in time_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                now = datetime.now()
                if 'in' in pattern:
                    # Handle "in X hours/minutes"
                    if 'hours' in message.lower():
                        hours = int(match.group(1))
                        parsed_time = now + timedelta(hours=hours)
                    elif 'minutes' in message.lower():
                        minutes = int(match.group(1))
                        parsed_time = now + timedelta(minutes=minutes)
                else:
                    # Handle time formats
                    hour = int(match.group(1))
                    minute = int(match.group(2)) if len(match.groups()) > 1 and match.group(2) else 0
                    
                    if len(match.groups()) > 2 and match.group(3):
                        ampm = match.group(3).lower()
                        if ampm == 'pm' and hour != 12:
                            hour += 12
                        elif ampm == 'am' and hour == 12:
                            hour = 0
                    
                    parsed_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                    if parsed_time <= now:
                        parsed_time += timedelta(days=1)
                break
    
    if not parsed_time:
        return {"error": "Could not parse time from message"}
    
    # Create reminder
    reminder_id = str(uuid.uuid4())
    reminder = {
        "id": reminder_id,
        "message": message,
        "scheduled_time": parsed_time.isoformat(),
        "created_at": datetime.now().isoformat()
    }
    
    with reminders_lock:
        reminders_db.append(reminder)
    
    # Schedule WhatsApp notification
    scheduler.add_job(
        send_whatsapp_reminder,
        DateTrigger(run_date=parsed_time),
        args=[reminder_id, message, WHATSAPP_TO_NUMBER],
        id=reminder_id
    )
    
    return {
        "success": True,
        "reminder_id": reminder_id,
        "scheduled_time": parsed_time.isoformat(),
        "message": f"Got it! I'll remind you at {parsed_time.strftime('%I:%M %p')}."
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
                    "formatted_time": scheduled_time.strftime("%I:%M %p"),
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
    if soil_moisture >= 4000:
        tips.append("⚠️ **Overwatered soil detected!** Stop watering and improve drainage")
        tips.append("🌱 Consider repotting with better drainage or reducing watering schedule")
    elif soil_moisture > 3000:
        tips.append("💧 **Soil is well-moistened** - no immediate watering needed")
        tips.append("🌿 Monitor soil moisture before next watering")
    elif soil_moisture < 1000:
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
        if soil_moisture < 2000:  # Only suggest more water if soil isn't already wet
            tips.append(f"🌡️ **Hot day ({temp}°C)!** Consider extra watering due to heat")
        tips.append("🌿 Consider misting plants to increase humidity")
    elif temp < 15:
        if soil_moisture > 2000:  # Only suggest less water if soil is already moist
            tips.append(f"❄️ **Cool day ({temp}°C)!** Reduce watering frequency")
        tips.append("🏠 Bring sensitive plants indoors")
    
    # Humidity-based tips (considering soil moisture)
    if humidity > 70:
        if soil_moisture > 2500:  # High humidity + wet soil = overwatering risk
            tips.append(f"💧 **High humidity ({humidity}%)!** Avoid overwatering - soil is already moist")
        tips.append("🌬️ Ensure good air circulation around plants")
    elif humidity < 30:
        if soil_moisture < 1500:  # Low humidity + dry soil = urgent watering needed
            tips.append(f"🏜️ **Low humidity ({humidity}%)!** Plants need extra water immediately")
        tips.append("🌱 Consider using a humidity tray")
    
    return tips[0] if tips else "🌿 **General tip:** Check soil moisture before watering"

@app.get("/get-daily-tip")
def get_daily_tip():
    """Get weather-based daily plant care tip"""
    lat, lon = 12.9716, 77.5946
    api_key = os.getenv("OPENWEATHER_API_KEY", "YOUR_OPENWEATHER_API_KEY")
    weather = get_weather_by_coordinates(api_key, lat, lon)
    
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
