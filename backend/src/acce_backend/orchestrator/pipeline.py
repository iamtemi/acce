from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol
from uuid import UUID

from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from acce_backend.config.settings import get_settings
from acce_backend.db.repositories import CreatorRepository, ProjectRepository
from acce_backend.db.session import get_session

settings = get_settings()


class Agent(Protocol):
    stage_name: str

    def __call__(self, context: "AgentContext") -> "AgentResult": ...


class AgentContext:
    def __init__(self, project: dict, creator: dict, artifacts_dir: Path):
        self.project = project
        self.creator = creator
        self.artifacts_dir = artifacts_dir


class AgentResult:
    def __init__(self, output_path: Path, payload: dict | list | str):
        self.output_path = output_path
        self.payload = payload


class PipelineError(Exception):
    """Base exception for pipeline errors."""


class Pipeline:
    def __init__(self, agents: list[Agent]):
        self.agents = agents

    def run(self, project_id: UUID, *, resume_from: str | None = None) -> None:
        """
        Run the pipeline for a project.

        Args:
            project_id: Project UUID
            resume_from: Optional stage name to resume from (skips previous stages)
        """
        logger.info("Starting pipeline for project {}", project_id)
        start_idx = 0

        with get_session() as session:
            project_repo = ProjectRepository(session)
            creator_repo = CreatorRepository(session)

            project = project_repo.get(project_id)
            if not project:
                raise ValueError(f"Project {project_id} not found")

            creator = creator_repo.get(project.creator_id)
            if not creator:
                raise ValueError(f"Creator {project.creator_id} not found")

            artifacts_dir = (settings.projects_root / str(project_id)).resolve()
            artifacts_dir.mkdir(parents=True, exist_ok=True)

            # Find resume point if specified
            if resume_from:
                for i, agent in enumerate(self.agents):
                    if agent.stage_name == resume_from:
                        start_idx = i
                        logger.info("Resuming pipeline from stage: {}", resume_from)
                        break
                else:
                    logger.warning("Resume stage {} not found, starting from beginning", resume_from)

            context = AgentContext(
                project={"id": str(project.id), "topic": project.topic, "status": project.status},
                creator={"id": str(creator.id), "profile": creator.profile_json},
                artifacts_dir=artifacts_dir,
            )

            # Load existing outputs
            outputs = project.outputs.copy() if project.outputs else {}

            try:
                for i, agent in enumerate(self.agents[start_idx:], start=start_idx):
                    logger.info("Running stage {} ({}/{})", agent.stage_name, i + 1, len(self.agents))

                    try:
                        result = self._run_agent_with_retry(agent, context)
                        self._write_output(result)
                        outputs[agent.stage_name] = {
                            "path": str(result.output_path),
                            "completed_at": datetime.utcnow().isoformat(),
                        }
                        project_repo.update_status(project_id, agent.stage_name)
                        project_repo.update_outputs(project_id, outputs)
                        session.commit()
                        logger.info("✓ Stage {} completed", agent.stage_name)
                    except Exception as e:
                        logger.error("Stage {} failed: {}", agent.stage_name, e)
                        # Update status to indicate failure
                        project_repo.update_status(project_id, f"{agent.stage_name}_failed")
                        session.commit()
                        raise PipelineError(f"Pipeline failed at stage {agent.stage_name}: {e}") from e

                project_repo.update_status(project_id, "complete")
                session.commit()
                logger.info("Pipeline completed successfully for project {}", project_id)
            except PipelineError:
                raise
            except Exception as e:
                logger.exception("Unexpected pipeline error")
                raise PipelineError(f"Pipeline error: {e}") from e

    @retry(
        retry=retry_if_exception_type((ConnectionError, TimeoutError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    def _run_agent_with_retry(self, agent: Agent, context: AgentContext) -> AgentResult:
        """Run an agent with retry logic for transient errors."""
        try:
            return agent(context)
        except (ConnectionError, TimeoutError) as e:
            logger.warning("Transient error in agent {}, retrying: {}", agent.stage_name, e)
            raise
        except Exception as e:
            # Don't retry on non-transient errors
            logger.error("Non-retryable error in agent {}: {}", agent.stage_name, e)
            raise

    @staticmethod
    def _write_output(result: AgentResult) -> None:
        """Write agent output to file."""
        try:
            result.output_path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(result.payload, (dict, list)):
                result.output_path.write_text(json.dumps(result.payload, indent=2))
            else:
                result.output_path.write_text(str(result.payload))
            logger.debug("Wrote output to {}", result.output_path)
        except Exception as e:
            logger.error("Failed to write output to {}: {}", result.output_path, e)
            raise
