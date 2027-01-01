import datetime as dt
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, List, Literal, Optional

from pydantic import AfterValidator, BaseModel, StringConstraints, field_validator
from pydantic import Field as Rule  # SQLModel has its own Field, for table columns
from sqlalchemy import JSON, DateTime, Index, func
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
    email:    str
    password: str  # stores hashed password only

# The database itself refuses a second account whose email differs only in capital letters
Index("ix_user_email_lower", func.lower(User.email), unique=True)

class Expense(SQLModel, table=True):
    """
    Represents a single expense record.
    user_id links each expense to its owner.
    """
    id:          Optional[int] = Field(default=None, primary_key=True)
    category:    str
    amount:      Decimal = Field(max_digits=12, decimal_places=2)  # exact, unlike float
    description: str
    date:        dt.date
    user_id:     int = Field(foreign_key="user.id", index=True)  # links expense to user

class Invite(SQLModel, table=True):
    """
    Lets one person sign up. Only a hash of the code is stored,
    so reading the database doesn't reveal working codes.
    """
    id:         Optional[int] = Field(default=None, primary_key=True)
    code_hash:  str = Field(unique=True, index=True)
    expires_at: dt.datetime = Field(sa_type=DateTime(timezone=True))
    used_at:    Optional[dt.datetime] = Field(default=None, sa_type=DateTime(timezone=True))

class LoginSession(SQLModel, table=True):
    """
    One logged-in device. Its refresh token is replaced on each use,
    and only hashes are stored.
    """
    id:            Optional[int] = Field(default=None, primary_key=True)
    user_id:       int = Field(foreign_key="user.id", index=True)
    token_hash:    str = Field(unique=True, index=True)
    previous_hash: Optional[str] = Field(default=None, index=True)
    replaced_at:   Optional[dt.datetime] = Field(default=None, sa_type=DateTime(timezone=True))
    expires_at:    dt.datetime = Field(sa_type=DateTime(timezone=True))

class Proposal(SQLModel, table=True):
    """
    A change the AI suggested, waiting for the user to tap Confirm.
    The row is deleted when it is used, so it can't work twice.
    """
    id:         Optional[int] = Field(default=None, primary_key=True)
    user_id:    int = Field(foreign_key="user.id", index=True)
    action:     str  # add, edit or delete
    expense_id: Optional[int] = None             # for edit and delete
    before:     Optional[dict] = Field(default=None, sa_type=JSON)  # the expense when the card was made
    after:      Optional[dict] = Field(default=None, sa_type=JSON)  # the new values
    expires_at: dt.datetime = Field(sa_type=DateTime(timezone=True))

class AiUsage(SQLModel, table=True):
    """How many AI messages were sent on one day in India. Messages themselves are not saved."""
    day:   dt.date = Field(primary_key=True)
    who:   str = Field(primary_key=True)  # a user's id, or "all" for everyone together
    count: int

# ─────────────────────────────────────────
# REQUEST SCHEMAS (validated by Pydantic)
# ─────────────────────────────────────────

Category = Literal[
    "Food", "Transport", "Shopping", "Entertainment",
    "Electronics", "Health", "Education", "Other",
]

# India is always 5:30 ahead of UTC (no summer time). A fixed offset also works on
# Windows, where Python doesn't come with a list of time zones.
INDIA = dt.timezone(dt.timedelta(hours=5, minutes=30))

def today_in_india(now: Optional[dt.datetime] = None) -> dt.date:
    """Render's clock is on UTC, where it is still "yesterday" until 5:30 AM in India."""
    return (now or dt.datetime.now(dt.timezone.utc)).astimezone(INDIA).date()

def _no_nul(value: str) -> str:
    # PostgreSQL can't store this invisible character
    if "\0" in value:
        raise ValueError("This text contains an invalid character.")
    return value

NoNul = AfterValidator(_no_nul)

EMAIL_PATTERN = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")

class ExpenseInput(BaseModel):
    """
    What the user may send when adding or editing an expense.
    id and user_id are left out on purpose: the server decides those.
    """
    category:    Category
    amount:      Decimal = Rule(ge=Decimal("0.01"), le=10_000_000, allow_inf_nan=False)
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200), NoNul]
    date:        dt.date

    @field_validator("amount")
    @classmethod
    def round_to_paise(cls, value: Decimal) -> Decimal:
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @field_validator("date")
    @classmethod
    def no_future_dates(cls, value: dt.date) -> dt.date:
        if value > today_in_india():
            raise ValueError("can't be in the future.")
        return value

class ExpenseOutput(BaseModel):
    """What the API sends back. The amount is a plain number, as the charts and totals expect."""
    id:          int
    category:    str
    amount:      float
    description: str
    date:        dt.date
    user_id:     int

class ChatLine(BaseModel):
    who:  Literal["user", "ai"]
    text: Annotated[str, StringConstraints(max_length=1000), NoNul]

class ChatRequest(BaseModel):
    """A message, plus the lines before it. Chats aren't saved, so the page sends them along."""
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500), NoNul]
    history: List[ChatLine] = Rule(default=[], max_length=10)

class RefreshRequest(BaseModel):
    refresh_token: str = Rule(max_length=200)

class SignupRequest(BaseModel):
    """Data expected from frontend during signup."""
    name:     Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100), NoNul]
    email:    Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254), NoNul]
    password: str = Rule(min_length=6)
    invite_code: str = Rule(max_length=50)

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
