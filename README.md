# DocuMind

A document intelligence backend written in Python. DocuMind ingests PDF, DOCX and Excel files,
processes them asynchronously, and exposes a REST API to search them, ask questions with cited
answers, extract structured data and classify documents.

> **Status:** early development. The project skeleton and tooling are in place; features are being
> built incrementally. Everything listed under "Planned features" is not implemented yet.

## Planned features

- Document upload and parsing (PDF, DOCX, Excel) with asynchronous processing through a message queue
- Hybrid (keyword + semantic) search over document chunks
- Question answering grounded in the documents, with citations
- Structured data extraction (e.g. contract fields to JSON) and document classification
- Scheduled reports and webhook integration
- Production concerns: rate limiting, caching, structured logging, tracing, metrics, tests

## Tech stack

| Area | Choice |
|---|---|
| Language | Python 3.12 |
| Web framework | [FastAPI](https://fastapi.tiangolo.com/) on [Uvicorn](https://www.uvicorn.org/) |
| Configuration | [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) (environment variables / `.env`) |
| Package & environment management | [uv](https://docs.astral.sh/uv/) |
| Linting & formatting | [Ruff](https://docs.astral.sh/ruff/) |
| Type checking | [mypy](https://mypy-lang.org/) (strict mode) |
| Testing | [pytest](https://docs.pytest.org/) + coverage |

More components (web framework, database, queue, vector store) will be added as the
corresponding features land.

## Getting started

### Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [Docker](https://docs.docker.com/get-docker/) (needed once the database is added)

### Setup

```bash
git clone https://github.com/NgHongMinh/DocuMindMain.git
cd DocuMindMain
uv sync                  # creates .venv and installs all dependencies
cp .env.example .env     # local configuration (never commit .env)
```

### Run the API

```bash
uv run uvicorn documind.main:create_app --factory --reload
```

Then open <http://localhost:8000/docs> for the interactive API documentation, or check
<http://localhost:8000/health/live>, which returns `{"status": "ok"}` while the process is up.

## Development

| Task | Command |
|---|---|
| Run the API (auto-reload) | `uv run uvicorn documind.main:create_app --factory --reload` |
| Lint | `uv run ruff check` |
| Format | `uv run ruff format` |
| Check formatting | `uv run ruff format --check` |
| Type check | `uv run mypy` |
| Run tests | `uv run pytest` |
| Run tests with coverage | `uv run pytest --cov` |

## Project layout

```
.
├── src/documind/   # application package
├── tests/          # automated tests
├── pyproject.toml  # project metadata and tool configuration
└── uv.lock         # locked dependency versions
```

## AI-assisted development

AI coding assistants are used in this project. How they are used, and how their output is
reviewed and verified, is documented in [AI_USAGE.md](AI_USAGE.md).

## License

[MIT](LICENSE)
