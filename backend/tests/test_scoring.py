from __future__ import annotations

import pytest
from app.services.scoring_service import scoring_engine


def test_lead_scoring_baseline():
    score, explanation = scoring_engine.calculate_score()
    assert score == 40
    assert "40/100" in explanation


def test_lead_scoring_high_intent():
    score, explanation = scoring_engine.calculate_score(
        interest_level="high",
        budget_confirmed=True,
        has_requirements=True,
        purchase_timeline="immediate",
        sentiment="positive",
    )
    # 40 (base) + 25 (high) + 20 (budget) + 10 (req) + 15 (timeline) + 10 (sentiment) = 120 -> clamped to 100
    assert score == 100
    assert "High reported interest" in explanation
    assert "Budget explicitly confirmed" in explanation


def test_lead_scoring_opted_out():
    score, explanation = scoring_engine.calculate_score(
        interest_level="high",
        opted_out=True,
    )
    assert score == 0
    assert "opted out" in explanation


def test_lead_scoring_objections_and_low_interest():
    score, explanation = scoring_engine.calculate_score(
        interest_level="low",
        has_objections=True,
        sentiment="negative",
    )
    # 40 - 10 (low) - 10 (objections) - 15 (negative) = 5
    assert score == 5
    assert "Active objections" in explanation
