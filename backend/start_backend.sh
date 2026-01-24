#!/bin/bash
echo "Starting EcoScan 2.0 Backend..."
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
