"""Password hashing and CSRF comparison."""

import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Argon2id hash. The plaintext is not retained."""
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return bool(_hasher.verify(password_hash, password))
    except VerifyMismatchError:
        return False


def new_token() -> str:
    return secrets.token_urlsafe(32)


def tokens_match(expected: str, presented: str) -> bool:
    return secrets.compare_digest(expected.encode(), presented.encode())
