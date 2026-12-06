# ceng413-project: requirements, sprint and test tracker

CENG413 Software Quality Standards term project. A web app where a PM creates projects,
epics and sprints, a business analyst writes requirements with acceptance criteria, and a
QA analyst writes and runs test cases. Results roll up into a live requirement and sprint
status. Deployed on VibeHub.

Stack: Python 3.13, FastAPI, SQLAlchemy, PostgreSQL (VibeHub component), Jinja2 pages, pytest.

## Progress

| Block (brief) | Features | Status |
|---|---|---|
| 1. Project and epic | FR-01..04 | Skeleton done: create, edit, archive/restore, epics with priority |
| 2. Requirements | FR-05..08 | To do |
| 3. Test cases | FR-09..13 | To do |
| 4. Sprint | FR-14..17 | To do |
| 5. Execution and live status | FR-18..24 | Status rules done (`app/status.py`); screens to do |

## Run locally

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --require-hashes -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. Without `DATABASE_URL` the app uses a SQLite file in the
system temp folder (`ceng413-tracker.db`); the page footer shows which database is in use.

## Tests and security checks

The same commands run in CI (`.github/workflows/ci.yml`) on every push and pull request:

```bash
pytest                                        # unit and HTTP tests
bandit -c pyproject.toml -r app               # code security scan
pip-audit --disable-pip -r requirements.txt   # known vulnerabilities in dependencies
docker build -t ceng413-tracker .             # image builds
```

## Run with Docker

```bash
docker build -t ceng413-tracker .
docker run --rm -p 8000:8000 ceng413-tracker
```

## Configuration

All settings come from environment variables; nothing is hardcoded.

| Variable | Set by | Purpose |
|---|---|---|
| `DATABASE_URL` | VibeHub, when the Postgres component is linked | Database connection. Never set it by hand or commit it. |
| `PORT` | optional | Listen port, default `8000` (must match the VibeHub service port and `EXPOSE`). |

## Deploying on VibeHub

- Link a **Postgres** component to the service. Without it data lives on container disk and is lost on every restart.
- Service port `8000`. Probes: `GET /healthz` (liveness), `GET /readyz` (readiness, checks the database).
- Set CPU and memory limits in the service settings on VibeHub.
- VibeHub builds from the `main` branch on GitHub: push first, then build and deploy.
- `.vibehub/` holds VibeHub's reference samples only. It is not part of the app or the image.

## Project structure

```
app/
  main.py          entry point: probes, table creation, routers, error page
  config.py        settings from environment variables
  db.py            engine, sessions, Base for all models
  status.py        derived status rules (pure functions, no database)
  web.py           shared templates
  projects/        block 1: models.py (tables) + routes.py (pages)
  templates/       Jinja2 pages, one folder per block
tests/             pytest tests, one file per area
```

### Adding a block

Copy the pattern of `app/projects/`:

1. `app/<block>/models.py`: tables that inherit from `app.db.Base`.
2. `app/<block>/routes.py`: an `APIRouter`. GET shows a page; POST validates, saves, and
   redirects (303), or shows the form again with an error (400).
3. In `app/main.py`: import the models module (so its tables get created) and
   `app.include_router(...)`.
4. `app/templates/<block>/`: pages that extend `base.html`.
5. `tests/test_<block>.py`: tests through the HTTP routes, using the `client` fixture.

## Dependencies

`requirements.in` lists direct runtime dependencies; `requirements.txt` pins every package
(including transitive ones) with hashes, and the Dockerfile installs only from it.
`requirements-dev.in` / `requirements-dev.txt` do the same for test and scan tools.
After editing a `.in` file, re-resolve and commit both files together:

```bash
python -m pip install uv
uv pip compile requirements.in --universal --python-version 3.13 --generate-hashes --no-header -o requirements.txt
uv pip compile requirements-dev.in --universal --python-version 3.13 --generate-hashes --no-header -o requirements-dev.txt
```

## Design decisions

- **Tables are created at startup** (`Base.metadata.create_all`). It adds new tables but
  never changes existing ones. Once real data is on VibeHub, changing a column needs a
  migration tool (Alembic); adding a new table does not.
- **Status precedence**: a failed test outweighs tests that have not run, so the requirement
  is `failed`. A requirement with no linked tests is `waiting`. A test with no steps is `not_run`.
- **Server-rendered pages** (Jinja2 forms), no JavaScript framework: less code to explain,
  and Jinja2 autoescaping blocks HTML injection.
- **Archived projects are read-only** until restored (the server answers 409).
- **Pinned base image** `python:3.13.18-slim-trixie`, Debian security updates applied at
  build time, app runs as an unprivileged user (UID 10001).

## AI use log

The brief allows AI assistants if we can explain every line and keep this log:
which tool, for what task, what we changed, and one mistake it made.

| Date | Tool | Task | What we changed | One mistake it made |
|---|---|---|---|---|
| 2026-12-06 | Claude Code (Claude Opus 5.5) | Project skeleton: FastAPI app, block 1 (projects and epics), status rules, tests, Dockerfile, CI, this README | Toprak chose the stack (FastAPI); review of the generated code pending | Put the local SQLite fallback file in the app folder, which the non-root container user cannot write, so the container crashed at startup without `DATABASE_URL`. The container smoke test caught it; the file moved to the temp folder |
