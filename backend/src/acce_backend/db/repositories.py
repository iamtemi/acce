from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from acce_backend.config.settings import get_settings
from acce_backend.db import models

settings = get_settings()


class ProjectRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, project_id: UUID) -> models.Project | None:
        return self.session.get(models.Project, project_id)

    def update_status(self, project_id: UUID, status: str) -> None:
        self.session.execute(
            update(models.Project).where(models.Project.id == project_id).values(status=status)
        )

    def update_outputs(self, project_id: UUID, outputs: dict[str, Any]) -> None:
        self.session.execute(
            update(models.Project).where(models.Project.id == project_id).values(outputs=outputs)
        )


class CreatorRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, creator_id: UUID) -> models.Creator | None:
        return self.session.get(models.Creator, creator_id)


class ResearchCacheRepository:
    def __init__(self, session: Session):
        self.session = session

    def fetch_for_topic(self, topic_hash: str, *, check_ttl: bool = True) -> list[models.ResearchCache]:
        """
        Fetch cached research entries for a topic hash.

        Args:
            topic_hash: Hash of the topic to search for
            check_ttl: If True, only return entries within TTL window

        Returns:
            List of ResearchCache entries
        """
        stmt = select(models.ResearchCache).where(models.ResearchCache.topic_hash == topic_hash)

        if check_ttl:
            cutoff_date = datetime.utcnow() - timedelta(days=settings.cache_ttl_days)
            stmt = stmt.where(models.ResearchCache.collected_at >= cutoff_date)

        return list(self.session.scalars(stmt))

    def get_by_topic_hash(self, topic_hash: str, *, check_ttl: bool = True) -> list[models.ResearchCache]:
        """Alias for fetch_for_topic for consistency."""
        return self.fetch_for_topic(topic_hash, check_ttl=check_ttl)

    def search_fulltext(self, query: str, *, limit: int = 10) -> list[models.ResearchCache]:
        """
        Search research cache using Postgres full-text search.

        Args:
            query: Search query string
            limit: Maximum number of results

        Returns:
            List of ResearchCache entries matching the query
        """
        # Use Postgres full-text search on summary field
        stmt = (
            select(models.ResearchCache)
            .where(
                func.to_tsvector("english", models.ResearchCache.summary).match(
                    func.plainto_tsquery("english", query)
                )
            )
            .limit(limit)
        )
        return list(self.session.scalars(stmt))

    def add_entry(self, **kwargs: Any) -> models.ResearchCache:
        """Add a new research cache entry."""
        entry = models.ResearchCache(**kwargs)
        self.session.add(entry)
        return entry

    def add_batch(self, entries: list[dict[str, Any]]) -> list[models.ResearchCache]:
        """
        Add multiple research cache entries in batch.

        Args:
            entries: List of dictionaries with entry data

        Returns:
            List of created ResearchCache entries
        """
        cache_entries = [models.ResearchCache(**entry) for entry in entries]
        self.session.add_all(cache_entries)
        return cache_entries
