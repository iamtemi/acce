from __future__ import annotations

from pathlib import Path

from loguru import logger

from acce_backend.agents.base import ArtifactWriter
from acce_backend.orchestrator.pipeline import AgentContext, AgentResult
from acce_backend.services.llm import LLMClient

llm_client = LLMClient()


class ScriptGeneratorAgent:
    stage_name = "scripting"

    def __call__(self, context: AgentContext) -> AgentResult:
        writer = ArtifactWriter(context.artifacts_dir)

        # Load outline
        outline_path = writer.path_for("outline.md")
        if not outline_path.exists():
            raise ValueError("Outline not found. Run outline stage first.")

        outline = outline_path.read_text()
        topic = context.project["topic"]

        # Get creator profile and script format preferences
        creator_profile = context.creator.get("profile", {})
        script_format_config = creator_profile.get("script_format", {})
        format_type = script_format_config.get("default", "mixed")
        full_sections = script_format_config.get("full_sections", ["hook", "intro", "cta"])
        bullet_sections = script_format_config.get("bullet_sections", ["main_points", "examples"])

        # Get style guide from profile
        tone_prefs = creator_profile.get("tone_preferences", {})
        avoid_phrases = tone_prefs.get("avoid_phrases", [])
        common_phrases = tone_prefs.get("common_phrases", [])

        logger.info("Generating script in {} format for topic: {}", format_type, topic)

        # Generate script based on format
        script_markdown = self._generate_script(
            topic, outline, format_type, full_sections, bullet_sections, avoid_phrases, common_phrases
        )

        path = writer.path_for("script_draft_v1.md")
        return AgentResult(output_path=path, payload=script_markdown)

    def _generate_script(
        self,
        topic: str,
        outline: str,
        format_type: str,
        full_sections: list[str],
        bullet_sections: list[str],
        avoid_phrases: list[str],
        common_phrases: list[str],
    ) -> str:
        """Generate script in the specified format."""
        format_instructions = self._get_format_instructions(format_type, full_sections, bullet_sections)

        style_guide = ""
        if avoid_phrases:
            style_guide += f"\n- NEVER use these phrases: {', '.join(avoid_phrases)}"
        if common_phrases:
            style_guide += f"\n- Prefer these phrases when appropriate: {', '.join(common_phrases)}"

        prompt = f"""Convert this video outline into a complete script for: {topic}

Outline:
{outline}

Format Requirements:
{format_instructions}

Style Guide:
{style_guide}

Requirements:
- Write in a conversational, engaging tone
- Use natural transitions between sections
- Include specific examples and facts from the outline
- Make it sound like a real person talking, not reading
- Keep sentences concise and punchy
- Add personality and energy

Generate the script following the format requirements exactly."""

        try:
            script = llm_client.generate(
                prompt,
                max_tokens=4000,
                temperature=0.8,  # Higher temperature for natural, conversational tone
                system_prompt="You are a professional video script writer. Write engaging, conversational scripts that sound natural when spoken.",
            )

            # Ensure proper markdown formatting
            if not script.startswith("#"):
                script = f"# Video Script: {topic}\n\n{script}"

            return script
        except Exception as e:
            logger.error("Failed to generate script: {}", e)
            return f"# Video Script: {topic}\n\n[Script generation failed. Please check logs.]"

    def _get_format_instructions(self, format_type: str, full_sections: list[str], bullet_sections: list[str]) -> str:
        """Get format-specific instructions."""
        if format_type == "full":
            return """
- Write a FULL conversational script for EVERY section
- Include complete sentences and natural phrasing
- Write exactly what the creator should say
- Format: Each section as a paragraph or multiple paragraphs
"""
        elif format_type == "bullets":
            return """
- Write ONLY bullet points for key talking points
- Do NOT write full sentences
- Creator will improvise around the bullets
- Format: Use markdown bullet lists (- or *)
- Keep bullets concise (1-2 lines each)
"""
        else:  # mixed
            return f"""
- Write FULL script for these sections: {', '.join(full_sections)}
  - Full script means complete conversational sentences
  - Write exactly what the creator should say
  
- Write BULLET POINTS for these sections: {', '.join(bullet_sections)}
  - Bullets should be concise key points
  - Creator will improvise around bullets
  
- Clearly label each section with markdown headers (## Section Name)
"""
