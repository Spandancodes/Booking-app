"""Fast tests: real Argon2 and schemas, no HTTP client or PostgreSQL connection."""
import pytest
from pydantic import ValidationError
from app.core.security import hasher, verify, digest, opaque
from app.modules.auth.schemas import Password, Register
from app.modules.institutions.schemas import Enrollment


def test_password_salts_and_plaintext_exclusion():
    # Engineering concept: hashing is one-way; random salts prevent equal passwords
    # from producing equal stored values. This does not test PostgreSQL persistence.
    password = "laboratory-password-123"
    # Arrange / Act: use the real application hasher twice, never a stub.
    first, second = hasher.hash(password), hasher.hash(password)
    # Assert: salting changes storage without changing successful verification.
    assert first.startswith("$argon2id$")
    assert first != second
    assert password not in first and password not in second
    assert verify(password, first) and verify(password, second)


def test_wrong_password_with_valid_hash():
    assert not verify("wrong", hasher.hash("laboratory-password-123"))


@pytest.mark.parametrize("stored", [
    None, "", "not-a-hash", "$argon2id$broken", "méformed",
    pytest.param("laboratory-password-123", id="matching-plaintext"),
])
def test_malformed_password_hash_fails_closed(stored):
    # Corrupted/OAuth-only records must reject credentials, not crash authentication.
    assert verify("laboratory-password-123", stored) is False


@pytest.mark.parametrize("length,valid", [(11,False),(12,True),(128,True),(129,False)])
def test_password_length_boundaries(length, valid):
    # Boundary value analysis isolates length while retaining letters and digits.
    value = "a" * (length - 1) + "1"
    if valid:
        assert Password(password=value).password == value
    else:
        with pytest.raises(ValidationError):
            Password(password=value)


@pytest.mark.parametrize("value", ["a"*12, "1"*12, " "*12])
def test_password_equivalence_partitions(value):
    with pytest.raises(ValidationError):
        Password(password=value)


@pytest.mark.parametrize("year,valid", [(1999,False),(2000,True),(2150,True),(2151,False)])
def test_graduation_year_boundaries(year, valid):
    # Test the actual academic schema; no birth-date input policy is invented.
    body = dict(education_level="undergraduate",graduation_year=year)
    if valid:
        assert Enrollment(**body).graduation_year == year
    else:
        with pytest.raises(ValidationError):
            Enrollment(**body)


def test_random_tokens_have_stable_nonplaintext_digests():
    first, second = opaque(), opaque()
    assert first != second
    assert digest(first) == digest(first)
    assert len(digest(first)) == 64 and digest(first) != digest(second)
    assert first not in digest(first)
