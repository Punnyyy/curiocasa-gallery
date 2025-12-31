#!/usr/bin/env bash
# exit on error
set -o errexit

pip install -r requirements.txt

# Pastikan folder uploads ada
mkdir -p static/uploads