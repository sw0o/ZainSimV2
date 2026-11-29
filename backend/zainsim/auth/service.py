from __future__ import annotations

import hashlib
import re
import secrets
import time

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..models import AuthSession, User

PH = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
DUMMY = PH.hash("not-a-real-password")


class Register(BaseModel):
    username: str = Field(min_length=3, max_length=40)
    display_name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=10, max_length=200)


class Login(BaseModel):
    username: str
    password: str


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def open_session(db: Session, user: User, resp: Response):
    token = secrets.token_urlsafe(32)
    now = time.time()
    db.add(AuthSession(user_id=user.id, token_hash=_hash(token), created_at=now, expires_at=now + config.SESSION_DAYS * 86400))
    db.commit()
    resp.set_cookie(config.COOKIE, token, httponly=True, samesite="strict", max_age=config.SESSION_DAYS * 86400, path="/")


def register(db: Session, body: Register, resp: Response) -> User:
    name = body.username.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,40}", name):
        raise HTTPException(422, "Username may contain letters, digits, dots, dashes and underscores.")
    if db.scalar(select(User).where(User.username == name)):
        raise HTTPException(409, "That username is already registered on this Mac.")
    u = User(username=name, display_name=body.display_name.strip(), password_hash=PH.hash(body.password), created_at=time.time())
    db.add(u)
    db.commit()
    open_session(db, u, resp)
    return u


def login(db: Session, body: Login, resp: Response) -> User:
    u = db.scalar(select(User).where(User.username == body.username.strip().lower()))
    now = time.time()
    if u and u.locked_until > now:
        raise HTTPException(429, "Too many failed sign-ins. Try again in a minute.")
    try:
        PH.verify(u.password_hash if u else DUMMY, body.password)
        ok = u is not None
    except VerificationError:
        ok = False
    if not ok:
        if u:
            u.failed_logins += 1
            if u.failed_logins >= 8:
                u.locked_until, u.failed_logins = now + 60, 0
            db.commit()
        raise HTTPException(401, "Username or password is incorrect.")
    u.failed_logins = 0
    if PH.check_needs_rehash(u.password_hash):
        u.password_hash = PH.hash(body.password)
    open_session(db, u, resp)
    return u


def logout(db: Session, token: str | None, resp: Response):
    if token:
        db.query(AuthSession).filter(AuthSession.token_hash == _hash(token)).delete()
        db.commit()
    resp.delete_cookie(config.COOKIE, path="/")


def current_user(db: Session = Depends(get_db), zainsim_session: str | None = Cookie(None)) -> User:
    if zainsim_session:
        s = db.scalar(select(AuthSession).where(AuthSession.token_hash == _hash(zainsim_session)))
        if s and s.expires_at > time.time():
            return db.get(User, s.user_id)
    raise HTTPException(401, "Sign in required.")
