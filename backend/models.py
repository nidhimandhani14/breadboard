import datetime as dt
import re
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, StringConstraints, field_validator
from pydantic import Field as Rule  # SQLModel has its own Field, for table columns
from sqlmodel import Field, SQLModel

# ─────────────────────────────────────────
# DATABASE TABLES
# SQLModel does not validate table classes, so these are never used
# to read request data. The request schemas below do that job.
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
# REQUEST SCHEMAS (validated by Pydantic)
# ─────────────────────────────────────────

Category = Literal[
    "Food", "Transport", "Shopping", "Entertainment",
    "Electronics", "Health", "Education", "Other",
]

EMAIL_PATTERN = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")

class ExpenseInput(BaseModel):
    """
    What the user may send when adding or editing an expense.
    id and user_id are left out on purpose: the server decides those.
    """
    category:    Category
    amount:      float = Rule(ge=0.01, le=10_000_000, allow_inf_nan=False)
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    date:        dt.date

    @field_validator("amount")
    @classmethod
    def round_to_paise(cls, value: float) -> float:
        return round(value, 2)

    def to_columns(self) -> dict:
        """The values to store. The date column is text, so the date becomes YYYY-MM-DD."""
        return {**self.model_dump(), "date": self.date.isoformat()}

class SignupRequest(BaseModel):
    """Data expected from frontend during signup."""
    name:     Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    email:    Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254)]
    password: str = Rule(min_length=6)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        if not EMAIL_PATTERN.fullmatch(value):
            raise ValueError("Please enter a valid email address.")
        return value

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        # bcrypt ignores everything after 72 bytes, so refuse instead of silently cutting
        if len(value.encode()) > 72:
            raise ValueError("Password is too long (72 bytes at most).")
        if "\0" in value:
            raise ValueError("Password contains an invalid character.")
        return value
