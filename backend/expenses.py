"""
Finding and changing expenses. The normal forms and the AI chat both use these,
so the rules can't drift apart. The caller commits.
"""
from datetime import date
from typing import List, Optional

from fastapi import HTTPException
from sqlmodel import Session, col, func, select

from models import Expense, ExpenseInput


def find(session: Session, user_id: int, start: Optional[date] = None, end: Optional[date] = None,
         category: Optional[str] = None, text: Optional[str] = None) -> List[Expense]:
    """One user's expenses, oldest entry first."""
    query = select(Expense).where(Expense.user_id == user_id)
    if start:
        query = query.where(Expense.date >= start)
    if end:
        query = query.where(Expense.date <= end)
    if category:
        query = query.where(Expense.category == category)
    if text:
        query = query.where(func.lower(col(Expense.description)).contains(text.lower(), autoescape=True))
    # PostgreSQL returns rows in any order unless asked
    return list(session.exec(query.order_by(Expense.id)).all())


def get_own(session: Session, user_id: int, expense_id: int, lock: bool = False) -> Expense:
    """One expense, only if it belongs to this user. lock makes other changes to it wait."""
    expense = session.get(Expense, expense_id, with_for_update=lock)
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found.")
    if expense.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized.")
    return expense


def add(session: Session, user_id: int, data: ExpenseInput) -> Expense:
    expense = Expense(**data.model_dump(), user_id=user_id)
    session.add(expense)
    return expense


def update(session: Session, expense: Expense, data: ExpenseInput):
    for column, value in data.model_dump().items():
        setattr(expense, column, value)
    session.add(expense)
