from fastapi import FastAPI, UploadFile, File, Form, Request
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
import serial
import serial.tools.list_ports
import logging

app = FastAPI()

# CORS setup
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

# Logging
logging.basicConfig(level=logging.INFO)
class RequestLoggerMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        logging.info(f"🔄 {request.method} {request.url.path}")
        response = await call_next(request)
        return response
app.add_middleware(RequestLoggerMiddleware)

# Gemini config
ai.configure(api_key="YOUR_GEMINI_API_KEY")
model = ai.GenerativeModel("gemini-2.5-pro")

soil_moisture = 1500  # mock

# Serial port reader
def find_serial_port():
    ports = serial.tools.list_ports.comports()
    for port in ports:
        if "USB" in port.description or "Serial" in port.description:
            return port.device
    return None

def read_serial_loop():
    global soil_moisture
    port = find_serial_port()
    if not port:
        print("⚠️ No serial device found. Using mock data.")
        return
    try:
        ser = serial.Serial(port, 115200)
        print(f"✅ Serial connected: {port}")
        while True:
            if ser.in_waiting > 0:
                line = ser.readline().decode('utf-8').strip()
                print(f"Serial Received: {line}")
                try:
                    soil_moisture = int(line)
                except ValueError:
                    print("Invalid value received from serial.")
    except serial.SerialException as e:
        print(f"Serial error: {e}")

threading.Thread(target=read_serial_loop, daemon=True).start()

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

# Plant output clean (multi-line)
def clean_gemini_response(raw):
    raw = raw.strip()
    formatted = re.sub(r'\*{1,2}\s*([^\*\n]+?):\s*\*{1,2}', r'\n\1:', raw)
    formatted = re.sub(r'\*+', '', formatted)
    formatted = re.sub(r'[ \t]+', ' ', formatted)
    formatted = re.sub(r'\n+', '\n', formatted)
    return formatted.strip()

def clean_gemini_response_html(raw):
    return clean_gemini_response(raw).replace('\n', '<br>')

# Short output clean for bill/product/chat
def clean_response(text):
    text = re.sub(r'[#*\-`]', '', text)
    text = text.replace('\n\n', '\n').strip()
    lines = text.splitlines()
    cleaned = [line.strip() for line in lines if line.strip()]
    return '\n'.join(cleaned[:6])  # limit to 6 lines

# Webcam image capture handler (plant only)
@app.post("/capture/")
async def analyze_webcam(request: Request):
    data = await request.json()
    base64_image = data.get("image")
    feature = data.get("feature", "").strip()

    if not base64_image:
        return {"result": "No image received."}

    image_data = base64.b64decode(base64_image.split(",")[1])
    image = Image.open(io.BytesIO(image_data))

    if feature == "plant":
        lat, lon = 12.9716, 77.5946
        api_key = "YOUR_OPENWEATHER_API_KEY"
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


# File upload analyzer for all features
@app.post("/analyze/")
async def analyze_image(feature: str = Form(...), file: UploadFile = File(...)):
    contents = await file.read()
    image = Image.open(io.BytesIO(contents))

    if feature == "plant":
        lat, lon = 12.9716, 77.5946
        api_key = "YOUR_OPENWEATHER_API_KEY"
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

# Weather widget unchanged
@app.get("/weather/")
def get_weather_data():
    lat, lon = 12.9716, 77.5946
    api_key = "YOUR_OPENWEATHER_API_KEY"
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

    if moisture > 3000 and "clear" in desc:
        recommendation = "💧 Water your plant now"
    else:
        recommendation = "✅ No watering needed today"

    return {
        "description": desc,
        "icon": icon,
        "temperature": temp,
        "moisture": moisture,
        "recommendation": recommendation
    }

# Chat unchanged, uses short clean
@app.post("/chat/")
async def chat(request: Request):
    data = await request.json()
    message = data.get("message", "").strip()

    if not message:
        return {"result": "Please ask a valid question."}

    prompt = (
        "You are a sustainability chatbot. Answer briefly and clearly.\n"
        "Use max 4 short bullet points. Max 10 words each.\n"
        "Avoid intros and conclusions.\n"
        f"Question: {message}"
    )

    response = model.generate_content(prompt)
    reply = clean_response(response.text)

    return {"result": reply}
