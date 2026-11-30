from __future__ import annotations

from typing import Optional


class LeadScoringEngine:
    """
    Transparent, explainable lead scoring engine based on customer signals.
    Does not pretend to be a black-box predictive model.
    """

    @classmethod
    def calculate_score(
        cls,
        interest_level: Optional[str] = None,
        budget_confirmed: bool = False,
        has_requirements: bool = False,
        purchase_timeline: Optional[str] = None,
        has_objections: bool = False,
        sentiment: Optional[str] = None,
        opted_out: bool = False,
    ) -> tuple[int, str]:
        """
        Calculate score (0-100) and provide a plain-text breakdown.
        """
        if opted_out:
            return 0, "Lead opted out of communications."

        score = 40  # Baseline for an engaged contact
        reasons = []

        # Interest level
        if interest_level:
            level = interest_level.lower()
            if level == "high":
                score += 25
                reasons.append("+25: High reported interest")
            elif level == "medium":
                score += 15
                reasons.append("+15: Medium reported interest")
            elif level == "low":
                score -= 10
                reasons.append("-10: Low reported interest")
            elif level == "none":
                score -= 30
                reasons.append("-30: No expressed interest")

        # Budget
        if budget_confirmed:
            score += 20
            reasons.append("+20: Budget explicitly confirmed")

        # Requirements
        if has_requirements:
            score += 10
            reasons.append("+10: Clear requirements stated")

        # Purchase timeline
        if purchase_timeline:
            tl = purchase_timeline.lower()
            if any(w in tl for w in ["immediate", "now", "today", "week", "1 month"]):
                score += 15
                reasons.append("+15: Immediate or near-term timeline")
            elif any(w in tl for w in ["quarter", "3 months", "soon"]):
                score += 5
                reasons.append("+5: Medium-term purchase timeline")
            elif any(w in tl for w in ["next year", "future", "uncertain", "exploring"]):
                score -= 10
                reasons.append("-10: Long or uncertain timeline")

        # Sentiment
        if sentiment:
            s = sentiment.lower()
            if s == "positive":
                score += 10
                reasons.append("+10: Positive conversational sentiment")
            elif s == "negative":
                score -= 15
                reasons.append("-15: Negative conversational sentiment")

        # Objections
        if has_objections:
            score -= 10
            reasons.append("-10: Active objections noted")

        # Clamp between 0 and 100
        final_score = max(0, min(100, score))
        explanation = "; ".join(reasons) if reasons else "Baseline score assigned."

        return final_score, f"Score: {final_score}/100. Factors: {explanation}"


scoring_engine = LeadScoringEngine()
