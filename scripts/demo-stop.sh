#!/usr/bin/env bash
# Stop the demo services (API, render service, web).
pkill -f "[f]astapi (run|dev) main.py" || true
pkill -f "[t]sx src/server.ts" || true
pkill -f "[n]ext dev" || true
pkill -f "[n]ext start" || true
echo "Stopped."
