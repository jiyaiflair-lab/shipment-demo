"""Authentication service: scrypt password hashing, HS256 JWT tokens, and FastAPI dependencies."""

import base64
import hashlib
import hmac
import json
import os
import re
import time
from typing import Any, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User

_bearer_scheme = HTTPBearer(auto_error=False)
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
_COMMON_WEAK_PASSWORDS = {
    "password",
    "password1",
    "12345678",
    "123456789",
    "qwerty123",
    "admin123",
    "welcome1",
    "letmein1",
    "meridian1",
}

# In-memory failed login rate limiting (5 failures -> 5 minute cooldown)
_FAILED_ATTEMPTS: dict[str, list[float]] = {}
_LOCKOUTS: dict[str, float] = {}
_MAX_FAILED_ATTEMPTS = 5
_ATTEMPT_WINDOW_SECS = 300.0
_LOCKOUT_SECS = 300.0


def reset_login_rate_limits() -> None:
    _FAILED_ATTEMPTS.clear()
    _LOCKOUTS.clear()


def validate_email_format(email: str) -> str:
    clean_email = (email or "").strip().lower()
    if not _EMAIL_RE.match(clean_email):
        raise ValueError("Please enter a valid work email address (e.g., name@company.com)")
    return clean_email


def validate_full_name(full_name: str) -> str:
    clean = " ".join((full_name or "").strip().split())
    if len(clean) < 2 or sum(1 for c in clean if c.isalpha()) < 2 or any(c.isdigit() for c in clean):
        raise ValueError("Full name must contain at least 2 letters and no numbers")
    return clean


def validate_password_strength(
    password: str,
    full_name: str = "",
    email: str = "",
) -> None:
    if len(password or "") < 8:
        raise ValueError("Password must be at least 8 characters long")
    if not any(c.isupper() for c in password):
        raise ValueError("Password must include at least one uppercase letter")
    if not any(c.islower() for c in password):
        raise ValueError("Password must include at least one lowercase letter")
    if not any(c.isdigit() for c in password):
        raise ValueError("Password must include at least one number")
    if not any(not c.isalnum() for c in password):
        raise ValueError("Password must include at least one special character (e.g. !@#$%)")

    lowered = password.lower()
    if lowered in _COMMON_WEAK_PASSWORDS:
        raise ValueError("Password is too common — choose a stronger password")

    email_local = (email or "").split("@")[0].strip().lower()
    if len(email_local) >= 3 and email_local in lowered:
        raise ValueError("Password cannot contain your email username")

    for part in (full_name or "").strip().split():
        clean_part = part.lower()
        if len(clean_part) >= 3 and clean_part in lowered:
            raise ValueError("Password cannot contain parts of your name")


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(raw: str) -> bytes:
    padding = "=" * ((4 - len(raw) % 4) % 4)
    return base64.urlsafe_b64decode(raw + padding)


def _secret_bytes() -> bytes:
    raw = (settings.auth_secret_key or "").strip() or "meridian-eu-control-tower-dev-secret"
    return raw.encode("utf-8")


def hash_password(password: str) -> str:
    """Hash password using salted scrypt."""
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against stored scrypt hash in constant time."""
    try:
        scheme, salt_hex, hash_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        candidate = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
        return hmac.compare_digest(candidate, expected)
    except Exception:
        return False


def create_access_token(user: User) -> str:
    """Create a signed HS256 JWT token for the authenticated user."""
    now = int(time.time())
    exp = now + max(1, int(settings.auth_token_expire_hours)) * 3600
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": str(user.id),
                "email": user.email,
                "role": user.role,
                "iat": now,
                "exp": exp,
            },
            separators=(",", ":"),
        ).encode()
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(_secret_bytes(), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate HS256 signature and expiration of a JWT token."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Invalid token format")
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(_secret_bytes(), signing_input, hashlib.sha256).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(provided_sig, expected_sig):
            raise ValueError("Invalid token signature")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("Token expired")
        return payload
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def user_initials(full_name: str) -> str:
    parts = [p for p in (full_name or "").strip().split() if p]
    if not parts:
        return "EU"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "fullName": user.full_name,
        "email": user.email,
        "role": user.role,
        "initials": user_initials(user.full_name),
        "createdAt": user.created_at.strftime("%b %d, %Y") if user.created_at else "",
    }


def authenticate_user(db: Session, email: str, password: str) -> User:
    try:
        clean_email = validate_email_format(email)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    now = time.monotonic()
    lock_until = _LOCKOUTS.get(clean_email)
    if lock_until and now < lock_until:
        rem = max(1, int(round(lock_until - now)))
        mins, secs = divmod(rem, 60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed sign-in attempts. Try again in {mins}m {secs:02d}s.",
        )
    if lock_until and now >= lock_until:
        _LOCKOUTS.pop(clean_email, None)
        _FAILED_ATTEMPTS.pop(clean_email, None)

    user = db.query(User).filter(User.email == clean_email).first()
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        attempts = [
            ts for ts in _FAILED_ATTEMPTS.get(clean_email, []) if (now - ts) <= _ATTEMPT_WINDOW_SECS
        ]
        attempts.append(now)
        _FAILED_ATTEMPTS[clean_email] = attempts

        if len(attempts) >= _MAX_FAILED_ATTEMPTS:
            _LOCKOUTS[clean_email] = now + _LOCKOUT_SECS
            _FAILED_ATTEMPTS.pop(clean_email, None)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed sign-in attempts. Account temporarily locked for 5 minutes.",
            )

        remaining = _MAX_FAILED_ATTEMPTS - len(attempts)
        hint = f" ({remaining} attempt{'s' if remaining != 1 else ''} remaining)" if remaining <= 3 else ""
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid email or password{hint}.",
        )

    _FAILED_ATTEMPTS.pop(clean_email, None)
    _LOCKOUTS.pop(clean_email, None)
    return user


def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str,
    role: str,
) -> User:
    clean_name = validate_full_name(full_name)
    clean_email = validate_email_format(email)
    validate_password_strength(password, full_name=clean_name, email=clean_email)

    if db.query(User).filter(User.email == clean_email).first():
        raise ValueError("An account with this email already exists")

    user = User(
        full_name=clean_name,
        email=clean_email,
        role=role.strip() or "Lead Supply Planner",
        password_hash=hash_password(password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload.get("sub", 0))
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
