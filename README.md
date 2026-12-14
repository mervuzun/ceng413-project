# ceng413-project: requirements, sprint and test tracker

CENG413 Software Quality Standards term project. A web app where a PM creates projects,
epics and sprints, a business analyst writes requirements with acceptance criteria, and a
QA analyst writes and runs test cases. Results roll up into a live requirement and sprint
status. Deployed on VibeHub.

Stack: Python 3.13, FastAPI, SQLAlchemy, PostgreSQL (VibeHub component), Jinja2 pages, pytest.

All 24 required features (FR-01..24) and the optional OPT-1 (sign-in and a role per project)
are implemented and tested. Where the team stands and what is left to do (in Turkish, for the
group): [`docs/ILERLEME.md`](docs/ILERLEME.md).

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
| FR-05 | Business analyst creates a functional requirement under an epic, with a description and acceptance criteria. | Done | `app/requirements/`, `tests/test_requirements.py` |
| FR-06 | Business analyst edits a requirement and its acceptance criteria. | Done | same |
| FR-07 | Users filter a project's requirements by epic and by status. | Done | same; status filter in `tests/test_execution.py` |
| FR-08 | A requirement's page lists its linked test cases with each one's latest result. | Done | `app/requirements/routes.py`, `tests/test_execution.py` |

### Block 3: Test cases. Brief: "Link to requirements, ordered steps, copy."

| ID | Requirement | Status | Code / tests |
|---|---|---|---|
| FR-09 | QA analyst creates and edits a test case (title, preconditions). Requirements can be linked already in the create form (optional). A test case can also be deleted, with its steps, runs and links. | Done | `app/testcases/`, `tests/test_testcases.py` |
| FR-10 | QA analyst links a test case to one or more requirements and can remove a link. Links can also be made while creating the test case. | Done | same |
| FR-11 | QA analyst adds steps to a test case, each with an action and an expected result. | Done | same |
| FR-12 | QA analyst edits, deletes and reorders steps; the order is kept. | Done | same |
| FR-13 | QA analyst copies a test case with its steps and requirement links into a new test case. | Done | same |

### Block 4: Sprint. Brief: "Create, add and remove requirements, states."

| ID | Requirement | Status | Code / tests |
|---|---|---|---|
| FR-14 | PM creates and edits a sprint in a project (name, goal, start and end date). | Done | `app/sprints/`, `tests/test_sprints.py` |
| FR-15 | PM adds requirements to a sprint. | Done | same |
| FR-16 | PM removes requirements from a sprint. | Done | same |
| FR-17 | A sprint moves through the states planned, active and closed. | Done | same |

### Block 5: Execution and live status. Brief: "Step results, derived status, sprint board, history."

| ID | Requirement | Status | Code / tests |
|---|---|---|---|
| FR-18 | QA analyst runs a test case: records passed or failed for each step, with an optional actual-result note. | Done | `app/execution/`, `tests/test_execution.py` |
| FR-19 | A test case's status is derived from its latest run: any failed step makes it failed, all steps passed makes it passed, otherwise not run. | Done | rules in `app/status.py` (`tests/test_status.py`), applied in `app/execution/live_status.py` |
| FR-20 | A requirement's status is derived from its linked test cases: all passed is verified, any failed is failed, otherwise waiting. | Done | same |
| FR-21 | Statuses are computed from stored results, never typed in, so a new result shows on its requirement and sprint at once. | Done | `app/execution/live_status.py`, `tests/test_execution.py` |
| FR-22 | A sprint board shows the sprint's requirements grouped by status, with counts. | Done | `app/execution/routes.py`, `tests/test_execution.py` |
| FR-23 | Every run is kept as history (when, who, step results); the latest run decides the status. | Done | same |
| FR-24 | One view traces epic → requirement → test case → step → result. | Done | same |

### Optional (after the required part works)

| ID | Feature | Status | Code / tests |
|---|---|---|---|
| OPT-1 | Login and a role per project; for example a QA analyst cannot delete a requirement, and the server answers 403. | Done | `app/auth/`, `tests/test_auth.py`, `tests/test_roles.py` |
| OPT-2 | Evidence attachments on test results, with size and type limits, stored so they survive a restart (object storage). | Not started | |
| OPT-3 | AI suggestions (priority, draft test cases, sprint summary) that the user accepts or rejects; our own API key, never in the code. | Not started | |

## Roles (OPT-1)

