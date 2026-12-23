#!/bin/bash
# Only this computer can reach the backend: it has no login.
echo "Starting EcoScan 2.0 Backend..."
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
