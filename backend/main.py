from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select
from typing import List, Optional

from database import create_db, get_session, engine
from models import User, Expense, SignupRequest
from auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user
)
from ml import detect_anomalies

# ─────────────────────────────────────────
# APP INITIALIZATION
# ─────────────────────────────────────────

app = FastAPI(title="Finance Tracker API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    create_db()

# ─────────────────────────────────────────
# AUTH ROUTES
# ─────────────────────────────────────────

@app.post("/signup")
def signup(request: SignupRequest, session: Session = Depends(get_session)):
    """
    Registers a new user.
    Checks if email already exists before creating account.
    """
    existing = session.exec(select(User).where(User.email == request.email)).first()
    if existing:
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
    form_data: OAuth2PasswordRequestForm = Depends(),
    session:   Session = Depends(get_session)
):
    """
    Logs in a user and returns a JWT access token.
    Frontend stores this token and sends it with every request.
    """
    user = session.exec(select(User).where(User.email == form_data.username)).first()
    if not user or not verify_password(form_data.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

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
    expense: Expense,
    current_user: User    = Depends(get_current_user),
    session:      Session = Depends(get_session)
):
    """
    Adds a new expense linked to the logged-in user.
    user_id is set automatically from the token.
    """
    expense.user_id = current_user.id
    session.add(expense)
    session.commit()
    session.refresh(expense)
    return expense


@app.get("/expenses")
def get_expenses(
    month: Optional[str]  = None,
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
    updated_data: Expense,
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
    expense.category = updated_data.category
    expense.amount = updated_data.amount
    expense.description = updated_data.description
    expense.date = updated_data.date
    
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