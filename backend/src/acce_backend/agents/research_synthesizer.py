from __future__ import annotations

import json
from pathlib import Path

from loguru import logger

from acce_backend.agents.base import ArtifactWriter
from acce_backend.orchestrator.pipeline import AgentContext, AgentResult
from acce_backend.services.llm import LLMClient

llm_client = LLMClient()


class ResearchSynthesizerAgent:
    stage_name = "research_synthesizing"

    def __call__(self, context: AgentContext) -> AgentResult:
        writer = ArtifactWriter(context.artifacts_dir)

        # Load topic intake and research collector outputs
        topic_intake_path = writer.path_for("selected_topic.json")
        raw_research_path = writer.path_for("raw_research.json")

        if not topic_intake_path.exists():
            raise ValueError("Topic intake output not found")
        if not raw_research_path.exists():
            raise ValueError("Raw research output not found")

        topic_data = json.loads(topic_intake_path.read_text())
        research_data = json.loads(raw_research_path.read_text())

        topic = research_data.get("topic", context.project["topic"])
        sources = research_data.get("sources", [])
        verification_level = research_data.get("verification_level", "medium")
        verification_reqs = topic_data.get("verification_requirements", {})

        logger.info("Synthesizing {} sources for topic: {}", len(sources), topic)

        if not sources:
            logger.warning("No sources found, generating minimal research notes")
            themes = []
            verification_notes = ["Warning: No sources available for verification"]
        else:
            # Synthesize research using LLM
            themes = self._synthesize_themes(topic, sources)
            verification_notes = self._verify_sources(sources, verification_reqs, verification_level)

        # Generate markdown output
        markdown = self._generate_markdown(topic, themes, sources, verification_notes)

        path = writer.path_for("research_notes.md")
        return AgentResult(output_path=path, payload=markdown)

    def _synthesize_themes(self, topic: str, sources: list[dict[str, str]]) -> list[dict[str, str]]:
        """Use LLM to synthesize research into themes and talking points."""
        sources_text = "\n\n".join(
            [
                f"Source {i+1}: {s.get('title', 'Untitled')}\nURL: {s.get('url', 'N/A')}\nSummary: {s.get('summary', '')[:300]}"
                for i, s in enumerate(sources)
            ]
        )

        prompt = f"""Analyze the following research sources for the topic: {topic}

Sources:
{sources_text}

Task:
1. Identify 3-5 key themes or talking points from the research
2. For each theme, extract the main facts and insights
3. Remove duplicate information across sources
4. Group related facts together

Respond with JSON:
{{
    "themes": [
        {{
            "title": "Theme name",
            "key_points": ["point 1", "point 2", ...],
            "supporting_sources": [1, 2],  // indices of sources
            "confidence": "high|medium|low"
        }}
    ]
}}"""

        try:
            result = llm_client.generate_json(
                prompt,
                max_tokens=2000,
                temperature=0.5,
                system_prompt="You are a research analyst. Synthesize information accurately and group related facts.",
            )
            themes = result.get("themes", [])
            if isinstance(themes, list):
                for theme in themes:
                    indices = theme.get("supporting_sources")
                    if isinstance(indices, list):
                        normalized: list[int] = []
                        for idx in indices:
                            if isinstance(idx, int):
                                normalized_idx = idx - 1 if idx > 0 else idx
                                if 0 <= normalized_idx < len(sources):
                                    normalized.append(normalized_idx)
                        theme["supporting_sources"] = normalized
            return themes
        except Exception as e:
            logger.error("Failed to synthesize themes: {}", e)
            # Fallback: create basic themes from sources
            return [
                {
                    "title": f"Key Insight {i+1}",
                    "key_points": [s.get("summary", "")[:200] for s in sources[i : i + 1]],
                    "supporting_sources": [i],
                    "confidence": "medium",
                }
                for i in range(min(3, len(sources)))
            ]

    def _verify_sources(
        self, sources: list[dict[str, str]], verification_reqs: dict, verification_level: str
    ) -> list[str]:
        """Perform verification pass on sources."""
        notes = []
        min_sources = verification_reqs.get("min_sources", 2)
        required_types = verification_reqs.get("required_source_types", [])

        # Check source count
        if len(sources) < min_sources:
            notes.append(
                f"WARNING: Only {len(sources)} sources found, need {min_sources} for {verification_level} verification"
            )

        # Check source types
        if required_types:
            source_types = [s.get("source_type", "").lower() for s in sources]
            found_types = set()
            for req_type in required_types:
                if any(req_type.lower() in st for st in source_types):
                    found_types.add(req_type)

            missing_types = set(required_types) - found_types
            if missing_types:
                notes.append(f"WARNING: Missing required source types: {', '.join(missing_types)}")

        # Check for URLs
        sources_with_urls = [s for s in sources if s.get("url")]
        if len(sources_with_urls) < len(sources):
            notes.append(f"WARNING: {len(sources) - len(sources_with_urls)} sources missing URLs")

        # Human review flag
        if verification_reqs.get("human_review_required", False):
            notes.append("FLAG: Human review required for critical verification level")

        if not notes:
            notes.append(f"✓ Verification passed: {len(sources)} sources meet {verification_level} requirements")

        return notes

    def _generate_markdown(
        self, topic: str, themes: list[dict], sources: list[dict], verification_notes: list[str]
    ) -> str:
        """Generate markdown research notes."""
        lines = [f"# Research Notes: {topic}", ""]

        # Verification status
        lines.append("## Verification Status")
        for note in verification_notes:
            lines.append(f"- {note}")
        lines.append("")

        # Themes
        lines.append("## Key Themes and Talking Points")
        for i, theme in enumerate(themes, 1):
            lines.append(f"### {i}. {theme.get('title', f'Theme {i}')}")
            lines.append(f"**Confidence:** {theme.get('confidence', 'medium')}")
            lines.append("")
            lines.append("**Key Points:**")
            for point in theme.get("key_points", []):
                lines.append(f"- {point}")
            lines.append("")

            # Source citations
            source_indices = theme.get("supporting_sources", [])
            if source_indices:
                lines.append("**Sources:**")
                for idx in source_indices:
                    if 0 <= idx < len(sources):
                        src = sources[idx]
                        url = src.get("url", "")
                        title = src.get("title", f"Source {idx+1}")
                        if url:
                            lines.append(f"- [{title}]({url})")
                        else:
                            lines.append(f"- {title}")
                lines.append("")

        # All sources
        lines.append("## All Sources")
        for i, source in enumerate(sources, 1):
            lines.append(f"### Source {i}: {source.get('title', 'Untitled')}")
            if source.get("url"):
                lines.append(f"**URL:** {source['url']}")
            lines.append(f"**Type:** {source.get('source_type', 'unknown')}")
            if source.get("summary"):
                lines.append(f"**Summary:** {source['summary'][:300]}")
            lines.append("")

        return "\n".join(lines)
