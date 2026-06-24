"""
API key generation + verification.

Plaintext keys are shown to the user exactly once (at creation time) and
never stored -- only a SHA-256 hash is persisted, the same principle as
password hashing, applied to machine credentials instead of human ones.
"""
import hashlib
import secrets

_PREFIX = "sk_live_"


def generate_api_key() -> tuple[str, str, str]:
    """Returns (plaintext_key, prefix_for_display, sha256_hash_for_storage)."""
    token = secrets.token_urlsafe(32)
    plaintext = f"{_PREFIX}{token}"
    display_prefix = plaintext[: len(_PREFIX) + 8]
    hashed = hash_api_key(plaintext)
    return plaintext, display_prefix, hashed


def hash_api_key(plaintext_key: str) -> str:
    return hashlib.sha256(plaintext_key.encode()).hexdigest()
