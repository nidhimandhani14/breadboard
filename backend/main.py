from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

from config import ALLOWED_ORIGINS, FRONTEND_DIR
from database import create_db, get_session
from models import User, Expense, ExpenseInput, SignupRequest
from auth import (
    check_login_allowed,
    clear_failed_logins,
    create_access_token,
    find_user,
    get_current_user,
    hash_password,
    record_failed_login,
    verify_password,
)
from ml import detect_anomalies

# ─────────────────────────────────────────
# APP INITIALIZATION
# ─────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs once when the server starts."""
    create_db()
    yield

app = FastAPI(title="Finance Tracker API", version="2.1.0", lifespan=lifespan)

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

@app.post("/signup")
def signup(request: SignupRequest, session: Session = Depends(get_session)):
    """
    Registers a new user.
    Checks if email already exists before creating account.
    """
    if find_user(session, request.email):
        raise HTTPException(status_code=400, detail="Email already registered.")

    user = User(
        name     = request.name,
        email    = request.email,
        password = hash_password(request.password)
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return {"message": "Account created successfully."}


@app.post("/login")
def login(
    request:   Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    session:   Session = Depends(get_session)
):
    """
    Logs in a user and returns a JWT access token.
    Frontend stores this token and sends it with every request.
    Five failed attempts block further tries for 15 minutes.
    """
    ip = request.client.host if request.client else "unknown"
    check_login_allowed(ip, form_data.username)

    user = find_user(session, form_data.username)
    if not user or not verify_password(form_data.password, user.password):
        record_failed_login(ip, form_data.username)
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    clear_failed_logins(ip, form_data.username)
    token = create_access_token(data={"sub": user.email})
    return {
        "access_token": token,
        "token_type":   "bearer",
        "name":         user.name
    }


@app.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    """Returns the currently logged in user's details."""
    return {"id": current_user.id, "name": current_user.name, "email": current_user.email}

# ─────────────────────────────────────────
# EXPENSE ROUTES
# ─────────────────────────────────────────

@app.post("/add-expense")
def add_expense(
    data:         ExpenseInput,
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """
    Adds a new expense linked to the logged-in user.
    user_id is set automatically from the token.
    """
    expense = Expense(**data.to_columns(), user_id=current_user.id)
    session.add(expense)
    session.commit()
    session.refresh(expense)
    return expense


@app.get("/expenses")
def get_expenses(
    month:        Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """Returns the logged-in user's expenses, optionally filtered by month."""
    query = select(Expense).where(Expense.user_id == current_user.id)
    
    if month:
        query = query.where(Expense.date.like(f"{month}%"))
        
    expenses = session.exec(query).all()
    return expenses


@app.put("/expense/{expense_id}")
def update_expense(
    expense_id:   int,
    updated_data: ExpenseInput,
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """
    Updates an existing expense only if it belongs to the logged-in user.
    """
    expense = session.get(Expense, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found.")
    
    # Ensure they own it before modifying
    if expense.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")
    
    # Update fields safely
    for column, value in updated_data.to_columns().items():
        setattr(expense, column, value)

    session.add(expense)
    session.commit()
    session.refresh(expense)
    return expense


@app.delete("/expense/{expense_id}")
def delete_expense(
    expense_id:   int,
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """
    Deletes an expense only if it belongs to the logged-in user.
    """
    expense = session.get(Expense, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found.")
    if expense.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")
    session.delete(expense)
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
    expenses    = session.exec(
        select(Expense).where(Expense.user_id == current_user.id)
    ).all()
    flagged_ids = detect_anomalies(expenses)
    return {"anomaly_ids": flagged_ids}

# ─────────────────────────────────────────
# WEBSITE
# ─────────────────────────────────────────

# Serves the frontend at http://127.0.0.1:8000. Must stay last,
# because "/" would otherwise catch the API routes above.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
