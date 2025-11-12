from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from uuid import UUID

from loguru import logger
from sqlalchemy import select, update

from acce_backend.db import models
from acce_backend.db.repositories import CreatorRepository
from acce_backend.db.session import get_session


def run_weekly_learning(creator_id: UUID, *, window_days: int = 7) -> None:
    """
    Run learning batch job to analyze edits and performance, update creator profile.

    Args:
        creator_id: Creator UUID
        window_days: Number of days to look back for edits/metrics
    """
    logger.info("Running learning batch for creator {}", creator_id)
    cutoff = datetime.utcnow() - timedelta(days=window_days)

    with get_session() as session:
        # Get creator
        creator_repo = CreatorRepository(session)
        creator = creator_repo.get(creator_id)
        if not creator:
            logger.error("Creator {} not found", creator_id)
            return

        # Get edits from window
        stmt = (
            select(models.ScriptEdit)
            .join(models.Project)
            .where(models.Project.creator_id == creator_id)
            .where(models.ScriptEdit.created_at >= cutoff)
        )
        edits = list(session.scalars(stmt).all())

        # Get performance metrics from window
        stmt = (
            select(models.PerformanceMetric)
            .join(models.Project)
            .where(models.Project.creator_id == creator_id)
            .where(models.PerformanceMetric.collected_at >= cutoff)
        )
        metrics = list(session.scalars(stmt).all())

        logger.info("Found {} edits and {} metrics in window", len(edits), len(metrics))

        if not edits and not metrics:
            logger.info("No data to learn from this cycle")
            return

        # Analyze patterns
        edit_patterns = _analyze_edit_patterns(edits)
        performance_patterns = _analyze_performance_patterns(metrics, edits, session)
        combined_insights = _combine_insights(edit_patterns, performance_patterns)

        # Update creator profile
        _update_creator_profile(session, creator_id, creator, combined_insights)

        # Log learning changes
        _log_learning_changes(session, creator_id, combined_insights)

        session.commit()
        logger.info("Learning batch completed for creator {}", creator_id)


def _analyze_edit_patterns(edits: list[models.ScriptEdit]) -> dict[str, any]:
    """Analyze edit patterns from script edits."""
    patterns = {
        "frequently_removed_phrases": [],
        "frequently_added_phrases": [],
        "section_edit_frequency": defaultdict(int),
        "structure_changes": [],
    }

    removed_phrases_counter: Counter[str] = Counter()
    added_phrases_counter: Counter[str] = Counter()
    total_edits_by_section: Counter[str] = Counter()
    removal_events = 0
    addition_events = 0

    for edit in edits:
        # Count edits by section
        section = edit.section or "unknown"
        total_edits_by_section[section] += 1

        # Extract phrases from diff
        if edit.diff_json:
            removed = edit.diff_json.get("removed_phrases", [])
            added = edit.diff_json.get("added_phrases", [])

            for phrase in removed:
                if len(phrase.strip()) > 5:  # Ignore very short phrases
                    removed_phrases_counter[phrase.strip()] += 1
            if removed:
                removal_events += 1

            for phrase in added:
                if len(phrase.strip()) > 5:
                    added_phrases_counter[phrase.strip()] += 1
            if added:
                addition_events += 1

    # Find frequently removed phrases (appeared in >80% of edits with removals)
    total_removals = sum(removed_phrases_counter.values())
    if total_removals > 0 and removal_events > 0:
        threshold = max(2, int(removal_events * 0.8))  # At least 80% of removal events
        for phrase, count in removed_phrases_counter.most_common(20):
            if count >= threshold:
                patterns["frequently_removed_phrases"].append(phrase)

    # Find frequently added phrases (appeared in >50% of edits with additions)
    total_additions = sum(added_phrases_counter.values())
    if total_additions > 0 and addition_events > 0:
        threshold = max(1, int(addition_events * 0.5))  # At least 50% of addition events
        for phrase, count in added_phrases_counter.most_common(20):
            if count >= threshold:
                patterns["frequently_added_phrases"].append(phrase)

    # Section edit frequency
    patterns["section_edit_frequency"] = dict(total_edits_by_section)

    return patterns


