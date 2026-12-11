import hmac
import json
import sqlite3
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field

from options_platform.schemas.options import Schema
from options_platform.services.accounts import current_user, database, issue_session, password_hash, token_hash

router = APIRouter(tags=['accounts'])


class Credentials(Schema):
    email: str = Field(min_length=3, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password: str = Field(min_length=12, max_length=128)


@router.post('/auth/register', status_code=201)
def register(body: Credentials, request: Request, response: Response):
    email = body.email.strip().lower()
    with database(request) as db:
        try:
            row = db.execute('INSERT INTO users(email,password,created_at) VALUES(?,?,?)',
                             (email, password_hash(body.password), int(time.time())))
            user_id = row.lastrowid
            db.commit()
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, 'Account could not be created. Try signing in.') from exc
    issue_session(request, response, user_id)
    return {'id': user_id, 'email': email}


@router.post('/auth/login')
def login(body: Credentials, request: Request, response: Response):
    with database(request) as db:
        row = db.execute('SELECT * FROM users WHERE email=?', (body.email.strip().lower(),)).fetchone()
    salt = row['password'].split(':')[0] if row else '0'*32
    candidate = password_hash(body.password, salt)
    if not row or not hmac.compare_digest(candidate, row['password']):
        raise HTTPException(401, 'Invalid email or password.')
    issue_session(request, response, row['id'])
    return {'id': row['id'], 'email': row['email']}


@router.get('/auth/me')
def me(user: dict = Depends(current_user)):
    return user


@router.post('/auth/logout')
def logout(request: Request, response: Response):
    token = request.cookies.get('options_session')
    if token:
        with database(request) as db:
            db.execute('DELETE FROM sessions WHERE token_hash=?', (token_hash(token),))
            db.commit()
    response.delete_cookie('options_session', path='/')
    return {'ok': True}


@router.get('/research')
def history(request: Request, user: dict = Depends(current_user)):
    with database(request) as db:
        rows = db.execute('SELECT id,created_at,payload FROM research WHERE user_id=? ORDER BY id DESC LIMIT 50',
                          (user['id'],)).fetchall()
    return [dict(id=r['id'], created_at=r['created_at'], result=json.loads(r['payload'])) for r in rows]


@router.post('/research/{research_id}/delete')
def delete_research(research_id: int, request: Request, user: dict = Depends(current_user)):
    with database(request) as db:
        result = db.execute('DELETE FROM research WHERE id=? AND user_id=?', (research_id,user['id']))
        if not result.rowcount:
            raise HTTPException(404, 'Research not found.')
        db.commit()
    return {'ok': True}
