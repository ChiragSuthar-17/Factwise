import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-insecure-key")
DEBUG = os.environ.get("DEBUG", "1") == "1"
ALLOWED_HOSTS = ["*"] if DEBUG else os.environ.get("ALLOWED_HOSTS", "").split(",")

INSTALLED_APPS = ["planner"]
MIDDLEWARE = ["django.middleware.common.CommonMiddleware"]
ROOT_URLCONF = "config.urls"
DATABASES = {}  # persistence is file based (see planner/storage.py)
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# File persistence locations
DB_DIR = BASE_DIR / "db"
OUT_DIR = BASE_DIR / "out"
