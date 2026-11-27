#!/usr/bin/env python
"""
Joe's Nails Bar & Legend K Beauty Academy
Convenient runner script to launch the Django server on port 3000.
Usage:
    python run.py
or:
    python manage.py runserver 0.0.0.0:3000
"""
import subprocess
import sys

def main():
    print("✨ Launching Joe's Nails Bar Django Server on http://localhost:3000 ...")
    cmd = [sys.executable, 'manage.py', 'runserver', '0.0.0.0:3000']
    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\n👋 Django server stopped.")

if __name__ == '__main__':
    main()
