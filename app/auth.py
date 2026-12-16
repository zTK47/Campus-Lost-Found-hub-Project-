#This file defines the authentication and ownership logic for the application.
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlmodel import Session

from app.accounts import get_user_by_email
from app import database as db
from app.sessions import SESSION_COOKIE, get_session

class BrowserUser:
    def __init__(self, email: str, role: str = "user"):
        self.email = email
        self.role = role

def current_user(request: Request) -> BrowserUser | None:
    token = request.cookies.get(SESSION_COOKIE)
    cookie_session = get_session(token)
    if not cookie_session:
        return None

    with Session(db.engine) as session:
        user = get_user_by_email(session, cookie_session.email)
        if not user:
            return None
        return BrowserUser(email=user.email, role=user.role)


def require_login(user: BrowserUser | None = Depends(current_user)) -> BrowserUser:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_303_SEE_OTHER,
            headers={"Location": "/login"},
        )
    return user


def is_admin(user: BrowserUser) -> bool:
    return user.role == "admin"


def require_finder_or_admin(item, user: BrowserUser) -> None:
    """Allow the original finder OR any admin."""
    if is_admin(user):
        return
    if item.finder_contact.lower() != user.email.lower():
        raise HTTPException(
            status_code=403,
            detail="Only the original finder or an admin may perform this action",
        )


def require_admin(user: BrowserUser = Depends(require_login)) -> BrowserUser:
    if not is_admin(user):
        raise HTTPException(status_code=403, detail="Admin only")
    return user

LoggedIn = Annotated[BrowserUser, Depends(require_login)]
AdminUser = Annotated[BrowserUser, Depends(require_admin)]