"""
Passenger WSGI configuration for Joe's Nails Bar & Legend K Beauty Academy.

Used by Phusion Passenger (cPanel Python Selector, CloudLinux, DreamHost, etc.)
in production deployment.

For local development, continue using:
    python manage.py runserver 0.0.0.0:3000
or:
    python run.py
"""

import os
import sys

# Ensure project root is in sys.path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

# Set default Django settings module
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'joenails_backend.settings')

# Get Django WSGI application for Passenger
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
