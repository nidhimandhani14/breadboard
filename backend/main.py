from calendar import monthrange
from datetime import date
from typing import Annotated, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

import agent
import expenses
from config import ALLOWED_ORIGINS, FRONTEND_DIR, ONLINE
from database import get_session
from models import User, ChatRequest, ExpenseInput, ExpenseOutput, RefreshRequest, SignupRequest
from auth import (
    check_allowed,
    clear_failures,
    create_access_token,
    create_invite,
    end_session,
    find_user,
    get_current_user,
    hash_password,
    is_owner,
    record_failure,
    replace_refresh_token,
    require_owner,
    start_session,
    use_invite,
    verify_password,
)
from ml import detect_anomalies

# ─────────────────────────────────────────
# APP INITIALIZATION
# ─────────────────────────────────────────

app = FastAPI(
    title="Finance Tracker API",
    version="3.0.0",
    # The API docs (/docs, /redoc) work on your own computer only
    openapi_url=None if ONLINE else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    # Any port on this computer, so tools like VS Code Live Server keep working
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(RequestValidationError)
def readable_validation_error(request: Request, exc: RequestValidationError):
    """Turns FastAPI's detailed error list into one sentence the frontend can show."""
    error   = exc.errors()[0]
    field   = str(error["loc"][-1])
    message = error["msg"].removeprefix("Value error, ")
    return JSONResponse(status_code=422, content={"detail": f"{field}: {message}"})

# ─────────────────────────────────────────
# AUTH ROUTES
# ─────────────────────────────────────────

def client_ip(request: Request) -> str:
    """
    The visitor's address, for the login and signup limits.
    Online, visitors come through Cloudflare and then Render. Cloudflare sets
    CF-Connecting-IP itself, so visitors can't fake it. They can fake X-Forwarded-For.
    """
    if ONLINE and (ip := request.headers.get("cf-connecting-ip")):
        return ip
    return request.client.host if request.client else "unknown"

@app.get("/health")
def health():
    """Render calls this every few seconds. It skips the database, so Neon can sleep."""
    return {"status": "ok"}
@app.post("/signup")
def signup(data: SignupRequest, request: Request, session: Session = Depends(get_session)):
    """
    Registers a new user, who needs an invite code.
    Five wrong codes block further tries for 15 minutes.
    """
    ip = client_ip(request)
    check_allowed(ip, "signup")
    # Checked first, so people without a code can't find out who has an account
    if not use_invite(session, data.invite_code):
        record_failure(ip, "signup")
        raise HTTPException(status_code=400, detail="This invite code is wrong, expired or already used.")

    if find_user(session, data.email):
        raise HTTPException(status_code=400, detail="Email already registered.")

    user = User(
        name     = data.name,
        email    = data.email,
        password = hash_password(data.password)
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:  # someone signed up with this email a moment ago
        raise HTTPException(status_code=400, detail="Email already registered.")
    return {"message": "Account created successfully."}


@app.post("/login")
def login(
    request:   Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    session:   Session = Depends(get_session)
):
    """
    Logs in a user and returns two tokens. The access token is sent with every
    request. The refresh token gets a new access token every 30 minutes.
    Five failed attempts block further tries for 15 minutes.
    """
    ip = client_ip(request)
    check_allowed(ip, form_data.username)

    user = find_user(session, form_data.username)
    if not user or not verify_password(form_data.password, user.password):
        record_failure(ip, form_data.username)
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    clear_failures(ip, form_data.username)
    refresh_token = start_session(session, user)
    return {
        "access_token":  create_access_token(data={"sub": user.email}),
        "refresh_token": refresh_token,
        "token_type":    "bearer",
        "name":          user.name
    }


@app.post("/refresh")
def refresh(data: RefreshRequest, session: Session = Depends(get_session)):
    """Swaps a refresh token for a new access token and a new refresh token."""
    result = replace_refresh_token(session, data.refresh_token)
    if result is None:
        raise HTTPException(status_code=401, detail="Please log in again.")
    user, new_token = result
    return {
        "access_token":  create_access_token(data={"sub": user.email}),
        "refresh_token": new_token,
        "token_type":    "bearer"
    }


@app.post("/logout")
def logout(data: RefreshRequest, session: Session = Depends(get_session)):
    """Cancels the refresh token, so it can't be used again."""
    end_session(session, data.refresh_token)
    return {"message": "Logged out."}


@app.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    """Returns the currently logged in user's details."""
    return {
        "id":       current_user.id,
        "name":     current_user.name,
        "email":    current_user.email,
        "is_owner": is_owner(current_user),
        "ai_available": agent.available(current_user)
    }


@app.post("/invites")
def invite_friend(owner: User = Depends(require_owner), session: Session = Depends(get_session)):
    """Creates an invite code for one friend. Owner only. The code is shown this one time."""
    days = 7
    return {"code": create_invite(session, days), "days": days}

# ─────────────────────────────────────────
# EXPENSE ROUTES
# ─────────────────────────────────────────

# The largest id the database column can hold
RowId = Annotated[int, Path(ge=1, le=2**31 - 1)]

@app.post("/add-expense", response_model=ExpenseOutput)
def add_expense(
    data:         ExpenseInput,
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """
    Adds a new expense linked to the logged-in user.
    user_id is set automatically from the token.
    """
    expense = expenses.add(session, current_user.id, data)
    session.commit()
    session.refresh(expense)
    return expense


@app.get("/expenses", response_model=List[ExpenseOutput])
def get_expenses(
    month:        Optional[str] = Query(default=None, pattern=r"^[1-9][0-9]{3}-(0[1-9]|1[0-2])$"),
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """Returns the logged-in user's expenses, optionally filtered by month."""
    start = end = None
    if month:
        year, number = map(int, month.split("-"))
        start, end   = date(year, number, 1), date(year, number, monthrange(year, number)[1])
    return expenses.find(session, current_user.id, start, end)


@app.put("/expense/{expense_id}", response_model=ExpenseOutput)
def update_expense(
    expense_id:   RowId,
    updated_data: ExpenseInput,
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """
    Updates an existing expense only if it belongs to the logged-in user.
    """
    expense = expenses.get_own(session, current_user.id, expense_id)
    expenses.update(session, expense, updated_data)
    session.commit()
    session.refresh(expense)
    return expense


@app.delete("/expense/{expense_id}")
def delete_expense(
    expense_id:   RowId,
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """
    Deletes an expense only if it belongs to the logged-in user.
    """
    session.delete(expenses.get_own(session, current_user.id, expense_id))
    session.commit()
    return {"message": "Expense deleted successfully."}


@app.get("/anomalies")
def get_anomalies(
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """
    Runs anomaly detection only on the logged-in user's expenses.
    """
    flagged_ids = detect_anomalies(expenses.find(session, current_user.id))
    return {"anomaly_ids": flagged_ids}

# ─────────────────────────────────────────
# AI CHAT ROUTES
# ─────────────────────────────────────────

@app.post("/chat")
def chat(
    data:         ChatRequest,
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """Answers one chat message. It can suggest changes, but never makes them."""
    if not agent.available(current_user):
        raise HTTPException(status_code=403, detail="The AI chat is not available for this account.")
    user_id = current_user.id
    agent.count_message(session, user_id)
    return agent.chat(session, user_id, data.message, [(line.who, line.text) for line in data.history])


@app.post("/proposals/{proposal_id}/confirm")
def confirm_proposal(
    proposal_id:  RowId,
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """Makes the change that the user saw on a card. The AI is not involved."""
    return {"message": agent.confirm(session, current_user.id, proposal_id)}


@app.post("/proposals/{proposal_id}/cancel")
def cancel_proposal(
    proposal_id:  RowId,
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    agent.cancel(session, current_user.id, proposal_id)
    return {"message": "Cancelled. Nothing was changed."}

# ─────────────────────────────────────────
# WEBSITE
# ─────────────────────────────────────────

class Website(StaticFiles):
    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        # Browsers must check for a newer file each time, or phones keep old pages after an update
        response.headers["Cache-Control"] = "no-cache"
        return response

# Serves the frontend at http://127.0.0.1:8000. Must stay last,
# because "/" would otherwise catch the API routes above.
app.mount("/", Website(directory=FRONTEND_DIR, html=True), name="frontend")
