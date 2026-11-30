from __future__ import annotations

import hashlib
import hmac
import pytest
from app.config import settings
from app.services.vapi_service import vapi_service
from app.utils.phone import normalize_phone, is_valid_phone


def test_vapi_webhook_signature_verification():
    secret = "test-secret-key"
    payload = b'{"type": "call-started", "callId": "test-123"}'
    valid_sig = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()

    # Temporarily set secret
    orig = settings.VAPI_WEBHOOK_SECRET
    try:
        settings.VAPI_WEBHOOK_SECRET = secret
        assert vapi_service.verify_webhook_signature(payload, valid_sig) is True
        assert vapi_service.verify_webhook_signature(payload, "invalid_sig") is False
    finally:
        settings.VAPI_WEBHOOK_SECRET = orig


def test_phone_normalization_and_validation():
    # Valid Indian numbers
    norm = normalize_phone("+91 98765 43210")
    assert norm == "+919876543210"
    assert is_valid_phone(norm) is True

    # Valid US number
    norm_us = normalize_phone("+1 415 555 2671")
    assert norm_us == "+14155552671"
    assert is_valid_phone(norm_us) is True

    # Invalid numbers
    assert is_valid_phone("123") is False
    with pytest.raises(ValueError):
        normalize_phone("not-a-number")
