#!/bin/bash
# Starts the HeatCare demo WITHOUT any AI call (handwritten sample results only).
# Use this while working on the front end: it costs nothing.
# Double-click in Finder, or run:  ./run-demo-sample.command   · Stop with Ctrl+C.
# For the live AI, use run-demo.command instead.
cd "$(dirname "$0")" || exit 1
PY=.venv/bin/python
[ -x "$PY" ] || PY=python3
export HEATCARE_PROVIDER=sample      # wins over .env; .env is not changed
( sleep 2; open "http://127.0.0.1:8000" ) &
exec "$PY" -m uvicorn api.main:app --port 8000
