"""Email and password sign-in.

Off until the first account exists, so a fresh local install just works. Accounts
are created on the command line (`datalab user-add`); there is no public sign-up.
"""

import hashlib
import hmac
import secrets
import time
from datetime import UTC, timedelta

from sqlalchemy import delete
from sqlmodel import Session, select

from datalab.core.models import User, UserSession, now

COOKIE = "schliff_session"
LIFETIME = timedelta(days=30)
MIN_PASSWORD = 10
MAX_FAILURES, FAILURE_WINDOW_S = 5, 300
_failures: dict[str, list[float]] = {}


class AuthError(ValueError):
    pass


def normalize(email: str) -> str:
    return email.strip().lower()


def _hash(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=2**26).hex()


def _token_hash(token: str) -> str:
    # Only the hash is stored, so a copy of the database can't be used to sign in.
    return hashlib.sha256(token.encode()).hexdigest()


def enabled(db: Session) -> bool:
    return db.exec(select(User.id).limit(1)).first() is not None


def set_password(db: Session, email: str, password: str) -> User:
    """Creates the account, or resets its password and signs it out everywhere."""
    email = normalize(email)
    if "@" not in email:
        raise AuthError("That is not an email address")
    if len(password) < MIN_PASSWORD:
        raise AuthError(f"Use at least {MIN_PASSWORD} characters")
    user = db.exec(select(User).where(User.email == email)).first() or User(email=email, salt="", password_hash="")
    salt = secrets.token_bytes(16)
    user.salt, user.password_hash = salt.hex(), _hash(password, salt)
    db.add(user)
    db.flush()
    db.exec(delete(UserSession).where(UserSession.user_id == user.id))
    db.commit()
    return user


def remove(db: Session, email: str) -> bool:
    user = db.exec(select(User).where(User.email == normalize(email))).first()
    if not user:
        return False
    db.exec(delete(UserSession).where(UserSession.user_id == user.id))
    db.delete(user)
    db.commit()
    return True


def sign_in(db: Session, email: str, password: str) -> str:
    """Returns a session token, or raises AuthError."""
    email = normalize(email)
    recent = [t for t in _failures.get(email, []) if time.monotonic() - t < FAILURE_WINDOW_S]
    if len(recent) >= MAX_FAILURES:
        raise AuthError("Too many attempts. Wait a few minutes and try again.")
    user = db.exec(select(User).where(User.email == email)).first()
    # Hash even for unknown emails, so timing doesn't reveal which accounts exist.
    given = _hash(password, bytes.fromhex(user.salt) if user else b"0" * 16)
    if not user or not hmac.compare_digest(given, user.password_hash):
        if len(_failures) > 10_000:
            _failures.clear()
        _failures[email] = [*recent, time.monotonic()]
        raise AuthError("Wrong email or password")
    _failures.pop(email, None)
    token = secrets.token_urlsafe(32)
    db.exec(delete(UserSession).where(UserSession.expires_at < now()))
    db.add(UserSession(token_hash=_token_hash(token), user_id=user.id, expires_at=now() + LIFETIME))
    db.commit()
    return token


def current_user(db: Session, token: str | None) -> User | None:
    if not token:
        return None
    row = db.get(UserSession, _token_hash(token))
    if not row or row.expires_at.replace(tzinfo=UTC) < now():
        return None
    return db.get(User, row.user_id)


def sign_out(db: Session, token: str | None) -> None:
    if token:
        db.exec(delete(UserSession).where(UserSession.token_hash == _token_hash(token)))
        db.commit()
