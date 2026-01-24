#!/usr/bin/env python3
"""
EcoScan 2.0 Setup Script
Automated setup for the Smart Plant Care Assistant
"""

import os
import sys
import subprocess
import json
from pathlib import Path

def check_python_version():
    """Check if Python version is 3.8+"""
    if sys.version_info < (3, 8):
        print("❌ Python 3.8+ is required. Current version:", sys.version)
        return False
    print("✅ Python version check passed:", sys.version.split()[0])
    return True

def install_backend_dependencies():
    """Install Python dependencies"""
    print("\n📦 Installing backend dependencies...")
        "fastapi",
        "uvicorn",
        "pillow",
        "google-generativeai",
        "requests",
        "bleak",
        "apscheduler",
        "dateparser",
        "twilio",
        "python-dotenv",
        "python-multipart"
    ]
    
    try:
        for dep in dependencies:
            print(f"  Installing {dep}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", dep])
        print("✅ Backend dependencies installed successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False

def install_frontend_dependencies():
    """Install Node.js dependencies"""
    print("\n📦 Installing frontend dependencies...")
    frontend_dir = Path("frontend")
    
    if not frontend_dir.exists():
        print("❌ Frontend directory not found!")
        return False
    
    try:
        os.chdir(frontend_dir)
        subprocess.check_call(["npm", "install"])
        print("✅ Frontend dependencies installed successfully!")
        os.chdir("..")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install frontend dependencies: {e}")
        return False

def create_env_file():
    """Create .env file template"""
    print("\n🔧 Creating environment file template...")
    
    env_content = """# EcoScan 2.0 Environment Configuration
# Copy this file to .env and fill in your actual values

# Google Gemini AI API Key
GEMINI_API_KEY=your_gemini_api_key_here

# OpenWeather API Key
OPENWEATHER_API_KEY=your_openweather_api_key_here

# WhatsApp Configuration
WHATSAPP_NUMBER=+1234567890

# ESP32 BLE Configuration (Optional)
ESP32_MAC_ADDRESS=68:25:DD:32:09:B6
BLE_CHARACTERISTIC_UUID=beb5483e-36e1-4688-b7f5-ea07361b26a8

# Server Configuration
HOST=localhost
PORT=8000
"""
    
    with open(".env.template", "w") as f:
        f.write(env_content)
    
    print("✅ Environment template created: .env.template")
    print("   Please copy to .env and fill in your API keys")

def check_api_keys():
    """Check if API keys are configured"""
    print("\n🔑 Checking API key configuration...")
    
    env_file = Path(".env")
    if not env_file.exists():
        print("⚠️  .env file not found. Please create one from .env.template")
        return False
    
    # Read .env file
    with open(env_file, "r") as f:
        content = f.read()
    
    required_keys = ["GEMINI_API_KEY", "OPENWEATHER_API_KEY"]
    missing_keys = []
    
    for key in required_keys:
        if f"{key}=your_" in content or f"{key}=your " in content:
            missing_keys.append(key)
    
    if missing_keys:
        print(f"⚠️  Please configure these API keys in .env: {', '.join(missing_keys)}")
        return False
    
    print("✅ API keys appear to be configured")
    return True

def create_start_scripts():
    """Create start scripts for easy development"""
    print("\n🚀 Creating start scripts...")
    
    # Backend start script
    backend_script = """@echo off
echo Starting EcoScan 2.0 Backend...
python main.py
pause
"""
    
    with open("start_backend.bat", "w") as f:
        f.write(backend_script)
    
    # Frontend start script
    frontend_script = """@echo off
echo Starting EcoScan 2.0 Frontend...
cd frontend
npm start
pause
"""
    
    with open("start_frontend.bat", "w") as f:
        f.write(frontend_script)
    
    print("✅ Start scripts created:")
    print("   - start_backend.bat")
    print("   - start_frontend.bat")

    # Create shell scripts for Mac/Linux
    backend_sh = """#!/bin/bash
echo "Starting EcoScan 2.0 Backend..."
python3 main.py
"""
    with open("start_backend.sh", "w") as f:
        f.write(backend_sh)
    os.chmod("start_backend.sh", 0o755)

    frontend_sh = """#!/bin/bash
echo "Starting EcoScan 2.0 Frontend..."
cd frontend
npm start
"""
    with open("start_frontend.sh", "w") as f:
        f.write(frontend_sh)
    os.chmod("start_frontend.sh", 0o755)

    print("   - start_backend.sh")
    print("   - start_frontend.sh")

def main():
    """Main setup function"""
    print("🌿 EcoScan 2.0 Setup Script")
    print("=" * 40)
    
    # Check Python version
    if not check_python_version():
        return False
    
    # Install dependencies
    if not install_backend_dependencies():
        return False
    
    if not install_frontend_dependencies():
        return False
    
    # Create configuration files
    create_env_file()
    create_start_scripts()
    
    # Check API keys
    check_api_keys()
    
    print("\n🎉 Setup completed successfully!")
    print("\n📋 Next steps:")
    print("1. Copy .env.template to .env")
    print("2. Fill in your API keys in .env")
    print("3. Run start_backend.bat to start the server")
    print("4. Run start_frontend.bat to start the frontend")
    print("5. Open http://localhost:3000 in your browser")
    print("\n🌱 Enjoy your Smart Plant Care Assistant!")
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n❌ Setup cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Setup failed with error: {e}")
        sys.exit(1)
