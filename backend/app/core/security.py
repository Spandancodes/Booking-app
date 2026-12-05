import hashlib, secrets
from datetime import datetime, timezone, timedelta
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
import jwt
from app.core.config import settings
hasher = PasswordHasher()
def now(): return datetime.now(timezone.utc)
def digest(value): return hashlib.sha256(value.encode()).hexdigest()
def opaque(): return secrets.token_urlsafe(48)
def verify(password, hashed):
    try: return hasher.verify(hashed, password)
    except (VerificationError, InvalidHashError, TypeError): return False
def access(user_id, session_id):
    return jwt.encode({"sub":str(user_id), "sid":str(session_id), "type":"access", "iat":now(), "exp":now()+timedelta(minutes=settings().jwt_access_token_expire_minutes)}, settings().jwt_secret, algorithm="HS256")
