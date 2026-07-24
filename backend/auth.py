from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session, select
from database import get_session
from models import User

# ─────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────

# Secret key used to sign JWT tokens
# In production this should be a long random string stored in environment variables
SECRET_KEY    = "finance_tracker_secret_key_2024"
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
    return pwd_context.verify(plain, hashed)

# ─────────────────────────────────────────
# JWT TOKEN UTILITIES
# ─────────────────────────────────────────

def create_access_token(data: dict) -> str:
    """
    Creates a JWT token containing user data.
    Token expires after TOKEN_EXPIRE_MINUTES.
    """
    to_encode = data.copy()
    expire    = datetime.utcnow() + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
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