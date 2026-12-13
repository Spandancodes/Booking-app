"""Claim policy tests use a controlled clock, never a real token-expiry sleep."""
import base64
import json
import uuid
from datetime import datetime, timezone, timedelta
import jwt
import pytest
from app.core import security
from app.core.config import settings

@pytest.fixture
def clock(monkeypatch):
    fixed = datetime(2030,1,1,tzinfo=timezone.utc)
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed if tz else fixed.replace(tzinfo=None)
    fixed = FrozenDatetime(2030,1,1,tzinfo=timezone.utc)
    # Preserve datetime isinstance checks used by JWT encoding as well as decoding.
    # Both producer and verifier see the same clock. We test our helper, not wall time.
    monkeypatch.setattr(security,"now",lambda:fixed)
    monkeypatch.setattr(jwt.api_jwt,"datetime",FrozenDatetime)
    return fixed

@pytest.fixture
def claims(clock):
    return {"sub":str(uuid.uuid4()),"sid":str(uuid.uuid4()),"type":"access",
            "iat":clock,"exp":clock+timedelta(minutes=10)}

def signed(claims, secret=None):
    return jwt.encode(claims,secret or settings().jwt_secret,algorithm="HS256")


def test_generated_access_token_claims(clock):
    # Arrange: fictional UUIDs. Act: the actual token producer and decoder.
    user,session=uuid.uuid4(),uuid.uuid4()
    decoded=security.decode_access(security.access(user,session))
    # Assert: identity/session binding, type and configured lifetime are preserved.
    assert decoded["sub"]==str(user) and decoded["sid"]==str(session)
    assert decoded["type"]=="access"
    assert decoded["exp"]-decoded["iat"]==settings().jwt_access_token_expire_minutes*60


def test_expired_token_rejected(claims,clock):
    claims["exp"]=clock-timedelta(seconds=1)
    with pytest.raises(jwt.ExpiredSignatureError):
        security.decode_access(signed(claims))


def test_invalid_signature_rejected(claims):
    with pytest.raises(jwt.InvalidSignatureError):
        security.decode_access(signed(claims,"different-test-only-secret-at-least-32-characters"))


def test_payload_tampering_rejected(claims):
    token=signed(claims).split(".")
    payload=json.loads(base64.urlsafe_b64decode(token[1]+"=="))
    payload["sub"]=str(uuid.uuid4())
    token[1]=base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    with pytest.raises(jwt.InvalidSignatureError):
        security.decode_access(".".join(token))


@pytest.mark.parametrize("missing",["sub","sid","type","exp"])
def test_required_claims_rejected(claims,missing):
    del claims[missing]
    with pytest.raises(jwt.MissingRequiredClaimError):
        security.decode_access(signed(claims))


@pytest.mark.parametrize("field,value",[("sub",[]),("sid",{}),("sid",None),("sub","not-uuid"),("type","refresh")])
def test_malformed_claims_rejected_safely(claims,field,value):
    # Regression: signed dict/list session identifiers used to escape as HTTP 500.
    claims[field]=value
    with pytest.raises(jwt.InvalidTokenError):
        security.decode_access(signed(claims))
