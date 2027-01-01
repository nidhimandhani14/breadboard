import hashlib
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session, delete, func, or_, select, update
from config import OWNER_EMAIL, SECRET_KEY
from database import get_session
from models import Invite, LoginSession, User

# ─────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────

# SECRET_KEY, which signs the JWT tokens, comes from .env through config.py
ALGORITHM     = "HS256"
TOKEN_EXPIRE_MINUTES = 30
REFRESH_DAYS         = 60  # counted again from each use
REFRESH_GRACE_SECONDS = 60

# Password hashing context — uses bcrypt algorithm
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Tells FastAPI where to look for the token in requests
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

# ─────────────────────────────────────────
# PASSWORD UTILITIES
# ─────────────────────────────────────────

def hash_password(password: str) -> str:
    """Converts plain text password to a secure hash."""
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    """Checks if a plain password matches the stored hash."""
    try:
        return pwd_context.verify(plain, hashed)
    except ValueError:  # e.g. a password containing a NUL character
        return False

# ─────────────────────────────────────────
# USER LOOKUP
# ─────────────────────────────────────────

def find_user(session: Session, email: str) -> Optional[User]:
    """Finds a user by email, ignoring upper/lower case."""
    email = email.strip().lower()
    if "\0" in email:  # PostgreSQL can't search for this character
        return None
    return session.exec(select(User).where(func.lower(User.email) == email)).first()

# ─────────────────────────────────────────
# RATE LIMIT FOR LOGIN AND SIGNUP
# ─────────────────────────────────────────

MAX_FAILURES           = 5
FAILURE_WINDOW_SECONDS = 15 * 60

# (ip address, email) -> times of recent failed logins.
# Signup uses the word "signup" in place of the email.
# Kept in memory: enough for one server process, and resets on restart.
_failures: dict = {}

def check_allowed(ip: str, email: str):
    """Raises 429 if this address has failed too often."""
    now = time.monotonic()
    # Forget old failures, which also stops the dictionary growing forever
    for key, times in list(_failures.items()):
        recent = [t for t in times if now - t < FAILURE_WINDOW_SECONDS]
        if recent:
            _failures[key] = recent
        else:
            _failures.pop(key, None)

    if len(_failures.get((ip, email.strip().lower()), [])) >= MAX_FAILURES:
        raise HTTPException(
            status_code=429,
            detail="Too many failed attempts. Please try again in 15 minutes.",
        )

def record_failure(ip: str, email: str):
    _failures.setdefault((ip, email.strip().lower()), []).append(time.monotonic())

def clear_failures(ip: str, email: str):
    _failures.pop((ip, email.strip().lower()), None)

# ─────────────────────────────────────────
# INVITE CODES
# ─────────────────────────────────────────

CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I/L, which look alike

def hash_token(value: str) -> str:
    """For long random values only. Passwords need bcrypt, which is slow on purpose."""
    return hashlib.sha256(value.encode()).hexdigest()

def _clean_code(code: str) -> str:
    """Capitals, spaces and dashes don't matter when typing a code."""
    return "".join(ch for ch in code.upper() if ch in CODE_LETTERS)

def create_invite(session: Session, days: int = 7) -> str:
    """Saves a new invite and returns its code, such as ABCD-EFGH-JKMN."""
    code = "-".join("".join(secrets.choice(CODE_LETTERS) for _ in range(4)) for _ in range(3))
    session.add(Invite(
        code_hash  = hash_token(_clean_code(code)),
        expires_at = datetime.now(timezone.utc) + timedelta(days=days),
    ))
    session.commit()
    return code

def use_invite(session: Session, code: str) -> bool:
    """
    Marks the code as used, if it is valid. Checking and marking happen in one
    database step, so two people can't use the same code at the same moment.
    The caller commits, so a signup that fails later doesn't waste the code.
    """
    now    = datetime.now(timezone.utc)
    result = session.exec(
        update(Invite)
        .where(Invite.code_hash == hash_token(_clean_code(code)),
               Invite.used_at.is_(None), Invite.expires_at > now)
        .values(used_at=now)
    )
    return result.rowcount == 1

# ─────────────────────────────────────────
# REFRESH TOKENS
# The access token lasts 30 minutes. The refresh token gets a new one,
# so the user doesn't have to log in again.
# ─────────────────────────────────────────

def start_session(session: Session, user: User) -> str:
    """Remembers a new login and returns its refresh token."""
    now   = datetime.now(timezone.utc)
    token = secrets.token_urlsafe(32)
    session.exec(delete(LoginSession).where(LoginSession.user_id == user.id,
                                            LoginSession.expires_at <= now))
    session.add(LoginSession(user_id=user.id, token_hash=hash_token(token),
                             expires_at=now + timedelta(days=REFRESH_DAYS)))
    session.commit()
    return token

def replace_refresh_token(session: Session, token: str) -> Optional[tuple]:
    """
    Swaps a refresh token for a new one. Returns (user, new token), or None if it isn't valid.

    The token before it still works for 60 seconds, because a phone can lose the
    connection before the new one arrives. If it is used later than that, someone
    may have copied it, so that login is ended.
    """
    now     = datetime.now(timezone.utc)
    hashed  = hash_token(token)
    current = LoginSession.token_hash == hashed
    recent  = (LoginSession.previous_hash == hashed) & (
        LoginSession.replaced_at > now - timedelta(seconds=REFRESH_GRACE_SECONDS))

    login = session.exec(
        select(LoginSession)
        .where(or_(current, recent), LoginSession.expires_at > now)
        .with_for_update()  # two requests at once take turns
    ).first()
    if login is None:
        end_session(session, token)
        return None

    new_token = secrets.token_urlsafe(32)
    login.previous_hash = login.token_hash
    login.token_hash    = hash_token(new_token)
    login.replaced_at   = now
    login.expires_at    = now + timedelta(days=REFRESH_DAYS)
    user = session.get(User, login.user_id)
    session.commit()
    return user, new_token

def end_session(session: Session, token: str):
    """Logs out the device this refresh token belongs to."""
    hashed = hash_token(token)
    session.exec(delete(LoginSession).where(
        or_(LoginSession.token_hash == hashed, LoginSession.previous_hash == hashed)))
    session.commit()

# ─────────────────────────────────────────
# JWT TOKEN UTILITIES
# ─────────────────────────────────────────

def create_access_token(data: dict) -> str:
    """
    Creates a JWT token containing user data.
    Token expires after TOKEN_EXPIRE_MINUTES.
    """
    to_encode = data.copy()
    expire    = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(
    token: str = Depends(oauth2_scheme),
    session: Session = Depends(get_session)
) -> User:
    """
    Reads the JWT token from the request,
    decodes it, and returns the current logged-in user.
    Raises 401 if token is invalid or expired.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload  = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = find_user(session, email)
    if user is None:
        raise credentials_exception
    return user

def is_owner(user: User) -> bool:
    return bool(OWNER_EMAIL) and user.email.lower() == OWNER_EMAIL

def require_owner(current_user: User = Depends(get_current_user)) -> User:
    """Lets only the owner through. Hiding the button in the app is not enough."""
    if not is_owner(current_user):
        raise HTTPException(status_code=403, detail="Only the owner can do this.")
    return current_user
