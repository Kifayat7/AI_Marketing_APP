import re

def valid_email(v: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", (v or "").strip()))

def valid_url(v: str) -> bool:
    return bool(re.fullmatch(r"https?://[^\s/$.?#][^\s]*", (v or "").strip()))

def valid_phone(v: str) -> bool:
    return bool(re.fullmatch(r"[+\d][\d\s\-()]{6,20}", (v or "").strip()))

def password_problem(p: str):
    if len(p or "") < 8:
        return "Password must be at least 8 characters."
    if len(p.encode()) > 72:
        return "Password is too long (max 72 characters)."
    if not re.search(r"[A-Za-z]", p) or not re.search(r"\d", p):
        return "Password must contain letters and numbers."
    return None

MAGIC = {b"\x89PNG": "image/png", b"\xff\xd8\xff": "image/jpeg", b"%PDF": "application/pdf"}

def sniff_mime(data: bytes):
    for sig, mime in MAGIC.items():
        if data.startswith(sig):
            return mime
    return None

def upload_problem(upload, max_mb=5):
    """Checks extension, size AND the real file signature (a renamed .exe is rejected)."""
    if upload is None:
        return "Please upload your payment proof (JPG, PNG or PDF)."
    name = (upload.name or "").lower()
    if not name.endswith((".jpg", ".jpeg", ".png", ".pdf")):
        return "Only JPG, PNG or PDF files are allowed."
    data = upload.getvalue()
    if len(data) > max_mb * 1024 * 1024:
        return f"File must be under {max_mb} MB."
    if sniff_mime(data) is None:
        return "This file is not a valid JPG, PNG or PDF."
    return None


def media_kind(data: bytes, filename: str):
    """Returns (kind, mime) from the REAL file signature, or (None, None)."""
    name = (filename or "").lower()
    if data.startswith(b"\xff\xd8\xff") and name.endswith((".jpg", ".jpeg")):
        return "image", "image/jpeg"
    if data.startswith(b"\x89PNG") and name.endswith(".png"):
        return "image", "image/png"
    if data[4:8] == b"ftyp" and name.endswith((".mp4", ".mov")):
        return "video", "video/mp4"
    return None, None
