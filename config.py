"""Central settings. Values come from environment variables / .env / Streamlit Secrets (never hardcode secrets)."""
import os
from pathlib import Path
from urllib.parse import quote
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

def _bool(name, default="false"):
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes")

APP_NAME = "AI Marketing Hub"
APP_URL = os.getenv("APP_URL", "http://localhost:8501").rstrip("/")
DEV_MODE = _bool("DEV_MODE")          # NEVER true in production: shows emails/links on screen

# ---- database (SQLite locally, PostgreSQL in production via DATABASE_URL) ----
DB_PATH = Path(os.getenv("MARKETING_HUB_DB", BASE_DIR / "database" / "marketing_hub.db"))
if not DB_PATH.is_absolute():
    DB_PATH = BASE_DIR / DB_PATH
DATABASE_URL = os.getenv("DATABASE_URL", "").strip().strip("\"'").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]
if DATABASE_URL.startswith("postgresql://"):          # newer SQLAlchemy would otherwise look for "psycopg" (v3)
    DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len("postgresql://"):]

TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Karachi")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

# ---- owner / platform contact ----
OWNER_EMAIL = os.getenv("OWNER_EMAIL", "kifayathussain0909@gmail.com").strip().lower()
OWNER_NAME = "Kifayat Hussain"
OWNER_PHONE_DISPLAY = "03163495636"
OWNER_WHATSAPP_INTL = "923163495636"    # +92 316 3495636
WHATSAPP_URL = f"https://wa.me/{OWNER_WHATSAPP_INTL}?text=" + quote("Hello Kifayat, I need help with AI Marketing Hub.")
MAILTO_URL = f"mailto:{OWNER_EMAIL}?subject=" + quote("AI Marketing Hub support")

# ---- email (SMTP). Gmail: smtp.gmail.com, 587, and an APP PASSWORD (never your normal password) ----
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587") or 587)
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "") or SMTP_USER or OWNER_EMAIL

VERIFY_TOKEN_HOURS = 24
VERIFY_CODE_MINUTES = 15
LOGIN_CODE_MINUTES = 10
LOGIN_OTP = _bool("LOGIN_OTP", "true")      # email code after the password at every login
MAX_CODE_ATTEMPTS = 5
RESET_TOKEN_HOURS = 2
MAX_UPLOAD_MB = 5

PAYMENT_INFO = {
    "JazzCash": os.getenv("JAZZCASH_DETAILS", ""),
    "EasyPaisa": os.getenv("EASYPAISA_DETAILS", ""),
    "Bank Transfer": os.getenv("BANK_DETAILS", ""),
}
PAYMENT_METHODS = ["JazzCash", "EasyPaisa", "Bank Transfer", "Other"]
TICKET_CATEGORIES = ["Account problems", "Payment problems", "Subscription questions", "Technical support",
                     "Feature requests", "General inquiries"]
TICKET_STATUSES = ["Open", "In Progress", "Resolved", "Closed"]

ROLES = ["Super Admin", "Agency Admin", "Marketing Manager", "Content Creator", "Client User"]
TEAM_ROLES = ["Marketing Manager", "Content Creator", "Client User"]
PLATFORMS = ["Facebook", "Instagram", "LinkedIn"]
POST_STATUSES = ["draft", "scheduled", "publishing", "published", "failed"]
CLIENT_CATEGORIES = ["Retail", "Restaurant / Food", "Health & Beauty", "Real Estate", "Education",
                     "Technology", "Fashion", "Services", "Manufacturing", "Other"]
CAMPAIGN_TYPES = ["Brand awareness", "Lead generation", "Product promotion", "Sales campaign",
                  "Engagement campaign", "Seasonal marketing"]


# ---- social platform apps (create these in the Meta and LinkedIn developer portals) ----
META_APP_ID = os.getenv("META_APP_ID", "")
META_APP_SECRET = os.getenv("META_APP_SECRET", "")
GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v21.0")        # old versions are auto-upgraded by Meta
LINKEDIN_CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID", "")
LINKEDIN_CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET", "")
LINKEDIN_VERSION = os.getenv("LINKEDIN_VERSION", "202511")      # YYYYMM of a currently supported LinkedIn API version
LINKEDIN_SCOPES = os.getenv("LINKEDIN_SCOPES", "openid profile w_member_social")
OAUTH_REDIRECT = f"{APP_URL}/"                                   # add EXACTLY this URL in both developer apps
ENABLE_SCHEDULER = _bool("ENABLE_SCHEDULER", "true")
CAPTION_LIMITS = {"Facebook": 63000, "Instagram": 2200, "LinkedIn": 3000}
MAX_IMAGE_MB, MAX_VIDEO_MB = 8, 50