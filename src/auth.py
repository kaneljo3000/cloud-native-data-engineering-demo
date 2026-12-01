"""Demo login: one fixed account and a signed, expiring bearer token.

This gates the UI for the lab. It is not production authentication.
"""
import base64
import hashlib
import hmac
import json
import os
import time
from typing import Optional

from fastapi import Header, HTTPException

TOKEN_TTL_SECONDS = 8 * 3600
DEV_SECRET = "dev-only-secret"  # used only when SESSION_SECRET is unset (local runs)


def _secret() -> bytes:
    return os.getenv("SESSION_SECRET", DEV_SECRET).encode()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: str) -> str:
    return _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())


def check_credentials(username: str, password: str) -> bool:
    expected_user = os.getenv("DEMO_USER", "demo")
    expected_password = os.getenv("DEMO_PASSWORD", "classic-demo")
    user_ok = hmac.compare_digest(username.encode(), expected_user.encode())
    password_ok = hmac.compare_digest(password.encode(), expected_password.encode())
    return user_ok and password_ok


def create_token(user: str, now: Optional[float] = None) -> str:
    issued = time.time() if now is None else now
    payload = _b64(json.dumps({"u": user, "exp": issued + TOKEN_TTL_SECONDS}).encode())
    return f"{payload}.{_sign(payload)}"


def verify_token(token: str, now: Optional[float] = None) -> Optional[str]:
    """Return the user for a valid, unexpired token, otherwise None."""
    try:
        payload, signature = token.split(".")
        if not hmac.compare_digest(signature, _sign(payload)):
            return None
        data = json.loads(_unb64(payload))
        current = time.time() if now is None else now
        if current > data["exp"]:
            return None
        return str(data["u"])
    except Exception:
        return None


def require_auth(authorization: Optional[str] = Header(default=None)) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    user = verify_token(token) if scheme == "Bearer" else None
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
