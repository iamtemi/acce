from __future__ import annotations

import json
from pathlib import Path

from loguru import logger

from acce_backend.agents.base import ArtifactWriter
from acce_backend.orchestrator.pipeline import AgentContext, AgentResult
from acce_backend.services.llm import LLMClient

llm_client = LLMClient()


class VisualPlannerAgent:
    stage_name = "visuals"

    def __call__(self, context: AgentContext) -> AgentResult:
        writer = ArtifactWriter(context.artifacts_dir)

        # Load final script
        script_path = writer.path_for("script_final_v1.md")
        if not script_path.exists():
            # Fallback to draft if final doesn't exist
            script_path = writer.path_for("script_draft_v1.md")
            if not script_path.exists():
                raise ValueError("Script not found. Run script_generator stage first.")

        script = script_path.read_text()
        topic = context.project["topic"]

        logger.info("Generating visual plan for topic: {}", topic)

        # Generate visual recommendations using LLM
        visual_plan = self._generate_visual_plan(topic, script)

        path = writer.path_for("visual_plan.json")
        return AgentResult(output_path=path, payload=visual_plan)

    def _generate_visual_plan(self, topic: str, script: str) -> dict[str, list[dict[str, str | int | float]]]:
        """Generate visual shot recommendations."""
        prompt = f"""Analyze this video script and recommend visual elements:

Topic: {topic}

Script:
{script[:3000]}

For each major section, recommend:
1. **Visual type**: b-roll, on-screen text, chart/graph, animation, stock footage, screen recording
2. **Description**: What should be shown
3. **Timing**: When to show it (approximate timestamp or section)
4. **Purpose**: Why this visual helps (reinforce message, add interest, explain concept)

Respond with JSON:
{{
    "shots": [
        {{
            "section": "hook",
            "visual_type": "b-roll",
            "description": "Fast-paced montage of relevant imagery",
            "timing": "0:00-0:15",
            "purpose": "Grab attention and set visual tone"
        }}
    ]
}}"""

        try:
            plan = llm_client.generate_json(
                prompt,
                max_tokens=2000,
                temperature=0.7,
                system_prompt="You are a video production expert. Recommend visuals that enhance understanding and engagement.",
            )

            # Ensure shots list exists
            if "shots" not in plan:
                plan["shots"] = []

            return plan
        except Exception as e:
            logger.error("Failed to generate visual plan: {}", e)
            # Fallback: basic visual plan
            return {
                "shots": [
                    {
                        "section": "hook",
                        "visual_type": "b-roll",
                        "description": "Relevant imagery for opening",
                        "timing": "0:00-0:30",
                        "purpose": "Visual interest",
                    },
                    {
                        "section": "main_points",
                        "visual_type": "on-screen_text",
                        "description": "Key points displayed as text",
                        "timing": "Throughout",
                        "purpose": "Reinforce main messages",
                    },
                ]
            }
