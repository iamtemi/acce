# ACCE Backend

Scaffolding for the Agentic Content Creation Engine (ACCE) MVP backend. This service owns:

1. The agent orchestrator that runs the sequential content pipeline.
2. Persistence (Postgres) for creators, projects, edits, performance metrics, and cached research.
3. Supporting services (LLM gateway, metrics ingestion, learning batch job, CLI utilities).

## Layout

```
backend/
├── pyproject.toml          # Python project definition
├── .env.example            # Runtime configuration template
├── migrations/             # Alembic migrations
├── projects/               # Generated artifacts per project (JSON/Markdown)
└── src/acce_backend/
    ├── agents/             # Topic intake, research, framing, outline, script, etc.
    ├── orchestrator/       # Pipeline runner + stage registry
    ├── db/                 # Session factory, repositories, migrations helpers
    ├── services/           # LLM client, metrics ingestion, learning jobs
    ├── config/             # Settings management
    ├── cli/                # Typer-based command-line entry points
    └── utils/              # Shared helpers (logging, file IO)
```

## Getting Started

1. **Install dependencies**
   ```bash
   cd backend
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -e .
   ```

2. **Configure environment**
   ```bash
   cp .env.example .env
   # edit values to match your Postgres + API credentials
   ```

3. **Run migrations**
   ```bash
   alembic upgrade head
   ```

4. **Kick off a project**
   ```bash
   python -m acce_backend.cli.main run-project <project_id>
   ```

## Next Steps

- Flesh out each agent with real logic and LLM prompts.
- Implement the learning batch job (`services.learning`).
- Add API adapters for YouTube Analytics and manual metric submission.
