from __future__ import annotations

import csv
import io
import uuid
from typing import Any

from app.utils.phone import normalize_phone


REQUIRED_FIELDS = {"name", "phone"}


def parse_leads_csv(
    file_content: bytes | str,
    org_id: uuid.UUID,
) -> dict[str, list[Any]]:
    """Parse a CSV file of leads.

    Args:
        file_content: Raw bytes or string content of the CSV file.
        org_id: Organization UUID to attach to each parsed lead.

    Returns:
        A dict with keys:
        - "leads": list of valid lead dicts
        - "errors": list of {"row": int, "error": str} dicts
    """
    if isinstance(file_content, bytes):
        file_content = file_content.decode("utf-8-sig")

    reader = csv.DictReader(io.StringIO(file_content))

    if reader.fieldnames is None:
        return {"leads": [], "errors": [{"row": 0, "error": "Empty CSV file or missing headers"}]}

    headers = {h.strip().lower() for h in reader.fieldnames if h}
    missing = REQUIRED_FIELDS - headers
    if missing:
        return {
            "leads": [],
            "errors": [{"row": 0, "error": f"Missing required columns: {', '.join(sorted(missing))}"}],
        }

    leads: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen_phones: set[str] = set()

    for row_num, raw_row in enumerate(reader, start=2):  # row 1 = header
        row = {k.strip().lower(): (v.strip() if v else "") for k, v in raw_row.items() if k}

        name = row.get("name", "")
        phone_raw = row.get("phone", "")

        if not name:
            errors.append({"row": row_num, "error": "Name is required"})
            continue

        if not phone_raw:
            errors.append({"row": row_num, "error": "Phone is required"})
            continue

        try:
            phone = normalize_phone(phone_raw)
        except ValueError as exc:
            errors.append({"row": row_num, "error": str(exc)})
            continue

        if phone in seen_phones:
            errors.append({"row": row_num, "error": f"Duplicate phone number: {phone}"})
            continue
        seen_phones.add(phone)

        leads.append(
            {
                "organization_id": org_id,
                "full_name": name,
                "phone": phone,
                "email": row.get("email") or None,
                "company": row.get("company") or None,
                "source": row.get("source") or None,
                "notes": row.get("notes") or None,
            }
        )

    return {"leads": leads, "errors": errors}
