import pytest
from pydantic import ValidationError
from app.core.security import hasher,verify,digest,opaque
from app.modules.auth.schemas import Register

def test_argon2_and_tokens():
    hashed=hasher.hash("sample-password-123")
    assert hashed.startswith("$argon2id$")
    assert verify("sample-password-123",hashed)
    assert not verify("wrong",hashed)
    raw=opaque()
    assert len(digest(raw))==64 and digest(raw)!=raw

def test_password_and_privileged_registration():
    with pytest.raises(ValidationError):
        Register(email="student@example.org",first_name="A",last_name="B",password="short")
    with pytest.raises(ValidationError):
        Register(email="student@example.org",first_name="A",last_name="B",password="valid-password-123",role="platform_admin")
