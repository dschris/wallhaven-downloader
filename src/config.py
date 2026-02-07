import os
from pathlib import Path

APP_NAME = "WallhavenDownloader"
CONFIG_DIR = Path.home() / ".config" / "wallhaven-downloader"
DB_PATH = CONFIG_DIR / "wallhaven.db"
DEFAULT_DOWNLOAD_PATH = Path.home() / "Pictures" / "Wallhaven"

# Create config directory if it doesn't exist
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
