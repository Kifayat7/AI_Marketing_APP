import base64
import hashlib
import hmac
import os
from config import Config


def hash_password(password: str, iterations: int = 120_000) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a per-user random salt."""
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    try:
        algorithm, iter_str, salt_b64, dk_b64 = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = base64.b64decode(salt_b64)
        expected_dk = base64.b64decode(dk_b64)
        actual_dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual_dk, expected_dk)
    except Exception:
        return False


def obfuscate_token(plaintext_token: str) -> str:
    """XOR-obfuscate tokens with a key derived from SECRET_KEY before local storage."""
    if not plaintext_token:
        return ""
    key = hashlib.sha256(Config.SECRET_KEY.encode("utf-8")).digest()
    raw = plaintext_token.encode("utf-8")
    xored = bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))
    return base64.urlsafe_b64encode(xored).decode("utf-8")


def reveal_token(encoded_token: str) -> str:
    """Restore an obfuscated token server-side when making API calls."""
    if not encoded_token:
        return ""
    key = hashlib.sha256(Config.SECRET_KEY.encode("utf-8")).digest()
    xored = base64.urlsafe_b64decode(encoded_token.encode("utf-8"))
    raw = bytes(b ^ key[i % len(key)] for i, b in enumerate(xored))
    return raw.decode("utf-8")
