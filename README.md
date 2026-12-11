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
| Database | [PostgreSQL 17](https://www.postgresql.org/) via Docker Compose |
| Data access | [SQLAlchemy 2](https://docs.sqlalchemy.org/) (async, [asyncpg](https://magicstack.github.io/asyncpg/) driver) |
| Migrations | [Alembic](https://alembic.sqlalchemy.org/) |
| Package & environment management | [uv](https://docs.astral.sh/uv/) |
| Linting & formatting | [Ruff](https://docs.astral.sh/ruff/) |
| Type checking | [mypy](https://mypy-lang.org/) (strict mode) |
| Testing | [pytest](https://docs.pytest.org/) + coverage |

More components (queue, cache, vector store) will be added as the corresponding features land.

## Getting started

### Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [Docker](https://docs.docker.com/get-docker/) with Docker Compose v2

### Setup

```bash
git clone https://github.com/NgHongMinh/DocuMindMain.git
cd DocuMindMain
uv sync                  # creates .venv and installs all dependencies
cp .env.example .env     # local configuration (never commit .env)
```

### Start the database

```bash
docker compose --profile core up -d --wait   # PostgreSQL on 127.0.0.1:5432
uv run alembic upgrade head                  # apply database migrations
```

The container is memory-limited (192 MB) and tuned for a small development machine. On its first
start with an empty volume it also creates a separate `documind_test` database used by the
integration tests; if your volume predates that, create it once with
`docker compose exec postgres createdb -U documind documind_test`. Stop it
with `docker compose --profile core stop`; data is kept in the `postgres-data` volume (`down -v`
deletes it).

Use `127.0.0.1` rather than `localhost` in `DATABASE_URL`: the port is published on IPv4 loopback
only, and on some systems (notably Windows) resolving `localhost` to IPv6 first adds a delay of
about two seconds to every new connection.

### Run the API

```bash
uv run uvicorn documind.main:create_app --factory --reload
```

Then open <http://localhost:8000/docs> for the interactive API documentation, or check
the health endpoints:

- <http://localhost:8000/health/live> returns `{"status": "ok"}` while the process is up.
- <http://localhost:8000/health/ready> also checks the database and returns HTTP 503 with
  `"status": "unavailable"` if it cannot be reached.

## API

Interactive documentation is served at `/docs` (Swagger UI) and `/redoc`.

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/documents` | Create a document (metadata only). Returns `201` with a `Location` header. |
| `GET` | `/api/v1/documents?limit=20` | List documents, newest first. `limit` is 1–100 (default 20). |
| `GET` | `/api/v1/documents/{id}` | Get one document, or `404` if it does not exist. |
| `PATCH` | `/api/v1/documents/{id}` | Update `title`, `doc_type` and/or `issued_date`; omitted fields stay unchanged. |
| `DELETE` | `/api/v1/documents/{id}` | Soft-delete a document (`204`). It then behaves as if it did not exist. |
| `GET` | `/health/live`, `/health/ready` | Liveness and readiness (database) checks. |

`doc_type` is one of `law`, `decree`, `circular`, `contract`, `other`. `status` and
`source_format` are read-only: they will be set by file upload and background processing.
Pagination, filtering and sorting of the list endpoint, and a standard error format, are under
development.

Example:

```bash
curl -i -X POST http://localhost:8000/api/v1/documents \
  -H "Content-Type: application/json" \
  -d '{"title": "Labour Code", "doc_type": "law", "issued_date": "2019-11-20"}'
```

## Development

| Task | Command |
|---|---|
| Run the API (auto-reload) | `uv run uvicorn documind.main:create_app --factory --reload` |
| Lint | `uv run ruff check` |
| Format | `uv run ruff format` |
| Check formatting | `uv run ruff format --check` |
| Type check | `uv run mypy` |
| Run tests (needs the database running) | `uv run pytest` |
| Run only tests that need no database | `uv run pytest -m "not integration"` |
| Run tests with coverage | `uv run pytest --cov` |
| Apply migrations | `uv run alembic upgrade head` |
| Create a migration from model changes | `uv run alembic revision --autogenerate -m "<message>"` |
| Check that models and migrations agree | `uv run alembic check` |

Integration tests run against `postgresql+asyncpg://documind:documind@127.0.0.1:5432/documind_test`
by default. The tests do not read `.env`, so if you changed the database credentials or port, set
`TEST_DATABASE_URL` accordingly. Its database name must end with `_test`, because the tests drop
and recreate the schema.

Always review autogenerated migrations before applying them. For example, Alembic does not drop
PostgreSQL enum types in `downgrade()` on its own.

## Project layout

```
.
├── src/documind/       # application package
│   ├── core/           # settings and application errors
│   ├── db/             # SQLAlchemy base, engine and session
│   ├── documents/      # document feature: model, schemas, repository, service, router
│   └── health/         # liveness and readiness endpoints
├── migrations/         # Alembic migration environment and versions
├── tests/
│   ├── unit/           # fast tests, no external services
│   └── integration/    # tests against a real PostgreSQL database
├── docker/postgres/    # database initialisation scripts
├── compose.yaml        # local services (profile "core": PostgreSQL)
├── alembic.ini         # Alembic configuration
├── pyproject.toml      # project metadata and tool configuration
└── uv.lock             # locked dependency versions
```

## AI-assisted development

AI coding assistants are used in this project. How they are used, and how their output is
reviewed and verified, is documented in [AI_USAGE.md](AI_USAGE.md).

## License

[MIT](LICENSE)
