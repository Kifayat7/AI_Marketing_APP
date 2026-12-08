"""Encrypts social access tokens before they go into the database (Fernet / AES)."""
import os
from cryptography.fernet import Fernet
import config


def _key() -> bytes:
    k = os.getenv("TOKEN_ENCRYPTION_KEY", "").strip()
    if k:
        return k.encode()
    f = config.BASE_DIR / "database" / ".token_key"
    if f.exists():
        return f.read_text().strip().encode()
    if config.DATABASE_URL:
        raise RuntimeError("Set TOKEN_ENCRYPTION_KEY in your secrets (generate with: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\").")
    f.parent.mkdir(parents=True, exist_ok=True)
    key = Fernet.generate_key()
    f.write_text(key.decode())
    return key


def encrypt(text: str) -> str:
    return Fernet(_key()).encrypt(text.encode()).decode()


def decrypt(token: str) -> str:
    return Fernet(_key()).decrypt(token.encode()).decode()
