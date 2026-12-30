import time
from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session, func, select
from config import SECRET_KEY
from database import get_session
from models import User

# ─────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────

# SECRET_KEY, which signs the JWT tokens, comes from .env through config.py
ALGORITHM     = "HS256"
TOKEN_EXPIRE_MINUTES = 60 * 24  # Token valid for 24 hours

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
    """
    Finds a user by email, ignoring upper/lower case.
    An exact match wins, so accounts created before emails were
    lowercased keep working.
    """
    email = email.strip()
    exact = session.exec(select(User).where(User.email == email)).first()
    if exact:
        return exact
    return session.exec(select(User).where(func.lower(User.email) == email.lower())).first()

# ─────────────────────────────────────────
# LOGIN RATE LIMIT
# ─────────────────────────────────────────

MAX_FAILED_LOGINS    = 5
LOGIN_WINDOW_SECONDS = 15 * 60

# (ip address, email) -> times of recent failed logins.
# Kept in memory: enough for one server process, and resets on restart.
_failed_logins: dict = {}

def check_login_allowed(ip: str, email: str):
    """Raises 429 if this address has failed too often for this email."""
    now = time.monotonic()
    # Forget old failures, which also stops the dictionary growing forever
    for key, times in list(_failed_logins.items()):
        recent = [t for t in times if now - t < LOGIN_WINDOW_SECONDS]
        if recent:
            _failed_logins[key] = recent
        else:
            _failed_logins.pop(key, None)

    if len(_failed_logins.get((ip, email.strip().lower()), [])) >= MAX_FAILED_LOGINS:
        raise HTTPException(
            status_code=429,
            detail="Too many failed logins. Please try again in 15 minutes.",
        )

def record_failed_login(ip: str, email: str):
    _failed_logins.setdefault((ip, email.strip().lower()), []).append(time.monotonic())

def clear_failed_logins(ip: str, email: str):
    _failed_logins.pop((ip, email.strip().lower()), None)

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

    user = session.exec(select(User).where(User.email == email)).first()
    if user is None:
        raise credentials_exception
    return user
