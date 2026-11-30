from __future__ import annotations

import uuid
import pytest
from app.models.campaign import Campaign
from app.models.customer import Customer, Lead
from app.models.organization import BusinessSettings
from app.services.vapi_service import vapi_service


def test_vapi_assistant_config_generation():
    org_id = uuid.uuid4()
    lead_id = uuid.uuid4()
    cust_id = uuid.uuid4()

    customer = Customer(
        id=cust_id,
        organization_id=org_id,
        full_name="Rajesh Patel",
        phone="+919876543210",
        email="rajesh@example.com",
    )
    lead = Lead(
        id=lead_id,
        organization_id=org_id,
        customer_id=cust_id,
        source="ad_campaign",
        consent_given=True,
    )
    biz = BusinessSettings(
        organization_id=org_id,
        company_name="Apex Realty",
        company_description="Luxury residential properties",
        language="en",
        system_prompt="Always emphasize prime location and ROI.",
    )
    camp = Campaign(
        organization_id=org_id,
        name="Penthouse Launch",
        script="Inform prospect about the limited penthouse units in South City.",
        qualification_questions=["What is your investment budget?", "Are you looking for immediate possession?"],
    )

    config = vapi_service.build_assistant_config(lead, customer, biz, camp, backend_url="http://test.voxlead.ai")

    # Verify assistant structure
    assert "Apex Realty" in config["firstMessage"]
    assert "Rajesh Patel" in config["firstMessage"]

    # Verify tools
    tool_names = [t["function"]["name"] for t in config["tools"]]
    assert "search_knowledge_base" in tool_names
    assert "qualify_lead" in tool_names
    assert "schedule_followup" in tool_names
    assert "update_lead_status" in tool_names

    # Verify system prompt contains company, script, qualification questions
    sys_content = config["model"]["messages"][0]["content"]
    assert "Apex Realty" in sys_content
    assert "Penthouse Launch" not in sys_content # name isn't there, script is
    assert "limited penthouse units in South City" in sys_content
    assert "What is your investment budget?" in sys_content
    assert "Always emphasize prime location and ROI." in sys_content
