from __future__ import annotations

import pytest
from app.core.security import (
    hash_password, verify_password, create_access_token, create_refresh_token, decode_token
)
from jose import JWTError


def test_password_hashing():
    pw = "SuperSecretPassword123!"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_access_and_refresh_tokens():
    data = {"sub": "user-uuid-1234", "org_id": "org-uuid-5678", "role": "admin"}
    access = create_access_token(data)
    refresh = create_refresh_token(data)

    decoded_access = decode_token(access)
    assert decoded_access["sub"] == "user-uuid-1234"
    assert decoded_access["org_id"] == "org-uuid-5678"
    assert decoded_access["type"] == "access"

    decoded_refresh = decode_token(refresh)
    assert decoded_refresh["sub"] == "user-uuid-1234"
    assert decoded_refresh["type"] == "refresh"


def test_jwt_tampered_token_fails():
    data = {"sub": "user-123"}
    token = create_access_token(data)
    tampered = token[:-4] + "fake"
    with pytest.raises(JWTError):
        decode_token(tampered)
