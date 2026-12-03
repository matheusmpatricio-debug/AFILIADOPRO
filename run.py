#!/usr/bin/env python3
"""Entry point for SquareCloud deployment."""
import os
import sys

# Add the project directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import and run the app
from app import app

if __name__ == '__main__':
    # Run with Gunicorn (handled by Procfile)
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))