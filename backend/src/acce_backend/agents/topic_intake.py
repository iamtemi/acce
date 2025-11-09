from __future__ import annotations

import json
from hashlib import sha256

from loguru import logger

from acce_backend.agents.base import ArtifactWriter
from acce_backend.orchestrator.pipeline import AgentContext, AgentResult
from acce_backend.services.llm import LLMClient
from acce_backend.utils.verification import VerificationLevel, get_verification_level, get_verification_requirements

llm_client = LLMClient()


class TopicIntakeAgent:
    stage_name = "topic_intake"

    def __call__(self, context: AgentContext) -> AgentResult:
        writer = ArtifactWriter(context.artifacts_dir)
        topic = context.project["topic"]

        logger.info("Processing topic intake for: {}", topic)

        # Parse and classify topic using LLM
        parsed_topic = self._parse_topic(topic)
        category = parsed_topic.get("category", "educational")
        verification_level = get_verification_level(category)
        verification_reqs = get_verification_requirements(verification_level)

        topic_hash = sha256(topic.encode("utf-8")).hexdigest()

        payload = {
            "selected_topic": topic,
            "topic_hash": topic_hash,
            "parsed": parsed_topic,
            "category": category,
            "verification_level": verification_level,
            "verification_requirements": verification_reqs,
        }

        logger.info(
            "Topic classified as category={} verification_level={}",
            category,
            verification_level,
        )

        path = writer.path_for("selected_topic.json")
        return AgentResult(output_path=path, payload=payload)

    def _parse_topic(self, topic: str) -> dict[str, str | list[str]]:
        """
        Parse topic to extract keywords, intent, jurisdiction, and category.

        Returns:
            Dictionary with parsed topic information
        """
        prompt = f"""Analyze the following topic and extract structured information:

Topic: {topic}

Extract:
1. Keywords: List 3-5 key terms
2. Intent: One of: explain, compare, debunk, tutorial, news, opinion
3. Jurisdiction: Geographic/legal context (e.g., "US", "UK", "global", or null)
4. Category: One of: legal, financial, medical, health, scientific, news, current_events, educational, how_to, opinion, commentary, entertainment
5. Expanded query: A more detailed search query for research

Respond with JSON only:
{{
    "keywords": ["term1", "term2", ...],
    "intent": "explain",
    "jurisdiction": "US",
    "category": "educational",
    "expanded_query": "detailed query here"
}}"""

        try:
            parsed = llm_client.generate_json(
                prompt,
                max_tokens=512,
                temperature=0.3,  # Lower temperature for more consistent classification
                system_prompt="You are a topic analysis expert. Extract structured information accurately.",
            )

            # Validate required fields
            required_fields = ["keywords", "intent", "category", "expanded_query"]
            for field in required_fields:
                if field not in parsed:
                    logger.warning("Missing field {} in parsed topic, using defaults", field)
                    if field == "keywords":
                        parsed[field] = topic.split()[:5]
                    elif field == "intent":
                        parsed[field] = "explain"
                    elif field == "category":
                        parsed[field] = "educational"
                    elif field == "expanded_query":
                        parsed[field] = topic

            return parsed
        except Exception as e:
            logger.error("Failed to parse topic with LLM: {}", e)
            # Fallback to basic parsing
            return {
                "keywords": topic.split()[:5],
                "intent": "explain",
                "jurisdiction": None,
                "category": "educational",
                "expanded_query": topic,
            }
