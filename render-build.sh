#!/usr/bin/env bash
# exit on error
set -o errexit

# Install Python dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Run database setup (creates tables if they don't exist)
python -c "from database import setup_database, seed_default_symbols, get_tracked_symbols, CURATED_SYMBOLS; setup_database(); seed_default_symbols(); tracked={s['symbol'] for s in get_tracked_symbols()}; curated={s for s,_ in CURATED_SYMBOLS}; print(f'[BUILD] Curated symbol sync: {len(tracked & curated)}/{len(curated)} present')"
