from __future__ import annotations

import json
from pathlib import Path

from loguru import logger

from acce_backend.agents.base import ArtifactWriter
from acce_backend.orchestrator.pipeline import AgentContext, AgentResult
from acce_backend.services.llm import LLMClient

llm_client = LLMClient()


class BlogAdapterAgent:
    stage_name = "blog"

    def __call__(self, context: AgentContext) -> AgentResult:
        writer = ArtifactWriter(context.artifacts_dir)

        # Load final script and topic data
        script_path = writer.path_for("script_final_v1.md")
        topic_intake_path = writer.path_for("selected_topic.json")

        if not script_path.exists():
            raise ValueError("Script not found. Run script_refiner stage first.")

        script = script_path.read_text()
        topic = context.project["topic"]

        # Get keywords from topic intake if available
        keywords = []
        if topic_intake_path.exists():
            topic_data = json.loads(topic_intake_path.read_text())
            keywords = topic_data.get("parsed", {}).get("keywords", [])

        logger.info("Converting script to blog post for topic: {}", topic)

        # Convert script to blog post using LLM
        blog_post = self._convert_to_blog(script, topic, keywords)

        path = writer.path_for("blog_post.md")
        return AgentResult(output_path=path, payload=blog_post)

    def _convert_to_blog(self, script: str, topic: str, keywords: list[str]) -> str:
        """Convert video script to SEO-optimized blog post."""
        keywords_str = ", ".join(keywords) if keywords else topic.lower().replace(" ", ", ")

        prompt = f"""Convert this video script into an SEO-optimized blog post:

Topic: {topic}
Keywords: {keywords_str}

Video Script:
{script[:4000]}

Requirements:
1. **SEO Optimization**:
   - Include keywords naturally throughout
   - Create a compelling meta description (150-160 characters)
   - Use proper heading hierarchy (H1, H2, H3)
   - Add internal linking opportunities (mark with [LINK: topic])

2. **Structure**:
   - Convert spoken language to written form
   - Break up long paragraphs
   - Use bullet points and lists where appropriate
   - Add subheadings for scannability

3. **Content**:
   - Expand on key points with more detail
   - Add context that might be visual in the video
   - Include a clear introduction and conclusion
   - Add a call-to-action at the end

4. **Format**:
   - Start with H1 title
   - Include meta description in YAML frontmatter
   - Use markdown formatting
   - Make it engaging and readable

Generate the blog post."""

        try:
            blog = llm_client.generate(
                prompt,
                max_tokens=4000,
                temperature=0.7,
                system_prompt="You are a content writer specializing in SEO-optimized blog posts. Convert video scripts into engaging, well-structured articles.",
            )

            # Ensure proper formatting
            if not blog.startswith("#"):
                blog = f"# {topic}\n\n{blog}"

            # Add frontmatter if not present
            if "---" not in blog[:200]:
                meta_desc = f"Learn about {topic.lower()}. {keywords_str}."
                if len(meta_desc) > 160:
                    meta_desc = meta_desc[:157] + "..."
                frontmatter = f"""---
title: {topic}
description: {meta_desc}
keywords: {keywords_str}
---

"""
                blog = frontmatter + blog

            return blog
        except Exception as e:
            logger.error("Failed to convert script to blog: {}", e)
            return f"# {topic}\n\n[Blog conversion failed. Please check logs.]"