Everyone signs up with a full name, username, email, password and one security question
(see "Password reset" below). Whoever creates a project is its project
manager and adds the others on the project's Members tab, each with one role:

| Role | Can change | Gets 403 for |
|---|---|---|
| Project manager | Everything: project, epics, sprints, members, and all the work below | nothing |
| Business analyst | Requirements (create, edit, delete) | test cases, runs, epics, sprints, members |
| QA analyst | Test cases (create, edit, delete), steps, links to requirements, copies, test runs | requirements, epics, sprints, members |

Every member can see every page of the project; users who are not members get 403 and do
not see it in their list. Pages show only the buttons the role can use, and the server checks
again on every request, so a hand-made request gets 403 too
(`tests/test_roles.py::test_qa_analyst_cannot_delete_a_requirement` is the brief's example).
The rules are in one place: `app/auth/access.py`.

### Password reset

The app sends no email, so "Forgot password?" on the sign-in page uses a security question:
the user types their username, answers the one question they picked at sign-up, and sets a
new password (same rule as sign-up). A successful reset signs the account out on every
browser. Signed-in users pick or change their question on "Account security" (top bar); it
asks for the current password. Accounts made before this feature, the demo accounts too,
have no question until they add one.

A security question is a weak secret: answers such as a pet's name can be guessed or found
online. What we did about it:

- the answer is stored only as a salted scrypt hash (like a password), never as text, and is
  compared in constant time;
- each user has exactly one question, and the reset page shows only that one;
- five wrong answers in 15 minutes lock the reset of that account for 15 minutes (429), even
  for the right answer;
- case, extra spaces and the Turkish dotted/dotless i are ignored, so users do not lock
  themselves out by typing "Isparta" instead of "ISPARTA";
- the email is required and unique but is not used for reset.

Known limits: one guess every three minutes is still possible over a long time, the username
step tells whether an account has a question, and anyone who knows the answer can take over
the account. A reset by email or by an admin would be stronger; the app has neither.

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

Open http://127.0.0.1:8000, create an account, then a project. Without `DATABASE_URL` the
app uses a SQLite file in the system temp folder (`ceng413-tracker.db`); the page footer
shows which database is in use.

## Pages

Every page needs a signed-in user. Every page of a project has tabs for the overview,
requirements, test cases, sprints, traceability and members.

| Page | URL | FR |
|---|---|---|
| Sign in, create an account | `/login`, `/register` | OPT-1 |
| My projects (active or archived), with my role in each | `/projects` | 01–03 |
| Project overview: status numbers, progress, epics | `/projects/{id}` | 04, 21 |
| Members and roles | `/projects/{id}/members` | OPT-1 |
| Requirements: filter by epic or status, add | `/projects/{id}/requirements` | 05, 07 |
| Requirement with its linked tests | `/requirements/{id}` | 06, 08 |
| Test cases | `/projects/{id}/testcases` | 09 |
| Test case: links, steps, copy | `/testcases/{id}` | 09–13 |
| Run a test case | `/testcases/{id}/run` | 18 |
| Run history | `/testcases/{id}/runs` | 23 |
| Sprints | `/projects/{id}/sprints` | 14 |
| Sprint: requirements, start or close | `/sprints/{id}` | 14–17 |
| Sprint board | `/sprints/{id}/board` | 22 |
| Traceability | `/projects/{id}/trace` | 24 |

The demo the brief asks for: create a project and an epic, write a requirement, write a
test case with steps and link it, put the requirement in a sprint, run the test with one
step failed, and watch the requirement move to the failed column of the sprint board.
`tests/test_execution.py::test_one_failed_step_fails_the_test_requirement_and_board`
runs the same path.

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
  db.py            engine, sessions, Base for all models, TITLE_MAX, utc_now
  common.py        helpers all routes share: session, form checks, 404 and 409, redirect
  auth/            OPT-1: users, sign-in sessions, members; access.py decides who may do what
  status.py        derived status rules (pure functions, no database)
  web.py           shared templates
  projects/        block 1: projects and epics
  requirements/    block 2: requirements
  testcases/       block 3: test cases, steps, links to requirements
  sprints/         block 4: sprints
  execution/       block 5: runs, live_status.py, sprint board, history, traceability
  templates/       Jinja2 pages, one folder per block; _macros.html holds shared pieces
tests/             pytest tests, one file per block; helpers.py makes test data through HTTP
```

Each block folder has `models.py` (tables) and `routes.py` (pages).

### Adding a feature

Copy the pattern of an existing block, for example `app/sprints/`:

1. `app/<block>/models.py`: tables that inherit from `app.db.Base`. Prefer new tables:
   a column added to an existing table needs a startup step (see Design decisions).
2. `app/<block>/routes.py`: an `APIRouter`. GET shows a page; POST validates, saves, and
   redirects (303), or shows the form again with an error (400). Use the helpers in
   `app/common.py` (`get_or_404`, `ensure_not_archived`, `validate_title`, `redirect_to`).
   Every route takes `user: CurrentUser` (sign-in required) and calls
   `project_access(session, project, user, Action...)` from `app/auth/access.py` before it
   changes anything; pass the returned `access` to the page so it shows only usable buttons.
3. In `app/main.py`: import the models module (so its tables get created) and
   `app.include_router(...)`.
4. `app/templates/<block>/`: pages that extend `base.html`. `_macros.html` has the project
   tabs (`project_header`), status badges (`status_badge`) and run labels (`run_label`).
5. `tests/test_<block>.py`: tests through the HTTP routes, using the `client` fixture and
   the helpers in `tests/helpers.py`.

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
  never changes existing ones. The one added column so far, `users.email`, comes from
  `ensure_user_email_column` in `app/db.py`, which runs right after `create_all`: if the column
  or its unique index is missing it adds them (Postgres: `IF NOT EXISTS` and a 5 s lock
  timeout; SQLite: checks the column first). It sends no SQL once both exist. The column is
  nullable, so older accounts keep working. Renaming or changing a column would need a
  migration tool (Alembic).
- **Status precedence**: a failed test outweighs tests that have not run, so the requirement
  is `failed`. A requirement with no linked tests is `waiting`. A test with no steps is `not_run`.
- **Status is never stored.** Every page asks `app/execution/live_status.py`, which applies
  the `app/status.py` rules to the latest run of each test case. A saved result shows on
  the requirement, the sprint and the board at the next page load; there is no cache to go
  stale, and nobody can type a status in.
- **A run copies the step text.** Each step result keeps the action and expected result as
  they were during the run, so editing or deleting a step later does not rewrite history.
  `step_id` still points at the live step for the traceability view (NULL once the step is
  deleted).
- **A run needs at least one step result.** Steps left as "not run" keep the test from passing.
- **Links stay inside one project**: a test case links only requirements of its own project,
  and a sprint holds only its project's requirements. A requirement can be in several
  sprints, so unfinished work can move on to the next one.
- **Sprint states only move forward** (planned → active → closed). A closed sprint is a
  record of what was delivered and cannot change (409).
- **A copied test case has no runs**: it gets the steps and requirement links, and its
  status starts as `not_run`.
- **Blocks 2–5 and OPT-1 added tables only** (`users`, `login_sessions`, `project_members` for
  OPT-1). Password reset added `security_answers` and `reset_failures` and the nullable
  column `users.email` (see above).
- **Sign-up checks every field on the server** (`app/auth/validation.py`); HTML attributes are
  only hints. Passwords: 8 to 128 characters, no whitespace at all, a lowercase letter, an
  uppercase letter and a digit (Python's `islower`/`isupper`/`isdigit`, so Turkish letters
  count), not equal to the username or email ignoring case. A password is never trimmed.
  The stricter username rule applies only to sign-up, so older usernames such as `demo.pm`
  keep signing in.
- **Sign-in sessions live in the database** (`login_sessions`), not in process memory or a
  signed cookie: any pod can serve any request, a restart signs nobody out, signing out ends
  the session on the server, and no extra secret needs to be configured. The cookie holds a
  random 256-bit token; the database keeps only its SHA-256 hash. The cookie is `HttpOnly`,
  `SameSite=Lax`, and `Secure` when the site runs on HTTPS. Sessions last 7 days.
- **Passwords are hashed with scrypt** from Python's standard library (random salt per
  password, cost settings stored in each hash), so OPT-1 added no dependency. A wrong
  username and a wrong password get the same message and take the same time.
- **Sign-in is limited per username**: five failed sign-ins for one username in 15 minutes
  lock it for 15 minutes (429, "Too many attempts. Try again in 15 minutes."), even for the
  right password. The table `login_failures` keeps the typed username (lower case, cut to 32
  characters), not a user id, so unknown usernames are counted and locked the same way and
  the lock does not reveal which accounts exist. The password is hashed on every attempt,
  locked or not, so the response time reveals nothing either. Locked attempts are not counted,
  so the lock ends exactly 15 minutes after the fifth failure; a successful sign-in clears the
  username's count, and every failure deletes rows older than 15 minutes.
  Known limit: anyone can lock someone else's username for 15 minutes by typing wrong
  passwords for it, because the lock is per username, not per client address. A password
  reset does not lift the lock.
- **Cross-site form posts are refused** (403) when the browser's `Origin` header names
  another site; together with `SameSite=Lax` this stops CSRF without hidden form tokens.
- **Who ran a test comes from the login.** The run form no longer has a "run by" field, so
  nobody can record a run in someone else's name.
- **A project keeps at least one project manager**: the last one cannot be removed or demoted.
- **Projects created before OPT-1 have no members**, so nobody sees them. The only such project
  on VibeHub was the archived smoke-test project.
- **Server-rendered pages** (Jinja2 forms), no JavaScript framework: less code to explain,
  and Jinja2 autoescaping blocks HTML injection. One stylesheet in `base.html` (colour and
  spacing variables at the top) styles every page.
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
| 2026-12-11 | Claude Code (Claude Opus 5.5) | Blocks 2–5 (FR-05..24): requirements, test cases, sprints, runs, live status, board, history, traceability; tests; `docs/ILERLEME.md` | Toprak asked for all remaining blocks so the group can split them for the presentation; each member's review of their block is pending | When a project had no epics, the requirements page showed only a hint, so a rejected form returned 400 without any error message. A test caught it; the hint now shows the error too |
| 2026-12-11 | Claude Code (Claude Opus 5.5) | OPT-1 (sign-in, sessions, roles per project, Members tab, requirement delete) and a new look for every page; tests | Toprak asked for OPT-1 and a professional interface; the group's review is pending | The active tab's underline used a -1px margin inside a tab bar that scrolls sideways, so every project page showed a small vertical scroll arrow. The browser check caught it; the bar now draws its base line inside itself |
| 2026-12-11 | Claude Code (Claude Opus 5.5) | Demo account script (`scripts/create_demo_accounts.py`), `CLAUDE.md` for the handover, demo account docs | Toprak asked for ready demo.pm, demo.ba and demo.qa accounts; they were created by hand on the live site, the script runs only on a local copy | Wrote the script for the live site without checking that Cloudflare refuses non-browser requests ("error code: 1010"); it got 403 there, so the default became localhost and the docs say to use a browser |
| 2026-12-11 | Claude Code (Claude Opus 5.5) | Sprints, requirements and test cases lists: a click anywhere on a row opens the item | Oğuz asked for it; one shared CSS rule `tr.row-link` in `base.html` (stretched link, no JavaScript); the sprint's Board button stays separate; the group's review is pending | None noticed in this change |
| 2026-12-11 | Claude Code (Claude Opus 5.5) | Optionally link requirements while creating a test case | Oğuz asked for it; checkboxes on the add form, server-side check that the requirements belong to the project; linking stays optional; the group's review is pending | None noticed in this change |
| 2026-12-11 | Claude Code (Claude Opus 5.5) | Delete a test case | Oğuz asked for it; new delete route with a confirm box, its steps, runs and links go with it; README and CLAUDE.md limits updated; the group's review is pending | None noticed in this change |
| 2026-12-11 | Claude Code (Claude Opus 5.5) | Run history button and the last three runs on the test case page | Oğuz asked for it; button next to Edit and Copy, a card with the latest runs; the group's review is pending | None noticed in this change |
| 2026-12-14 | Claude Code (Claude Opus 5.5) | Sign-up checks (full name, username, email, password rule), one security question, forgot password with a 15-minute lock after five wrong answers, Account security page, `users.email` added at startup; tests | Oğuz asked for it after the group agreed to change the schema; Oğuz approved the startup step (Postgres `IF NOT EXISTS` and a 5 s lock timeout, SQLite column check) and the same message for unknown usernames before any code was written; the group's review is pending | In the new email test it wrote `status == 400 and "Email" in text or "valid email" in text`; because `and` binds tighter than `or`, the check passed whatever the status code was. It saw this when it read the test again and split it into two exact checks |
| 2026-12-14 | Claude Code (Claude Opus 5.5) | Sign-in limit: five failed sign-ins for one username in 15 minutes lock it for 15 minutes (429); new table `login_failures`; tests | Oğuz asked for it and set the rules (no foreign key, so unknown usernames lock the same way; locked tries not counted; hash on every try; old rows deleted); the group's review is pending | None noticed in this change |
