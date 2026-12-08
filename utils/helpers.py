from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import config


def utcnow() -> datetime:
    """Naive UTC datetime (all times are stored as UTC)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_local(dt):
    """Convert a stored UTC datetime to the configured timezone for display."""
    if dt is None:
        return None
    try:
        return dt.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(config.TIMEZONE)).replace(tzinfo=None)
    except Exception:
        return dt


def fmt_dt(dt) -> str:
    d = to_local(dt)
    return d.strftime("%d %b %Y, %H:%M") if d else "-"


def from_local(dt):
    """Naive datetime typed by the user (configured timezone) -> naive UTC for storage."""
    try:
        return dt.replace(tzinfo=ZoneInfo(config.TIMEZONE)).astimezone(timezone.utc).replace(tzinfo=None)
    except Exception:
        return dt
