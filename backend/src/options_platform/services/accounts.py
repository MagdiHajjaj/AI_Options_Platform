"""Local persistent accounts, hashed passwords and opaque, expiring sessions."""
import hashlib
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException, Request


@contextmanager
def database(request: Request):
    path = Path(request.app.state.settings.database_path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    try:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript('''
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL,
          password TEXT NOT NULL, created_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL
          REFERENCES users(id) ON DELETE CASCADE, expires_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS research(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL
          REFERENCES users(id) ON DELETE CASCADE, created_at INTEGER NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS ai_usage(user_id INTEGER NOT NULL REFERENCES users(id), at INTEGER NOT NULL);
        ''')
        yield db
    finally:
        db.close()


def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=1,
                            maxmem=64*1024*1024).hex()
    return f'{salt}:{digest}'


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(request: Request) -> dict:
    token = request.cookies.get('options_session')
    if not token:
        raise HTTPException(401, 'Sign in to continue.')
    with database(request) as db:
        row = db.execute('SELECT u.id,u.email FROM users u JOIN sessions s ON s.user_id=u.id '
                         'WHERE s.token_hash=? AND s.expires_at>?',
                         (token_hash(token), int(time.time()))).fetchone()
    if not row:
        raise HTTPException(401, 'Session expired. Sign in again.')
    return dict(row)


def issue_session(request, response, user_id):
    token = secrets.token_urlsafe(32)
    lifetime = 7 * 86400
    with database(request) as db:
        db.execute('DELETE FROM sessions WHERE expires_at<=?', (int(time.time()),))
        db.execute('INSERT INTO sessions VALUES(?,?,?)', (token_hash(token), user_id, int(time.time())+lifetime))
        db.commit()
    response.set_cookie('options_session', token, max_age=lifetime, httponly=True,
                        secure=request.app.state.settings.environment in ('production','staging'),
                        samesite='strict', path='/')


def limit_ai(request, user_id):
    now = int(time.time())
    with database(request) as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('DELETE FROM ai_usage WHERE at<?', (now-3600,))
        if db.execute('SELECT COUNT(*) FROM ai_usage WHERE user_id=?', (user_id,)).fetchone()[0] >= 30:
            raise HTTPException(429, 'Hourly AI research limit reached.')
        db.execute('INSERT INTO ai_usage VALUES(?,?)', (user_id, now))
        db.commit()
