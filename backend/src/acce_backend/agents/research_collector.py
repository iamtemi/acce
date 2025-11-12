from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import httpx
from loguru import logger

from acce_backend.agents.base import ArtifactWriter
from acce_backend.config.settings import get_settings
from acce_backend.db.repositories import ResearchCacheRepository
from acce_backend.db.session import get_session
from acce_backend.orchestrator.pipeline import AgentContext, AgentResult

settings = get_settings()


class ResearchCollectorAgent:
    stage_name = "research_collecting"

    def __call__(self, context: AgentContext) -> AgentResult:
        writer = ArtifactWriter(context.artifacts_dir)

        # Load topic intake output to get topic hash and verification requirements
        topic_intake_path = writer.path_for("selected_topic.json")
        if not topic_intake_path.exists():
            raise ValueError("Topic intake output not found. Run topic_intake stage first.")

        topic_data = json.loads(topic_intake_path.read_text())
        topic = context.project["topic"]
        topic_hash = topic_data.get("topic_hash")
        verification_level = topic_data.get("verification_level", "medium")
        verification_reqs = topic_data.get("verification_requirements", {})
        expanded_query = topic_data.get("parsed", {}).get("expanded_query", topic)

        logger.info("Collecting research for topic: {} (hash: {})", topic, topic_hash)

        # Check cache first
        cached_sources = self._fetch_from_cache(topic_hash)
        logger.info("Found {} cached sources", len(cached_sources))

        # Determine how many sources we need
        min_sources = verification_reqs.get("min_sources", 2)
        required_sources = max(min_sources - len(cached_sources), 0)

        # Fetch additional sources from web if needed
        web_sources = []
        if required_sources > 0:
            logger.info("Fetching {} additional sources from web", required_sources)
            web_sources = self._fetch_from_web(expanded_query, count=required_sources + 2)  # Fetch extra for quality

        # Combine and deduplicate sources
        all_sources = cached_sources + web_sources
        unique_sources = self._deduplicate_sources(all_sources)

        # Store new web sources in cache
        if web_sources:
            self._store_in_cache(topic_hash, web_sources, verification_level)

        payload = {
            "topic": topic,
            "topic_hash": topic_hash,
            "verification_level": verification_level,
            "sources": unique_sources,
            "collected_at": datetime.utcnow().isoformat(),
            "source_count": len(unique_sources),
        }

        path = writer.path_for("raw_research.json")
        return AgentResult(output_path=path, payload=payload)

    def _fetch_from_cache(self, topic_hash: str) -> list[dict[str, str]]:
        """Fetch cached research entries."""
        with get_session() as session:
            repo = ResearchCacheRepository(session)
            cached = repo.fetch_for_topic(topic_hash, check_ttl=True)

            sources = []
            for entry in cached:
                sources.append(
                    {
                        "title": entry.summary[:100] if entry.summary else "Cached source",
                        "url": entry.source_url or "",
                        "summary": entry.summary,
                        "source_type": entry.source_type or "cached",
                        "collected_at": entry.collected_at.isoformat(),
                        "cached": True,
                    }
                )
            return sources

    def _fetch_from_web(self, query: str, count: int = 5) -> list[dict[str, str]]:
        """Fetch research from web APIs (Perplexity or Tavily)."""
        # Try Perplexity first, fallback to Tavily
        if settings.external_apis.perplexity_api_key:
            try:
                return self._fetch_perplexity(query, count)
            except Exception as e:
                logger.warning("Perplexity API failed: {}, trying Tavily", e)

        if settings.external_apis.tavily_api_key:
            try:
                return self._fetch_tavily(query, count)
            except Exception as e:
                logger.warning("Tavily API failed: {}", e)

        # Fallback: Use LLM to generate research summary (limited)
        logger.warning("No web search APIs available, using LLM fallback")
        return self._fetch_llm_fallback(query)

    def _fetch_perplexity(self, query: str, count: int) -> list[dict[str, str]]:
        """Fetch from Perplexity API."""
        api_key = settings.external_apis.perplexity_api_key
        if not api_key:
            raise ValueError("Perplexity API key not configured")

        url = "https://api.perplexity.ai/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": "llama-3.1-sonar-large-128k-online",
            "messages": [
                {
                    "role": "user",
                    "content": f"Search the web for: {query}. Provide 5-{count} authoritative sources with URLs, titles, and summaries.",
                }
            ],
            "max_tokens": 2000,
        }

        with httpx.Client(timeout=30.0) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()

            # Parse Perplexity response
            # Perplexity returns citations in the content or as separate citations array
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            citations = data.get("citations", [])

            sources = []
            # If citations array exists, use it
            if citations:
                for i, citation in enumerate(citations[:count]):
                    if isinstance(citation, dict):
                        sources.append(
                            {
                                "title": citation.get("title", f"Source {i+1}"),
                                "url": citation.get("url", ""),
                                "summary": citation.get("snippet", citation.get("content", ""))[:500],
                                "source_type": "web",
                                "collected_at": datetime.utcnow().isoformat(),
                                "cached": False,
                            }
                        )
                    elif isinstance(citation, str):
                        # Citation might be just a URL
                        sources.append(
                            {
                                "title": f"Source {i+1}",
                                "url": citation,
                                "summary": "",
                                "source_type": "web",
                                "collected_at": datetime.utcnow().isoformat(),
                                "cached": False,
                            }
                        )

            # Fallback: try to extract URLs from content if no citations
            if not sources and content:
                import re

                urls = re.findall(r"https?://[^\s\)]+", content)
                snippet_candidates = [
                    segment.strip() for segment in content.split("\n\n") if segment.strip()
                ]
                for i, url in enumerate(urls[:count]):
                    snippet = (
                        snippet_candidates[i]
                        if i < len(snippet_candidates)
                        else (snippet_candidates[0] if snippet_candidates else "")
                    )
                    sources.append(
                        {
                            "title": f"Source {i+1}",
                            "url": url,
                            "summary": snippet[:300],
                            "source_type": "web",
                            "collected_at": datetime.utcnow().isoformat(),
                            "cached": False,
                        }
                    )

            return sources

    def _fetch_tavily(self, query: str, count: int) -> list[dict[str, str]]:
        """Fetch from Tavily API."""
        api_key = settings.external_apis.tavily_api_key
        if not api_key:
            raise ValueError("Tavily API key not configured")

        url = "https://api.tavily.com/search"
        payload = {
            "api_key": api_key,
            "query": query,
            "search_depth": "advanced",
            "include_answer": False,
            "include_raw_content": False,
            "max_results": count,
        }

        with httpx.Client(timeout=30.0) as client:
            response = client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()

            sources = []
            for result in data.get("results", [])[:count]:
                sources.append(
                    {
                        "title": result.get("title", ""),
                        "url": result.get("url", ""),
                        "summary": result.get("content", "")[:500],  # Limit summary length
                        "source_type": "web",
                        "collected_at": datetime.utcnow().isoformat(),
                        "cached": False,
                    }
                )

            return sources

    def _fetch_llm_fallback(self, query: str) -> list[dict[str, str]]:
        """Fallback: Use LLM to generate research summary when APIs unavailable."""
        from acce_backend.services.llm import LLMClient

        llm = LLMClient()
        prompt = f"""Generate a research summary for: {query}

Provide key facts and insights. Note: This is a fallback when web search is unavailable."""

        summary = llm.generate(prompt, max_tokens=1000, temperature=0.5)

        return [
            {
                "title": f"Research Summary: {query}",
                "url": "",
                "summary": summary,
                "source_type": "llm_fallback",
                "collected_at": datetime.utcnow().isoformat(),
                "cached": False,
            }
        ]

    def _deduplicate_sources(self, sources: list[dict[str, str]]) -> list[dict[str, str]]:
        """Remove duplicate sources by URL."""
        seen_urls = set()
        unique = []
        for source in sources:
            url = source.get("url", "").lower().strip()
            if url and url in seen_urls:
                continue
            if url:
                seen_urls.add(url)
            unique.append(source)
        return unique

    def _store_in_cache(self, topic_hash: str, sources: list[dict[str, str]], verification_level: str) -> None:
        """Store new sources in research cache."""
        with get_session() as session:
            repo = ResearchCacheRepository(session)
            entries = []
            for source in sources:
                if source.get("cached"):  # Skip already cached sources
                    continue
                entries.append(
                    {
                        "topic_hash": topic_hash,
                        "summary": source.get("summary", ""),
                        "source_url": source.get("url"),
                        "source_type": source.get("source_type", "web"),
                        "verification_level": verification_level,
                        "seeded": False,
                        "metadata": {"title": source.get("title", "")},
                    }
                )
            if entries:
                repo.add_batch(entries)
                session.commit()
                logger.info("Stored {} new sources in cache", len(entries))
