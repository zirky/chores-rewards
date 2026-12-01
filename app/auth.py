import secrets
import os
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, Security, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
bearerscheme = HTTPBearer()
optional_bearer = HTTPBearer(auto_error=False)

SESSION_TTL = int(os.getenv("SESSION_TTL_MINUTES", "15")) * 60

# In-memory session store (pro MVP dostačující)
_sessions: dict[str, datetime] = {}

# In-memory session store dětí: token -> (child_id, expirace)
_child_sessions: dict[str, tuple[int, datetime]] = {}


def hash_pin(pin: str) -> str:
    return pwd_context.hash(pin)


def verify_pin(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_session_token() -> str:
    token = secrets.token_hex(32)
    _sessions[token] = datetime.utcnow() + timedelta(seconds=SESSION_TTL)
    return token


def invalidate_expired_sessions():
    now = datetime.utcnow()
    expired = [t for t, exp in _sessions.items() if exp < now]
    for t in expired:
        del _sessions[t]


def require_parent(
    credentials: HTTPAuthorizationCredentials = Security(bearerscheme),
) -> str:
    """FastAPI dependency – ověří platný session token rodiče."""
    invalidate_expired_sessions()
    token = credentials.credentials
    if token not in _sessions or _sessions[token] < datetime.utcnow():
        raise HTTPException(status_code=401, detail="Neplatný nebo vypršelý token. Zadejte PIN znovu.")
    return token


# --- Dětské session ---

def create_child_session_token(child_id: int) -> str:
    token = secrets.token_hex(32)
    _child_sessions[token] = (child_id, datetime.utcnow() + timedelta(seconds=SESSION_TTL))
    return token


def invalidate_expired_child_sessions():
    now = datetime.utcnow()
    expired = [t for t, (_, exp) in _child_sessions.items() if exp < now]
    for t in expired:
        del _child_sessions[t]


def get_child_id_from_token(token: str) -> Optional[int]:
    """Vrátí child_id pro platný dětský token, jinak None."""
    invalidate_expired_child_sessions()
    entry = _child_sessions.get(token)
    if not entry:
        return None
    return entry[0]


def is_parent_token(token: str) -> bool:
    """True, pokud je token platný rodičovský session token."""
    invalidate_expired_sessions()
    exp = _sessions.get(token)
    return bool(exp and exp >= datetime.utcnow())


def get_optional_credentials(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(optional_bearer),
) -> Optional[str]:
    """FastAPI dependency – vrátí Bearer token, nebo None (bez chyby 401/403)."""
    return credentials.credentials if credentials else None
