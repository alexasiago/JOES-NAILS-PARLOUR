import os
import json
import threading
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / 'data' / 'db.json'

_db_cache = None
_lock = threading.Lock()
_save_timer = None


def init_db():
    global _db_cache
    with _lock:
        if DB_PATH.exists():
            try:
                with open(DB_PATH, 'r', encoding='utf-8') as f:
                    _db_cache = json.load(f)
            except Exception as e:
                print(f"[DB] Error loading db.json: {e}")
                _db_cache = get_default_db()
        else:
            DB_PATH.parent.mkdir(parents=True, exist_ok=True)
            _db_cache = get_default_db()
            with open(DB_PATH, 'w', encoding='utf-8') as f:
                json.dump(_db_cache, f, indent=2)


def get_default_db():
    return {
        "members": [],
        "gallery": [],
        "services": [],
        "offers": [],
        "settings": {
            "salonName": "Joe's Nails Bar",
            "phone": "0795005029",
            "email": "info@joesnailsparlour.co.ke",
            "address": "Joari Building, Lumumba Drive, Roysambu, Nairobi"
        },
        "sms_logs": [],
        "bookings": [],
        "visits": [],
        "students": [],
        "academy_courses": [],
        "academy_gallery": [],
        "academy_media": {
            "heroImage": "assets/academy_hero_bg.png"
        }
    }


def read_db():
    global _db_cache
    if _db_cache is None:
        init_db()
    return _db_cache


def write_db(data):
    global _db_cache, _save_timer
    with _lock:
        _db_cache = data

    # Debounced async write to avoid disk thrashing on rapid concurrent edits
    def _flush():
        try:
            with open(DB_PATH, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[DB] Error persisting db.json: {e}")

    if _save_timer is not None:
        _save_timer.cancel()
    _save_timer = threading.Timer(0.1, _flush)
    _save_timer.daemon = True
    _save_timer.start()


# Initialize database immediately upon module load
init_db()
