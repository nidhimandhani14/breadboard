from sqlmodel import Field, SQLModel
from typing import Optional

# ─────────────────────────────────────────
# USER MODEL
# ─────────────────────────────────────────

class User(SQLModel, table=True):
    """
    Represents a registered user.
    Password is stored as a bcrypt hash, never plain text.
    """
    id:       Optional[int] = Field(default=None, primary_key=True)
    name:     str
    email:    str = Field(unique=True, index=True)
    password: str  # stores hashed password only

# ─────────────────────────────────────────
# EXPENSE MODEL
# ─────────────────────────────────────────

class Expense(SQLModel, table=True):
    """
    Represents a single expense record.
    user_id links each expense to its owner.
    """
    id:          Optional[int] = Field(default=None, primary_key=True)
    category:    str
    amount:      float
    description: str
    date:        str
    user_id:     int = Field(foreign_key="user.id")  # links expense to user

# ─────────────────────────────────────────
# REQUEST SCHEMAS
# ─────────────────────────────────────────

class SignupRequest(SQLModel):
    """Data expected from frontend during signup."""
    name:     str
    email:    str
    password: str

class LoginRequest(SQLModel):
    """Data expected from frontend during login."""
    email:    str
    password: str