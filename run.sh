#!/usr/bin/env bash
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
[ -f .env ] || cp .env.example .env
pip install -q -r requirements.txt
python -m streamlit run app.py
