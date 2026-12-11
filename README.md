# ceng413-project: requirements, sprint and test tracker

CENG413 Software Quality Standards term project. A web app where a PM creates projects,
epics and sprints, a business analyst writes requirements with acceptance criteria, and a
QA analyst writes and runs test cases. Results roll up into a live requirement and sprint
status. Deployed on VibeHub.

Stack: Python 3.13, FastAPI, SQLAlchemy, PostgreSQL (VibeHub component), Jinja2 pages, pytest.

## Functional requirements (FR-01..24)

The brief (`Term Project/TermProject.pptx` in the course repo) names 24 required features
in five blocks, with one line per block and no separate list. We numbered them ourselves
from those lines, the roles slide, the traceability chain and the status rules. Each row says
where it is implemented and tested, so a change to a requirement shows what to touch.

### Block 1: Project and epic. Brief: "Create, edit, archive. Epics with priority."

| ID | Requirement | Status | Code / tests |
|---|---|---|---|
| FR-01 | PM creates a project with a name and description. | Done | `app/projects/routes.py`, `tests/test_projects.py` |
| FR-02 | PM edits a project's name and description. | Done | same |
| FR-03 | PM archives a project: it leaves the active list and becomes read-only until restored. | Done | same |
| FR-04 | PM adds and edits epics (main requirements) of a project, each with a priority (critical, high, medium, low); epics are listed by priority. | Done | same |

### Block 2: Requirements. Brief: "Create, edit, filter, see linked tests."

| ID | Requirement | Status | Code / tests |
|---|---|---|---|
| FR-05 | Business analyst creates a functional requirement under an epic, with a description and acceptance criteria. | To do | |
| FR-06 | Business analyst edits a requirement and its acceptance criteria. | To do | |
| FR-07 | Users filter a project's requirements by epic and by status. | To do | |
| FR-08 | A requirement's page lists its linked test cases with each one's latest result. | To do | |

### Block 3: Test cases. Brief: "Link to requirements, ordered steps, copy."

| ID | Requirement | Status | Code / tests |
|---|---|---|---|
| FR-09 | QA analyst creates and edits a test case (title, preconditions). | To do | |
| FR-10 | QA analyst links a test case to one or more requirements and can remove a link. | To do | |
| FR-11 | QA analyst adds steps to a test case, each with an action and an expected result. | To do | |
| FR-12 | QA analyst edits, deletes and reorders steps; the order is kept. | To do | |
| FR-13 | QA analyst copies a test case with its steps and requirement links into a new test case. | To do | |

### Block 4: Sprint. Brief: "Create, add and remove requirements, states."

| ID | Requirement | Status | Code / tests |
|---|---|---|---|
| FR-14 | PM creates and edits a sprint in a project (name, goal, start and end date). | To do | |
| FR-15 | PM adds requirements to a sprint. | To do | |
| FR-16 | PM removes requirements from a sprint. | To do | |
| FR-17 | A sprint moves through the states planned, active and closed. | To do | |

### Block 5: Execution and live status. Brief: "Step results, derived status, sprint board, history."

| ID | Requirement | Status | Code / tests |
|---|---|---|---|
| FR-18 | QA analyst runs a test case: records passed or failed for each step, with an optional actual-result note. | To do | |
| FR-19 | A test case's status is derived from its latest run: any failed step makes it failed, all steps passed makes it passed, otherwise not run. | Rule done, not yet used by pages | `app/status.py`, `tests/test_status.py` |
| FR-20 | A requirement's status is derived from its linked test cases: all passed is verified, any failed is failed, otherwise waiting. | Rule done, not yet used by pages | same |
| FR-21 | Statuses are computed from stored results, never typed in, so a new result shows on its requirement and sprint at once. | To do | |
| FR-22 | A sprint board shows the sprint's requirements grouped by status, with counts. | To do | |
| FR-23 | Every run is kept as history (when, who, step results); the latest run decides the status. | To do | |
| FR-24 | One view traces epic → requirement → test case → step → result. | To do | |

### Optional (after the required part works)

| ID | Feature |
|---|---|
| OPT-1 | Login and a role per project; for example a QA analyst cannot delete a requirement, and the server answers 403. |
| OPT-2 | Evidence attachments on test results, with size and type limits, stored so they survive a restart (object storage). |
| OPT-3 | AI suggestions (priority, draft test cases, sprint summary) that the user accepts or rejects; our own API key, never in the code. |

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
docker run --rm -p 8080:8080 ceng413-tracker
```

Open http://127.0.0.1:8080. Inside the container the app listens on `PORT`, default `8080`.

## Configuration

All settings come from environment variables; nothing is hardcoded.

| Variable | Set by | Purpose |
|---|---|---|
| `DATABASE_URL` | VibeHub, when the Postgres component is linked | Database connection. Never set it by hand or commit it. |
| `PORT` | optional | Container listen port, default `8080` (must match the VibeHub service port and `EXPOSE`). Local `uvicorn` uses 8000. |

## Deploying on VibeHub

- Link a **Postgres** component to the service. Without it data lives on container disk and is lost on every restart.
- Service port `8080`. Probes: `GET /healthz` (liveness), `GET /readyz` (readiness, checks the database).
- Set CPU and memory limits in the service settings on VibeHub.
- If the image scan reports a Debian (OS) package with a fixed version, set the date in the
  Dockerfile's `Debian security updates as of ...` line to today and rebuild. VibeHub caches
  build layers, so a plain rebuild keeps the old packages.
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
  build time (refreshed by changing the date line in the Dockerfile, see Deploying on
  VibeHub), app runs as an unprivileged user (UID 10001).
- **No pip in the runtime image.** The app never installs packages while running, and pip
  bundles its own copies of libraries (urllib3, msgpack, setuptools) that VibeHub's image scan
  reported as vulnerable. CI's `pip-audit` checks only `requirements.txt`; the VibeHub image
  scan checks everything in the image.

## AI use log

The brief allows AI assistants if we can explain every line and keep this log:
which tool, for what task, what we changed, and one mistake it made.

| Date | Tool | Task | What we changed | One mistake it made |
|---|---|---|---|---|
| 2026-12-06 | Claude Code (Claude Opus 5.5) | Project skeleton: FastAPI app, block 1 (projects and epics), status rules, tests, Dockerfile, CI, this README | Toprak chose the stack (FastAPI); review of the generated code pending | Put the local SQLite fallback file in the app folder, which the non-root container user cannot write, so the container crashed at startup without `DATABASE_URL`. The container smoke test caught it; the file moved to the temp folder |
| 2026-12-06 | Claude Code (Claude Opus 5.5) | Numbered FR-01..24 from the brief's block lines (table above) | Toprak confirmed the course repo is the only project material; review of the wording pending | Assumed a full FR list existed somewhere and told us to ask the instructor; the brief has only the block lines |
| 2026-12-06 | Claude Code (Claude Opus 5.5) | First VibeHub build: fixed the image scan and port findings | Toprak chose to fix all findings; pip removed from the runtime image, port changed to 8080 | Left pip in the runtime image, so its bundled urllib3, msgpack and setuptools failed VibeHub's image scan; it also exposed port 8000 while the VibeHub service expects 8080 |
| 2026-12-11 | Claude Code (Claude Opus 5.5) | First build from `main`: fixed the libc image scan finding | Toprak chose to fix it; a dated line in the Dockerfile now forces fresh Debian updates | Said a plain rebuild would pick up new Debian fixes through `apt-get upgrade`; VibeHub reused the cached layer from 2026-12-06, so the old libc stayed and the scan blocked the build |
