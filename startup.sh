#!/bin/bash 
# Create necessary directories 
mkdir -p models instance 
 
# Run the app 
gunicorn --bind 0.0.0.0:8080 --timeout 120 app_complete:app 
