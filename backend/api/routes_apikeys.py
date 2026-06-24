"""
API key management routes.

Lets a logged-in user (authenticated the normal JWT way) mint long-lived
API keys for programmatic/agent access -- e.g. calling /api/chat from a
script or another service without re-running the password login flow each
time. Pairs with the `X-API-Key` header support added to
`backend.api.deps.get_current_user` and with per-key rate limiting
(`rate_limit_per_minute`, enforced in `backend.core.rate_limit`).
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.database.models import User, APIKey
from backend.schemas.pydantic_schemas import APIKeyCreateRequest, APIKeyCreatedOut, APIKeyOut
from backend.api.deps import get_current_user
from backend.core.api_keys import generate_api_key
from backend.core.logging_config import logger

router = APIRouter(prefix="/api/keys", tags=["API Keys"])


@router.post("", response_model=APIKeyCreatedOut, status_code=201)
def create_api_key(
    payload: APIKeyCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    plaintext, prefix, hashed = generate_api_key()
    key_row = APIKey(
        user_id=current_user.id,
        name=payload.name,
        prefix=prefix,
        hashed_key=hashed,
        rate_limit_per_minute=max(1, min(payload.rate_limit_per_minute, 600)),
    )
    db.add(key_row)
    db.commit()
    db.refresh(key_row)

    logger.info(f"API key created for user={current_user.username} name={payload.name}")
    return APIKeyCreatedOut(
        id=key_row.id, name=key_row.name, prefix=key_row.prefix, api_key=plaintext,
        rate_limit_per_minute=key_row.rate_limit_per_minute, created_at=key_row.created_at,
    )


@router.get("", response_model=list[APIKeyOut])
def list_api_keys(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(APIKey).filter(APIKey.user_id == current_user.id).order_by(APIKey.created_at.desc()).all()


@router.delete("/{key_id}", status_code=204)
def revoke_api_key(key_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    key_row = db.query(APIKey).filter(APIKey.id == key_id, APIKey.user_id == current_user.id).first()
    if not key_row:
        raise HTTPException(status_code=404, detail="API key not found")
    key_row.is_active = False
    db.commit()
    logger.info(f"API key revoked for user={current_user.username} key_id={key_id}")
    return None
