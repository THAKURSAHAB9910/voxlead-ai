from __future__ import annotations

import re

try:
    import phonenumbers
    from phonenumbers import NumberParseException, PhoneNumberFormat
    HAS_PHONENUMBERS = True
except ImportError:
    HAS_PHONENUMBERS = False


def normalize_phone(phone: str, default_region: str = "IN") -> str:
    """Normalize a phone number to E.164 format.

    Args:
        phone: Raw phone number string.
        default_region: ISO 3166-1 alpha-2 country code used as fallback.

    Returns:
        E.164 formatted phone string (e.g., "+919876543210").

    Raises:
        ValueError: If the phone number is invalid or cannot be parsed.
    """
    cleaned = re.sub(r"[\s\-\(\)]", "", phone.strip())
    if not cleaned:
        raise ValueError("Phone number cannot be empty")

    if HAS_PHONENUMBERS:
        try:
            parsed = phonenumbers.parse(phone, default_region)
        except NumberParseException as exc:
            raise ValueError(f"Cannot parse phone number '{phone}': {exc}") from exc

        if not phonenumbers.is_valid_number(parsed):
            raise ValueError(f"Phone number '{phone}' is not valid")

        return phonenumbers.format_number(parsed, PhoneNumberFormat.E164)
    else:
        # Fallback normalization when phonenumbers library is not locally present
        if cleaned.startswith("+"):
            digits = cleaned[1:]
        elif len(cleaned) == 10:
            cleaned = "+91" + cleaned
            digits = cleaned[1:]
        else:
            raise ValueError(f"Cannot parse phone number '{phone}' without country code")

        if not digits.isdigit() or len(digits) < 7 or len(digits) > 15:
            raise ValueError(f"Phone number '{phone}' is not valid E.164")

        return "+" + digits


def is_valid_phone(phone: str, default_region: str = "IN") -> bool:
    """Return True if the phone number is valid, False otherwise."""
    try:
        normalize_phone(phone, default_region)
        return True
    except ValueError:
        return False
