"""Earlier version of EcoScan: moisture over USB serial, a webcam and a Tk window.

Kept for the record. The current version is ../backend with ../frontend.
It was written for our Windows laptop: the ESP32 must be on COM3, and it stops
at once if GEMINI_API_KEY is not set. To run it:
pip install pyserial opencv-python google-genai pillow requests python-dotenv
"""

import os
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
import serial
import threading
import cv2
from google import genai
from PIL import Image
import tkinter as tk
import requests
import re


soil_moisture = 0


weather_stats = []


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

def display_weather(weather_data):
    global weather_stats
    if weather_data:
        city = weather_data.get("name", "Unknown Location")
        country = weather_data["sys"].get("country", "Unknown Country")
        desc = weather_data["weather"][0]["description"]
        temp = weather_data["main"]["temp"]
        humidity = weather_data["main"]["humidity"]
        wind_speed = weather_data["wind"]["speed"]
        weather_stats.clear()
        weather_stats.extend([temp, humidity, wind_speed])

        print(f"\nWeather in {city}, {country}:")
        print(f"  Description : {desc.capitalize()}")
        print(f"  Temperature : {temp}°C")
        print(f"  Humidity    : {humidity}%")
        print(f"  Wind Speed  : {wind_speed} m/s\n")
    else:
        weather_stats.clear()

def pretty_print_response(response_text):
    bold_start = '\033[1m'
    bold_end = '\033[0m'
    for line in response_text.splitlines():
        match = re.search(r'\*\s*\*\*(.+?)\:\*\*\s*(.*)', line)
        if match:
            header = match.group(1).strip()
            rest = match.group(2).strip()
            print(f"{bold_start}{header}:{bold_end} {rest}")
        else:
            print(line)

def read_serial_loop():
    global soil_moisture
    try:
        ser = serial.Serial('COM3', 115200) 
        print("Serial port opened.")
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


client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL_ID = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")


cam = cv2.VideoCapture(0)


display = tk.Tk()
display.geometry("500x250")
display.title("EcoScan")

label = tk.Label(
    display,
    text="Ask a question",
    wraplength=400,
    justify='left',
    font=("Century Gothic", 11),
    bg="#ffffff",
    pady=5,
    padx=5
)
label.pack(pady=10)


def process_image_thread():
    _, img = cam.read()
    if img is not None:
        label.config(text="Picture Taken. Processing...")
        cv2.imwrite("pictures.jpg", img)
        try:
            with Image.open("pictures.jpg") as img_ans:
                prompt = (
                    f"Tell me the scientific and common name of this plant. "
                    f"Then, based on these conditions: "
                    f"Weather stats (Temperature, Humidity, Wind Speed(m/s)): {weather_stats}, "
                    f"Soil Moisture (0-4095): {soil_moisture}, "
                    f"Suggest the following:\n"
                    f"1) How frequently and how much to water the plant.\n"
                    f"2) Recommended soil type.\n"
                    f"3) Extra care tips.\n"
                    f"4) If there is any disease.\n"
                    f"Respond in this format:\n"
                    f"* **Name:** Common Name (Scientifically Known as)\n"
                    f"* **Soil Moisture:**\n* **Temperature:**\n* **Humidity:**\n* **Wind Speed:**\n"
                    f"* **Frequency of Watering:**\n* **Soil Type:**\n* **Tips:**\n* **Disease:**"
                )
                response = client.models.generate_content(model=MODEL_ID, contents=[img_ans, prompt])
                print("\nGemini Response:\n")
                pretty_print_response(response.text)
                label.config(text=response.text[:500] + "..." if len(response.text) > 500 else response.text)
        except Exception as e:
            label.config(text=f"Error: {e}")


def print_text():
    print(f"Running Gemini with soil moisture: {soil_moisture}")
    threading.Thread(target=process_image_thread, daemon=True).start()


def feed():
    while True:
        _, img = cam.read()
        if img is not None:
            cv2.imshow("Camera Feed - Press Q to Quit", img)
        if cv2.waitKey(1) == ord("q"):
            break
    cam.release()
    cv2.destroyAllWindows()
    display.quit()


weather_info = get_weather_by_coordinates(os.environ.get("OPENWEATHER_API_KEY", ""), 12.9716, 77.5946)
display_weather(weather_info)


button = tk.Button(display, text="Ask Gemini", command=print_text)
button.pack(pady=10)


serial_thread = threading.Thread(target=read_serial_loop, daemon=True)
serial_thread.start()

feed_thread = threading.Thread(target=feed, daemon=True)
feed_thread.start()

display.mainloop()
