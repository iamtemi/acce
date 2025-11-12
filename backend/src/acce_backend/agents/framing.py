from __future__ import annotations

import json
from pathlib import Path

from loguru import logger

from acce_backend.agents.base import ArtifactWriter
from acce_backend.orchestrator.pipeline import AgentContext, AgentResult
from acce_backend.services.llm import LLMClient

llm_client = LLMClient()


class FramingAgent:
    stage_name = "framing"

    def __call__(self, context: AgentContext) -> AgentResult:
        writer = ArtifactWriter(context.artifacts_dir)

        # Load research notes
        research_path = writer.path_for("research_notes.md")
        if not research_path.exists():
            raise ValueError("Research notes not found. Run research_synthesizer stage first.")

        research_notes = research_path.read_text()
        topic = context.project["topic"]
        creator_niche = context.creator.get("profile", {}).get("niche") or "general"

        logger.info("Generating frames for topic: {}", topic)

        # Generate frames using LLM
        frames = self._generate_frames(topic, research_notes, creator_niche)
        selected_frame = frames[0] if frames else None

        payload = {
            "frames": frames,
            "selected": selected_frame,
        }

        path = writer.path_for("frames.json")
        return AgentResult(output_path=path, payload=payload)

    def _generate_frames(self, topic: str, research_notes: str, niche: str) -> list[dict[str, str | float]]:
        """Generate creative angles/frames for the content."""
        prompt = f"""Generate 3-5 creative angles (frames) for a video about: {topic}

Creator's niche: {niche}

Research summary:
{research_notes[:1500]}  # Limit length

For each frame, provide:
1. A compelling title/angle
2. A brief description of the approach
3. The emotional hook or appeal
4. Why this angle would resonate with viewers

Score each frame on:
- Resonance (0-1): How well it connects with the target audience
- Uniqueness (0-1): How fresh/different this angle is
- Engagement potential (0-1): Likely to drive clicks and watch time

Respond with JSON:
{{
    "frames": [
        {{
            "title": "Frame title",
            "description": "Brief description",
            "hook": "Emotional hook",
            "resonance": 0.85,
            "uniqueness": 0.75,
            "engagement": 0.80,
            "overall_score": 0.80
        }}
    ]
}}"""

        try:
            result = llm_client.generate_json(
                prompt,
                max_tokens=2000,
                temperature=0.8,  # Higher temperature for creativity
                system_prompt="You are a creative content strategist. Generate compelling, unique angles for video content.",
            )

            frames = result.get("frames", [])
            # Calculate overall_score if not provided
            for frame in frames:
                if "overall_score" not in frame:
                    frame["overall_score"] = (
                        frame.get("resonance", 0.5) * 0.4
                        + frame.get("uniqueness", 0.5) * 0.3
                        + frame.get("engagement", 0.5) * 0.3
                    )

            # Sort by overall_score descending
            frames.sort(key=lambda x: x.get("overall_score", 0), reverse=True)

            return frames
        except Exception as e:
            logger.error("Failed to generate frames: {}", e)
            # Fallback: single default frame
            return [
                {
                    "title": f"Explaining {topic}",
                    "description": f"A clear, educational explanation of {topic}",
                    "hook": f"Learn everything you need to know about {topic}",
                    "resonance": 0.7,
                    "uniqueness": 0.5,
                    "engagement": 0.6,
                    "overall_score": 0.6,
                }
            ]
