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
def verify(password: str, hashed: str | None) -> bool:
    # OAuth-only accounts have NULL here. Argon2 encodes strings before parsing
    # the hash, so None would raise AttributeError before a verification error.
    if not hashed or not hashed.isascii():
        return False
    try: return hasher.verify(hashed, password)
    except (VerificationError, InvalidHashError): return False
def access(user_id, session_id):
    return jwt.encode({"sub":str(user_id), "sid":str(session_id), "type":"access", "iat":now(), "exp":now()+timedelta(minutes=settings().jwt_access_token_expire_minutes)}, settings().jwt_secret, algorithm="HS256")

def decode_access(value):
    """Validate cryptographic claims before database-backed session authorization.

    Reject non-string UUID claims explicitly: UUID(list/dict) otherwise raises an
    AttributeError, turning a correctly signed malformed token into HTTP 500.
    """
    import uuid
    claims = jwt.decode(value, settings().jwt_secret, algorithms=["HS256"],
                        options={"require": ["exp", "sub", "sid", "type"]})
    if claims["type"] != "access":
        raise jwt.InvalidTokenError("Incorrect token type")
    for name in ("sub", "sid"):
        if not isinstance(claims[name], str):
            raise jwt.InvalidTokenError("Invalid identifier claim")
        try:
            uuid.UUID(claims[name])
        except ValueError as exc:
            raise jwt.InvalidTokenError("Invalid identifier claim") from exc
    return claims
