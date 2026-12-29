from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from jwt import PyJWKClient
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError

from app.core.config import get_settings

_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)
_FIREBASE_JWKS = PyJWKClient(
    "https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com",
    cache_jwk_set=True,
    lifespan=3600,
    timeout=5,
)


class FirebaseTokenVerificationUnavailable(Exception):
    """Raised when Firebase's public signing keys cannot be reached."""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(
    subject: str,
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    settings = get_settings()
    now = utc_now()
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: Dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        if payload.get("type") != "access" or not payload.get("sub"):
            return None
        return payload
    except jwt.PyJWTError:
        return None


def verify_firebase_id_token(token: str, project_id: str) -> Optional[Dict[str, Any]]:
    """Verify a Firebase ID token and restrict it to verified Google accounts."""
    if not project_id:
        return None

    try:
        signing_key = _FIREBASE_JWKS.get_signing_key_from_jwt(token)
    except jwt.PyJWKClientConnectionError as exc:
        raise FirebaseTokenVerificationUnavailable from exc
    except jwt.PyJWTError:
        return None

    try:
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=project_id,
            issuer=f"https://securetoken.google.com/{project_id}",
            options={"require": ["exp", "iat", "auth_time", "sub"]},
            leeway=30,
        )
    except jwt.PyJWTError:
        return None

    auth_time = payload.get("auth_time")
    firebase_claims = payload.get("firebase")
    provider = firebase_claims.get("sign_in_provider") if isinstance(firebase_claims, dict) else None
    email = payload.get("email")
    if (
        not isinstance(payload.get("sub"), str)
        or not payload["sub"]
        or not isinstance(auth_time, int)
        or auth_time > int(utc_now().timestamp()) + 30
        or provider != "google.com"
        or not isinstance(email, str)
        or payload.get("email_verified") is not True
    ):
        return None
    return payload


def generate_device_api_key() -> tuple[str, str, str]:
    """Return (raw_key, key_prefix, sha256_hash)."""
    raw_key = f"cw_{secrets.token_urlsafe(32)}"
    key_prefix = raw_key[:11]
    key_hash = hash_token(raw_key)
    return raw_key, key_prefix, key_hash


def generate_opaque_token(nbytes: int = 24) -> tuple[str, str]:
    """Return (raw_token, sha256_hash)."""
    raw = secrets.token_urlsafe(nbytes)
    return raw, hash_token(raw)


def hash_token(raw_token: str) -> str:
    settings = get_settings()
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        raw_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_token_hash(raw_token: str, expected_hash: str) -> bool:
    computed = hash_token(raw_token)
    return hmac.compare_digest(computed, expected_hash)
