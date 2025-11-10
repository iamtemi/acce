from __future__ import annotations

import json
from pathlib import Path

from loguru import logger

from acce_backend.agents.base import ArtifactWriter
from acce_backend.orchestrator.pipeline import AgentContext, AgentResult
from acce_backend.services.llm import LLMClient

llm_client = LLMClient()


class ScriptRefinerAgent:
    stage_name = "refining"

    def __call__(self, context: AgentContext) -> AgentResult:
        writer = ArtifactWriter(context.artifacts_dir)

        # Load script draft and research notes for fact-checking
        script_draft_path = writer.path_for("script_draft_v1.md")
        research_path = writer.path_for("research_notes.md")

        if not script_draft_path.exists():
            raise ValueError("Script draft not found. Run script_generator stage first.")

        script_draft = script_draft_path.read_text()
        research_notes = research_path.read_text() if research_path.exists() else ""

        # Get creator profile for tone consistency
        creator_profile = context.creator.get("profile", {})
        tone_prefs = creator_profile.get("tone_preferences", {})
        avoid_phrases = tone_prefs.get("avoid_phrases", [])
        common_phrases = tone_prefs.get("common_phrases", [])

        logger.info("Refining script for topic: {}", context.project["topic"])

        # Refine script using LLM
        refined_script = self._refine_script(script_draft, research_notes, avoid_phrases, common_phrases)

        path = writer.path_for("script_final_v1.md")
        return AgentResult(output_path=path, payload=refined_script)

    def _refine_script(
        self, script: str, research_notes: str, avoid_phrases: list[str], common_phrases: list[str]
    ) -> str:
        """Refine script for clarity, pacing, facts, and tone."""
        style_guide = ""
        if avoid_phrases:
            style_guide += f"\n- Remove or replace these phrases: {', '.join(avoid_phrases)}"
        if common_phrases:
            style_guide += f"\n- Use these phrases when appropriate: {', '.join(common_phrases)}"

        prompt = f"""Refine and improve this video script:

Script Draft:
{script}

Research Notes (for fact-checking):
{research_notes[:1500]}

Style Guide:
{style_guide}

Tasks:
1. **Clarity**: Improve sentence clarity and remove ambiguity
2. **Pacing**: Ensure smooth transitions and good flow
3. **Fact-checking**: Verify all facts against research notes, flag any unverified claims
4. **Tone consistency**: Ensure tone matches the style guide
5. **Natural flow**: Make it sound conversational and engaging
6. **Remove redundancy**: Eliminate repetitive points
7. **Strengthen hooks**: Make the opening more compelling

Output the refined script with the same format and structure. If you find factual errors, note them in comments like: [VERIFY: claim about X].

Keep the same format (full script vs bullets) as the original."""

        try:
            refined = llm_client.generate(
                prompt,
                max_tokens=4000,
                temperature=0.6,  # Lower temperature for more focused refinement
                system_prompt="You are a professional script editor. Improve clarity, accuracy, and flow while maintaining the creator's voice.",
            )

            # Ensure proper markdown formatting
            if not refined.startswith("#"):
                # Try to preserve original title
                original_lines = script.split("\n")
                if original_lines and original_lines[0].startswith("#"):
                    refined = f"{original_lines[0]}\n\n{refined}"
                else:
                    refined = f"# Refined Script\n\n{refined}"

            return refined
        except Exception as e:
            logger.error("Failed to refine script: {}", e)
            # Return original script if refinement fails
            return script
