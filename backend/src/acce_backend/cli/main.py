from __future__ import annotations

from pathlib import Path
from uuid import UUID

import typer
from loguru import logger
from rich.console import Console
from rich.prompt import Confirm, FloatPrompt, IntPrompt, Prompt

from acce_backend.agents.blog_adapter import BlogAdapterAgent
from acce_backend.agents.framing import FramingAgent
from acce_backend.agents.outline import OutlineAgent
from acce_backend.agents.research_collector import ResearchCollectorAgent
from acce_backend.agents.research_synthesizer import ResearchSynthesizerAgent
from acce_backend.agents.script_generator import ScriptGeneratorAgent
from acce_backend.agents.script_refiner import ScriptRefinerAgent
from acce_backend.agents.topic_intake import TopicIntakeAgent
from acce_backend.agents.visual_planner import VisualPlannerAgent
from acce_backend.config.settings import get_settings
from acce_backend.db.repositories import ProjectRepository
from acce_backend.db.session import get_session
from acce_backend.orchestrator.pipeline import Pipeline
from acce_backend.services.edit_tracker import track_script_edit
from acce_backend.services.learning import run_weekly_learning
from acce_backend.services.metrics import store_manual_metrics

app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()
settings = get_settings()


@app.command("run-project")
def run_project(project_id: str) -> None:
    pipeline = Pipeline(
        agents=[
            TopicIntakeAgent(),
            ResearchCollectorAgent(),
            ResearchSynthesizerAgent(),
            FramingAgent(),
            OutlineAgent(),
            ScriptGeneratorAgent(),
            ScriptRefinerAgent(),
            VisualPlannerAgent(),
            BlogAdapterAgent(),
        ]
    )

    try:
        pipeline.run(UUID(project_id))
    except Exception as exc:  # pylint: disable=broad-except
        logger.exception("Pipeline failed: {}", exc)
        raise typer.Exit(1) from exc


@app.command("seed-research")
def seed_research(topic: str, summary: str = "Seeded reference", url: str | None = None) -> None:
    from hashlib import sha256

    from acce_backend.db.repositories import ResearchCacheRepository
    from acce_backend.db.session import get_session

    topic_hash = sha256(topic.encode("utf-8")).hexdigest()
    with get_session() as session:
        repo = ResearchCacheRepository(session)
        repo.add_entry(
            topic_hash=topic_hash,
            summary=summary,
            source_url=url,
            seeded=True,
            metadata={"topic": topic},
        )
    logger.info("Seeded research snippet for {}", topic)


@app.command("enter-metrics")
def enter_metrics(project_id: str) -> None:
    """Interactively enter performance metrics for a project."""
    try:
        project_uuid = UUID(project_id)
    except ValueError:
        console.print(f"[red]Invalid project ID: {project_id}[/red]")
        raise typer.Exit(1)

    # Verify project exists
    with get_session() as session:
        repo = ProjectRepository(session)
        project = repo.get(project_uuid)
        if not project:
            console.print(f"[red]Project {project_id} not found[/red]")
            raise typer.Exit(1)

        console.print(f"[green]Entering metrics for project: {project.topic}[/green]")

    # Collect metrics interactively
    console.print("\n[bold]Performance Metrics Entry[/bold]")
    console.print("Press Enter to skip optional fields\n")

    ctr = None
    if Confirm.ask("Enter CTR (Click-Through Rate)?", default=False):
        ctr = FloatPrompt.ask("CTR (%)", default=0.0)
        if ctr > 0:
            ctr = ctr / 100  # Convert percentage to decimal

    avg_watch_time = None
    if Confirm.ask("Enter average watch time?", default=False):
        minutes = FloatPrompt.ask("Watch time (minutes)", default=0.0)
        avg_watch_time = int(minutes * 60)  # Convert to seconds

    retention_curve = None
    if Confirm.ask("Enter retention curve?", default=False):
        console.print("Enter retention percentages at key intervals (0-100%)")
        console.print("Format: comma-separated values, e.g., 100,95,85,70,60")
        retention_str = Prompt.ask("Retention curve", default="")
        if retention_str:
            try:
                retention_curve = [float(x.strip()) / 100 for x in retention_str.split(",")]
            except ValueError:
                console.print("[yellow]Invalid retention curve format, skipping[/yellow]")

    likes = None
    if Confirm.ask("Enter likes count?", default=False):
        likes = IntPrompt.ask("Likes", default=0)

    dislikes = None
    if Confirm.ask("Enter dislikes count?", default=False):
        dislikes = IntPrompt.ask("Dislikes", default=0)

    views = None
    if Confirm.ask("Enter total views?", default=False):
        views = IntPrompt.ask("Views", default=0)

    submitted_by = Prompt.ask("Your name (for tracking)", default="user")

    # Store metrics
    try:
        store_manual_metrics(
            project_id=project_uuid,
            ctr=ctr,
            avg_watch_time=avg_watch_time,
            retention_curve=retention_curve,
            likes=likes,
            dislikes=dislikes,
            views=views,
            submitted_by=submitted_by,
        )
        console.print(f"[green]✓ Metrics stored successfully[/green]")
    except Exception as e:
        console.print(f"[red]Failed to store metrics: {e}[/red]")
        raise typer.Exit(1) from e


@app.command("track-edits")
def track_edits(project_id: str, stage: str = "script_draft") -> None:
    """Track script edits by comparing file versions."""
    try:
        project_uuid = UUID(project_id)
    except ValueError:
        console.print(f"[red]Invalid project ID: {project_id}[/red]")
        raise typer.Exit(1)

    # Verify project exists
    with get_session() as session:
        repo = ProjectRepository(session)
        project = repo.get(project_uuid)
        if not project:
            console.print(f"[red]Project {project_id} not found[/red]")
            raise typer.Exit(1)

    # Get artifacts directory
    artifacts_dir = (settings.projects_root / str(project_uuid)).resolve()
    if not artifacts_dir.exists():
        console.print(f"[red]Artifacts directory not found: {artifacts_dir}[/red]")
        raise typer.Exit(1)

    console.print(f"[green]Tracking edits for project: {project.topic}[/green]")
    console.print(f"Stage: {stage}, Directory: {artifacts_dir}")

    try:
        track_script_edit(project_uuid, artifacts_dir, stage)
        console.print("[green]✓ Edit tracking completed[/green]")
    except Exception as e:
        console.print(f"[red]Failed to track edits: {e}[/red]")
        logger.exception("Edit tracking failed")
        raise typer.Exit(1) from e


@app.command("run-learning")
def run_learning(creator_id: str, window_days: int = 7) -> None:
    """Run learning batch job for a creator."""
    try:
        creator_uuid = UUID(creator_id)
    except ValueError:
        console.print(f"[red]Invalid creator ID: {creator_id}[/red]")
        raise typer.Exit(1)

    console.print(f"[green]Running learning batch for creator: {creator_id}[/green]")
    console.print(f"Window: {window_days} days")

    try:
        run_weekly_learning(creator_uuid, window_days=window_days)
        console.print("[green]✓ Learning batch completed[/green]")
    except Exception as e:
        console.print(f"[red]Failed to run learning batch: {e}[/red]")
        logger.exception("Learning batch failed")
        raise typer.Exit(1) from e


def main() -> None:
    app()


if __name__ == "__main__":
    main()
