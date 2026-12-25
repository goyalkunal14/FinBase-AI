"""Account authentication for the same-origin FinBase application.
Passwords use salted scrypt; only hashes of opaque session tokens are stored.
SQLite is suitable for a single-instance demo; mount durable storage for production.
"""
from __future__ import annotations
import hashlib, hmac, re, secrets, sqlite3, threading, time, os
from collections import defaultdict, deque
from pathlib import Path
from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, Field

COOKIE = "finbase_session"
SESSION_TTL = 7 * 24 * 60 * 60
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+\Z")

class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

class Signup(Credentials):
    name: str = Field(min_length=2, max_length=80)


def password_hash(password, salt):
    return hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2**14, r=8, p=1, dklen=32).hex()


def token_hash(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


class AuthStore:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS users (
              id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
              salt TEXT NOT NULL, password_hash TEXT NOT NULL, created_at INTEGER NOT NULL);
              CREATE TABLE IF NOT EXISTS sessions (
              token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
              expires_at INTEGER NOT NULL);
              CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires_at);''')
        self.dummy_salt = secrets.token_bytes(16)
        self.dummy_hash = password_hash('not-a-valid-password', self.dummy_salt)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        return db

    def create(self, data: Signup):
        email, name = data.email.strip().lower(), ' '.join(data.name.split())
        if not EMAIL.fullmatch(email): raise HTTPException(400, 'Enter a valid email address.')
        if len(name) < 2: raise HTTPException(400, 'Enter your name.')
        if len(data.password) < 10: raise HTTPException(400, 'Use a password with at least 10 characters.')
        uid, salt = secrets.token_hex(16), secrets.token_bytes(16)
        try:
            with self.connect() as db:
                db.execute('INSERT INTO users VALUES (?,?,?,?,?,?)', (uid,email,name,salt.hex(),password_hash(data.password,salt),int(time.time())))
        except sqlite3.IntegrityError:
            raise HTTPException(409, 'Could not create an account. Try signing in or use another email.')
        return {'id':uid, 'email':email, 'name':name}

    def verify(self, data: Credentials):
        with self.connect() as db:
            row = db.execute('SELECT * FROM users WHERE email=?',(data.email.strip().lower(),)).fetchone()
        salt = bytes.fromhex(row['salt']) if row else self.dummy_salt
        expected = row['password_hash'] if row else self.dummy_hash
        valid = hmac.compare_digest(password_hash(data.password,salt), expected)
        if not row or not valid: raise HTTPException(401, 'Incorrect email or password.')
        return {key:row[key] for key in ('id','email','name')}

    def issue(self, user, request: Request, response: Response):
        self.revoke(request)
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with self.connect() as db:
            db.execute('DELETE FROM sessions WHERE expires_at<=?',(now,))
            db.execute('INSERT INTO sessions VALUES (?,?,?)',(token_hash(token),user['id'],now+SESSION_TTL))
        secure = os.getenv('COOKIE_SECURE','').lower() in ('true','1','yes') or os.getenv('RENDER','').lower() in ('true','1','yes') or request.url.scheme == 'https'
        response.set_cookie(COOKIE,token,max_age=SESSION_TTL,httponly=True,secure=secure,samesite='strict',path='/')

    def user(self, request: Request):
        token = request.cookies.get(COOKIE,'')
        if not token or len(token)>100: return None
        with self.connect() as db:
            row = db.execute('SELECT u.id,u.email,u.name FROM users u JOIN sessions s ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?',(token_hash(token),int(time.time()))).fetchone()
        return dict(row) if row else None

    def revoke(self, request: Request):
        token = request.cookies.get(COOKIE,'')
        if token and len(token)<=100:
            with self.connect() as db: db.execute('DELETE FROM sessions WHERE token_hash=?',(token_hash(token),))


class RateLimit:
    """Bounded process-local rolling windows, useful for low-traffic demos."""
    def __init__(self):
        self.entries = defaultdict(deque)
        self.lock = threading.Lock()
    def allow(self, key, limit, window):
        now = time.monotonic()
        with self.lock:
            if len(self.entries)>=10000:
                for old, q in list(self.entries.items()):
                    if not q or now-q[-1]>3600: self.entries.pop(old,None)
                if len(self.entries)>=10000 and key not in self.entries: return False
            q=self.entries[key]
            while q and now-q[0]>=window: q.popleft()
            if len(q)>=limit: return False
            q.append(now)
            return True
