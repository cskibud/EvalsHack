#!/usr/bin/env sh
# Reproduce every headline number, table and chart from the saved trials. Needs only uv; no API key.
set -e
cd "$(dirname "$0")"
uv run analyze.py --raw results/valkyrie-60/raw --out results/valkyrie-60
uv run scripts/validate.py
uv run scripts/headline_chart.py
