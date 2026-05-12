#!/usr/bin/env bash
# exit on error
set -o errexit

# Install Python dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Run database setup (creates tables if they don't exist)
python -c "from database import setup_database, seed_default_symbols; setup_database(); seed_default_symbols()"

