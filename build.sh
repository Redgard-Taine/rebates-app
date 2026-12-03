#!/usr/bin/env bash
# Stop if any command fails
set -o errexit

# Install the packages listed in requirements.txt
pip install -r requirements.txt

# Gather all CSS/JS files into one folder for WhiteNoise
python manage.py collectstatic --no-input

# Build or update the database tables from your models
python manage.py migrate

# Create the admin login from Render's settings (skips if it already exists)
python manage.py createsuperuser --noinput || true

# Fill every table with test data (safe to re-run, no duplicates)
python manage.py seed
