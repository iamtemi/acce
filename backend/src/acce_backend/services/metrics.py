from __future__ import annotations

from datetime import datetime
from uuid import UUID

from acce_backend.db import models
from acce_backend.db.session import get_session


def store_manual_metrics(
    project_id: UUID,
    *,
    ctr: float | None,
    avg_watch_time: int | None,
    retention_curve: list[float] | None,
    likes: int | None,
    dislikes: int | None,
    views: int | None,
    submitted_by: str,
) -> None:
    with get_session() as session:
        metric = models.PerformanceMetric(
            project_id=project_id,
            ctr=ctr,
            avg_watch_time=avg_watch_time,
            retention_curve=retention_curve,
            likes=likes,
            dislikes=dislikes,
            views=views,
            source="manual",
            submitted_by=submitted_by,
            submitted_at=datetime.utcnow(),
        )
        session.add(metric)
