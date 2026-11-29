import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    APP_NAME: str = os.getenv("APP_NAME", "AI Marketing Hub")
    APP_ENV: str = os.getenv("APP_ENV", "development")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-key-change-me")

    DB_DIR: Path = BASE_DIR / "database"
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    ASSETS_DIR: Path = BASE_DIR / "assets"

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'database' / 'marketing_hub.db').as_posix()}"
    )
    DEFAULT_TIMEZONE: str = os.getenv("DEFAULT_TIMEZONE", "UTC")

    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2")

    ROLES = [
        "Super Admin",
        "Agency Admin",
        "Marketing Manager",
        "Content Creator",
        "Client User",
    ]

    NAV_SECTIONS = [
        "Dashboard",
        "Client Management",
        "Social Media Accounts",
        "Content Studio",
        "AI Content Generator",
        "Content Calendar",
        "Social Media Publishing",
        "Campaign Management",
        "Email Marketing",
        "Customer Management",
        "Analytics & Reports",
        "Media Library",
        "Settings",
    ]


Config.DB_DIR.mkdir(parents=True, exist_ok=True)
Config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
Config.ASSETS_DIR.mkdir(parents=True, exist_ok=True)