def _analyze_performance_patterns(
    metrics: list[models.PerformanceMetric], edits: list[models.ScriptEdit], session
) -> dict[str, any]:
    """Analyze performance patterns and correlate with edits."""
    patterns = {
        "high_performing_hooks": [],
        "structure_performance": {},
        "edit_frequency_vs_performance": {},
    }

    if not metrics:
        return patterns

    # Group metrics by project
    project_metrics: dict[UUID, list[models.PerformanceMetric]] = defaultdict(list)
    for metric in metrics:
        project_metrics[metric.project_id].append(metric)

    # Analyze which projects performed well
    high_performers = []
    for project_id, project_metrics_list in project_metrics.items():
        avg_ctr = sum(m.ctr or 0 for m in project_metrics_list) / len(project_metrics_list)
        avg_watch_time = sum(m.avg_watch_time or 0 for m in project_metrics_list) / len(project_metrics_list)

        if avg_ctr > 0.05 or avg_watch_time > 300:  # Thresholds: 5% CTR or 5min watch time
            high_performers.append((project_id, avg_ctr, avg_watch_time))

    # Correlate edits with performance
    edit_counts_by_project: dict[UUID, int] = defaultdict(int)
    for edit in edits:
        edit_counts_by_project[edit.project_id] += 1

    # Check if fewer edits correlate with better performance
    low_edit_high_perf = []
    high_edit_low_perf = []

    for project_id, avg_ctr, avg_watch_time in high_performers:
        edit_count = edit_counts_by_project.get(project_id, 0)
        if edit_count <= 2:  # Low edit count
            low_edit_high_perf.append((project_id, edit_count, avg_ctr, avg_watch_time))

    patterns["edit_frequency_vs_performance"] = {
        "low_edit_high_perf_count": len(low_edit_high_perf),
        "suggests_improvement": len(low_edit_high_perf) > len(high_edit_low_perf),
    }

    return patterns


def _combine_insights(edit_patterns: dict, performance_patterns: dict) -> dict[str, any]:
    """Combine edit and performance insights into actionable changes."""
    insights = {
        "avoid_phrases": edit_patterns.get("frequently_removed_phrases", [])[:10],  # Top 10
        "common_phrases": edit_patterns.get("frequently_added_phrases", [])[:10],
        "section_focus": {},
        "suggested_format_changes": [],
    }

    # Identify sections that need more attention
    section_freq = edit_patterns.get("section_edit_frequency", {})
    if section_freq:
        total_edits = sum(section_freq.values())
        for section, count in section_freq.items():
            if total_edits > 0:
                percentage = (count / total_edits) * 100
                if percentage > 30:  # More than 30% of edits in this section
                    insights["section_focus"][section] = {
                        "edit_percentage": percentage,
                        "suggestion": f"Focus more on {section} during generation",
                    }

    # Performance-based suggestions
    perf_suggests_improvement = performance_patterns.get("edit_frequency_vs_performance", {}).get(
        "suggests_improvement", False
    )
    if perf_suggests_improvement:
        insights["suggested_format_changes"].append(
            "Consider adjusting script format - low edit count correlates with better performance"
        )

    return insights


def _update_creator_profile(
    session, creator_id: UUID, creator: models.Creator, insights: dict[str, any]
) -> None:
    """Update creator profile with learned preferences."""
    profile = creator.profile_json.copy() if creator.profile_json else {}

    # Update tone preferences
    if "tone_preferences" not in profile:
        profile["tone_preferences"] = {}

    tone_prefs = profile["tone_preferences"]

    # Merge avoid phrases (avoid duplicates)
    existing_avoid = set(tone_prefs.get("avoid_phrases", []))
    new_avoid = set(insights.get("avoid_phrases", []))
    combined_avoid = list(existing_avoid | new_avoid)
    if combined_avoid:
        tone_prefs["avoid_phrases"] = combined_avoid[:20]  # Limit to 20

    # Merge common phrases
    existing_common = set(tone_prefs.get("common_phrases", []))
    new_common = set(insights.get("common_phrases", []))
    combined_common = list(existing_common | new_common)
    if combined_common:
        tone_prefs["common_phrases"] = combined_common[:20]  # Limit to 20

    tone_prefs["learned_from_edits"] = True
    tone_prefs["last_updated"] = datetime.utcnow().isoformat()

    profile["tone_preferences"] = tone_prefs

    # Add learning insights
    if "learning_insights" not in profile:
        profile["learning_insights"] = {}
    profile["learning_insights"]["section_focus"] = insights.get("section_focus", {})
    profile["learning_insights"]["last_analysis"] = datetime.utcnow().isoformat()

    # Update profile in database
    session.execute(
        update(models.Creator).where(models.Creator.id == creator_id).values(profile_json=profile)
    )

    logger.info("Updated creator profile with {} avoid phrases and {} common phrases", len(combined_avoid), len(combined_common))


def _log_learning_changes(session, creator_id: UUID, insights: dict[str, any]) -> None:
    """Log learning changes to learning_log table."""
    change_data = {
        "avoid_phrases_added": insights.get("avoid_phrases", []),
        "common_phrases_added": insights.get("common_phrases", []),
        "section_focus": insights.get("section_focus", {}),
        "suggestions": insights.get("suggested_format_changes", []),
    }

    log_entry = models.LearningLog(
        creator_id=creator_id,
        change_type="style_preference",
        change_data=change_data,
        triggered_by="weekly_batch",
    )
    session.add(log_entry)
