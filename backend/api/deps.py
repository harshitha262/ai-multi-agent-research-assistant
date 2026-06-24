"""
Shared FastAPI dependencies.
"""
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.database.models import User, APIKey
from backend.core.security import decode_access_token
from backend.core.api_keys import hash_api_key

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def _user_from_api_key(request: Request, db: Session) -> User | None:
    """Alternate auth path for programmatic/agent access: `X-API-Key` header.

    Looks up the SHA-256 hash of the presented key (the plaintext key is
    never stored, so this is the only way to verify it) and updates
    `last_used_at` for basic key-usage visibility.
    """
    raw_key = request.headers.get("X-API-Key")
    if not raw_key:
        return None

    key_row = db.query(APIKey).filter(
        APIKey.hashed_key == hash_api_key(raw_key), APIKey.is_active.is_(True)
    ).first()
    if not key_row:
        return None

    from datetime import datetime, timezone
    key_row.last_used_at = datetime.now(timezone.utc)
    db.commit()

    user = db.query(User).filter(User.id == key_row.user_id).first()
    return user if (user and user.is_active) else None


def get_current_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # API key takes precedence if present -- lets programmatic/agent
    # clients skip the JWT login flow entirely.
    api_key_user = _user_from_api_key(request, db)
    if api_key_user:
        return api_key_user

    if not token:
        raise credentials_exception

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    username = payload.get("sub")
    if username is None:
        raise credentials_exception

    user = db.query(User).filter(User.username == username).first()
    if user is None or not user.is_active:
        raise credentials_exception
    return user
