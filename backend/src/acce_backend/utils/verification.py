from __future__ import annotations

from typing import Literal

VerificationLevel = Literal["critical", "high", "medium", "low"]

# Topic category to verification level mapping
TOPIC_CATEGORY_VERIFICATION: dict[str, VerificationLevel] = {
    "legal": "critical",
    "financial": "critical",
    "medical": "critical",
    "health": "critical",
    "scientific": "high",
    "news": "medium",
    "current_events": "medium",
    "educational": "medium",
    "how_to": "medium",
    "opinion": "low",
    "commentary": "low",
    "entertainment": "low",
}

# Verification level requirements
VERIFICATION_REQUIREMENTS: dict[VerificationLevel, dict[str, int | list[str]]] = {
    "critical": {
        "min_sources": 3,
        "required_source_types": ["government", "legal_document", "academic", "medical_journal", "health_org"],
        "human_review_required": True,
    },
    "high": {
        "min_sources": 2,
        "required_source_types": ["academic", "peer_reviewed", "expert"],
        "human_review_required": False,
    },
    "medium": {
        "min_sources": 2,
        "required_source_types": ["expert", "verified_guide", "news"],
        "human_review_required": False,
    },
    "low": {
        "min_sources": 1,
        "required_source_types": [],
        "human_review_required": False,
    },
}


def get_verification_level(category: str) -> VerificationLevel:
    """Get verification level for a topic category."""
    return TOPIC_CATEGORY_VERIFICATION.get(category.lower(), "medium")


def get_verification_requirements(level: VerificationLevel) -> dict[str, int | list[str] | bool]:
    """Get verification requirements for a verification level."""
    return VERIFICATION_REQUIREMENTS.get(level, VERIFICATION_REQUIREMENTS["medium"])

