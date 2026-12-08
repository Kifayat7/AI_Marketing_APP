"""bcrypt password hashing + secure random tokens. Old PBKDF2 hashes still verify (and are upgraded on login)."""
import hashlib, hmac, secrets
import bcrypt


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        if stored.startswith("pbkdf2$"):
            _, iters, salt, h = stored.split("$")
            new = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters))
            return hmac.compare_digest(new.hex(), h)
        return bcrypt.checkpw(password.encode()[:72], stored.encode())
    except Exception:
        return False


def needs_rehash(stored: str) -> bool:
    return stored.startswith("pbkdf2$")


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
