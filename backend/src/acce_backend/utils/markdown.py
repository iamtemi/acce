from __future__ import annotations

import re
from typing import Literal

SectionType = Literal["hook", "intro", "main_points", "examples", "summary", "cta", "unknown"]


def parse_sections(markdown_content: str) -> dict[SectionType, str]:
    """
    Parse markdown content into sections.

    Returns:
        Dictionary mapping section names to their content
    """
    sections: dict[SectionType, str] = {}
    current_section: SectionType = "unknown"
    current_content: list[str] = []

    lines = markdown_content.split("\n")

    for line in lines:
        # Check if this is a section header
        if line.startswith("#"):
            # Save previous section
            if current_section != "unknown" and current_content:
                sections[current_section] = "\n".join(current_content).strip()

            # Determine section type from header
            header_lower = line.lower()
            if "hook" in header_lower or "opening" in header_lower:
                current_section = "hook"
            elif "intro" in header_lower or "introduction" in header_lower or "context" in header_lower:
                current_section = "intro"
            elif "main" in header_lower or "points" in header_lower or "body" in header_lower:
                current_section = "main_points"
            elif "example" in header_lower or "case study" in header_lower:
                current_section = "examples"
            elif "summary" in header_lower or "conclusion" in header_lower or "recap" in header_lower:
                current_section = "summary"
            elif "cta" in header_lower or "call to action" in header_lower or "subscribe" in header_lower:
                current_section = "cta"
            else:
                current_section = "unknown"

            current_content = []
        else:
            current_content.append(line)

    # Save last section
    if current_section != "unknown" and current_content:
        sections[current_section] = "\n".join(current_content).strip()

    return sections


def extract_phrases(text: str, min_length: int = 3) -> list[str]:
    """
    Extract phrases (sentences or bullet points) from text.

    Args:
        text: Text to extract phrases from
        min_length: Minimum phrase length in characters

    Returns:
        List of phrases
    """
    # Split by sentences, bullets, and line breaks
    phrases = []

    # Split by line breaks first
    lines = text.split("\n")
    for line in lines:
        line = line.strip()
        if not line:
            continue

        # Remove markdown formatting
        line = re.sub(r"^[-*+]\s+", "", line)  # Remove bullet markers
        line = re.sub(r"^\d+\.\s+", "", line)  # Remove numbered list markers
        line = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)  # Remove bold
        line = re.sub(r"\*([^*]+)\*", r"\1", line)  # Remove italic
        line = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", line)  # Remove links

        if len(line) >= min_length:
            phrases.append(line)

    return phrases

