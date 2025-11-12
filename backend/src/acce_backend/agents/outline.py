from __future__ import annotations

import json
from pathlib import Path

from loguru import logger

from acce_backend.agents.base import ArtifactWriter
from acce_backend.orchestrator.pipeline import AgentContext, AgentResult
from acce_backend.services.llm import LLMClient

llm_client = LLMClient()


class OutlineAgent:
    stage_name = "outline"

    def __call__(self, context: AgentContext) -> AgentResult:
        writer = ArtifactWriter(context.artifacts_dir)

        # Load frames and research notes
        frames_path = writer.path_for("frames.json")
        research_path = writer.path_for("research_notes.md")

        if not frames_path.exists():
            raise ValueError("Frames not found. Run framing stage first.")
        if not research_path.exists():
            raise ValueError("Research notes not found.")

        frames_data = json.loads(frames_path.read_text())
        research_notes = research_path.read_text()
        frames = frames_data.get("frames", [])
        selected_raw = frames_data.get("selected")

        selected_frame: dict[str, str] | None
        if isinstance(selected_raw, dict):
            selected_frame = selected_raw
        elif isinstance(selected_raw, str):
            selected_frame = next((frame for frame in frames if frame.get("title") == selected_raw), None)
        else:
            selected_frame = None

        if selected_frame is None and frames:
            selected_frame = frames[0]
        elif selected_frame is None:
            selected_frame = {}

        topic = context.project["topic"]
        creator_profile = context.creator.get("profile", {})

        logger.info(
            "Generating outline for topic: {} with frame: {}",
            topic,
            selected_frame.get("title") if isinstance(selected_frame, dict) else "None",
        )

        # Generate outline using LLM
        outline_markdown = self._generate_outline(topic, selected_frame, research_notes, creator_profile)

        path = writer.path_for("outline.md")
        return AgentResult(output_path=path, payload=outline_markdown)

    def _generate_outline(
        self, topic: str, frame: dict, research_notes: str, creator_profile: dict
    ) -> str:
        """Generate structured outline aligned with creator style."""
        frame_title = frame.get("title", "")
        frame_description = frame.get("description", "")
        frame_hook = frame.get("hook", "")

        # Get creator preferences
        tone_prefs = creator_profile.get("tone_preferences", {})
        avoid_phrases = tone_prefs.get("avoid_phrases", [])
        common_phrases = tone_prefs.get("common_phrases", [])

        prompt = f"""Create a detailed video outline for: {topic}

Frame/Angle: {frame_title}
Description: {frame_description}
Hook: {frame_hook}

Research Summary:
{research_notes[:2000]}

Creator Style Preferences:
- Avoid phrases: {', '.join(avoid_phrases) if avoid_phrases else 'None'}
- Common phrases: {', '.join(common_phrases) if common_phrases else 'None'}

Create a structured outline with:
1. **Hook** (0:00-0:30): Compelling opening that grabs attention
2. **Context** (0:30-2:00): Set up the topic and why it matters
3. **Main Points** (2:00-15:00): 3-5 key points with sub-points
4. **Examples** (15:00-18:00): Concrete examples or case studies
5. **Summary** (18:00-20:00): Recap key takeaways
6. **CTA** (20:00-20:30): Call to action

For each section, provide:
- Key talking points
- Supporting facts from research
- Transitions between points
- Estimated timing

Format as markdown with clear headings and bullet points."""

        try:
            outline = llm_client.generate(
                prompt,
                max_tokens=3000,
                temperature=0.7,
                system_prompt="You are a video script writer. Create clear, structured outlines that flow naturally.",
            )

            # Ensure it's properly formatted markdown
            if not outline.startswith("#"):
                outline = f"# Outline: {topic}\n\n{outline}"

            return outline
        except Exception as e:
            logger.error("Failed to generate outline: {}", e)
            # Fallback outline
            return f"""# Outline: {topic}

## Hook (0:00-0:30)
- Opening statement
- Hook: {frame_hook}

## Context (0:30-2:00)
- Why this topic matters
- Background information

## Main Points (2:00-15:00)
- Point 1: [To be developed]
- Point 2: [To be developed]
- Point 3: [To be developed]

## Examples (15:00-18:00)
- Concrete examples
- Case studies

## Summary (18:00-20:00)
- Key takeaways
- Recap main points

## CTA (20:00-20:30)
- Call to action
- Subscribe reminder
"""
