from __future__ import annotations

import uuid
from datetime import timedelta

import pytest

from app.core.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_round_trip() -> None:
    password = "a-long-enough-password"
    password_hash = hash_password(password)
    assert password_hash.startswith("scrypt$")
    assert password not in password_hash
    assert verify_password(password, password_hash)
    assert not verify_password("wrong-password", password_hash)


def test_password_hashes_use_unique_salts() -> None:
    assert hash_password("same-password") != hash_password("same-password")


def test_hash_rejects_short_password() -> None:
    with pytest.raises(ValueError):
        hash_password("short")


def test_access_token_round_trip() -> None:
    subject = str(uuid.uuid4())
    token = create_access_token(subject)
    assert decode_access_token(token) == subject


def test_access_token_rejects_tampering() -> None:
    token = create_access_token(str(uuid.uuid4()))
    with pytest.raises(InvalidTokenError):
        decode_access_token(token + "x")


def test_access_token_rejects_expired() -> None:
    token = create_access_token(str(uuid.uuid4()), expires_delta=timedelta(seconds=-5))
    with pytest.raises(InvalidTokenError):
        decode_access_token(token)
