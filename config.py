from pathlib import Path

# Main project directory
BASE_DIR = Path(__file__).resolve().parent

# Database configuration
DATABASE_DIR = BASE_DIR / "database"
DATABASE_PATH = DATABASE_DIR / "ecotrack.db"

# Project folders
ASSETS_DIR = BASE_DIR / "assets"
IMPORTS_DIR = BASE_DIR / "imports"
EXPORTS_DIR = BASE_DIR / "exports"

# Application configuration
APP_TITLE = "EcoTrack"
APP_SUBTITLE = "Community Waste Pickup & Recycling Operations Management"

# Application settings
DATE_FORMAT = "%Y-%m-%d"
TIME_FORMAT = "%H:%M"