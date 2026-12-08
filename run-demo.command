#!/bin/bash
# Starts the HeatCare demo on this computer and opens it in the browser.
# Double-click this file in Finder, or run:  ./run-demo.command
# Stop it with Ctrl+C in the window that opens.
cd "$(dirname "$0")" || exit 1
PY=.venv/bin/python
[ -x "$PY" ] || PY=python3
( sleep 2; open "http://127.0.0.1:8000" ) &
exec "$PY" -m uvicorn api.main:app --port 8000
