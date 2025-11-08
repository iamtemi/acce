from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from acce_backend.orchestrator.pipeline import AgentContext, AgentResult


class StageAgent(Protocol):
    stage_name: str

    def __call__(self, context: AgentContext) -> AgentResult: ...


@dataclass
class ArtifactWriter:
    artifacts_dir: Path

    def path_for(self, filename: str) -> Path:
        return self.artifacts_dir / filename
