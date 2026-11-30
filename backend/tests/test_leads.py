from __future__ import annotations

import uuid
import pytest
from app.utils.csv_parser import parse_leads_csv


def test_csv_parser_valid_and_duplicate():
    csv_content = (
        "name,phone,email,company\n"
        "Alice Smith,+919876543210,alice@example.com,Acme\n"
        "Bob Jones,+919876543211,bob@example.com,Beta\n"
        "Duplicate Alice,+919876543210,dup@example.com,DupCorp\n"
        ",+919876543212,noname@example.com,NoNameCorp\n"
    ).encode("utf-8")

    org_id = uuid.uuid4()
    result = parse_leads_csv(csv_content, org_id)
    parsed_rows = result["leads"]
    errors = result["errors"]

    # 2 valid rows (Alice, Bob)
    assert len(parsed_rows) == 2
    assert parsed_rows[0]["full_name"] == "Alice Smith"
    assert parsed_rows[1]["full_name"] == "Bob Jones"

    # Errors should capture duplicate phone and missing name
    assert len(errors) == 2
    assert any("Duplicate" in e["error"] for e in errors)
    assert any("Name" in e["error"] for e in errors)
