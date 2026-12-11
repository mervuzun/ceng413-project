# CLAUDE.md

Notes for Claude Code (or any AI assistant) working in this repository. People on the team:
read `docs/ILERLEME.md` (Turkish) for the status, the presentation split and the to-do list.

## The project

- Term project for CENG413 Software Quality Standards (Okan University, fall 2026), a group
  of four. A tracker for requirements, sprints and tests.
- The brief is the course repo `mehmet-kahraman/okan-uni-ceng413`, file
  `Term Project/TermProject.pptx`. It describes five blocks but has no written FR list; the
  team numbered the 24 required features FR-01..24 itself (table in `README.md`).
- Status on 2026-12-11: FR-01..24 and OPT-1 (sign-in and a role per project) are done and
  live as release 20261211.5. OPT-2 and OPT-3 are not started (README, "Optional").
- Live site: https://ceng413-220212020.okan-uni.atptech.services
- GitHub: `mervuzun/ceng413-project`. Code changes go through a branch and a pull request;
  CI must pass before merging.

## How to work with the team

- Explain things in Turkish. Keep code, commit messages and `README.md` in English;
  `docs/ILERLEME.md` stays Turkish.
- In the demo the instructor may ask about any line. Explain every change so the person
  can defend it, and do not add code nobody asked for.
- Ask before every commit, push, VibeHub build and deploy.

## Rules from the instructor

- Never print, share or commit a token or a password. `.mcp.json` (your VibeHub agent token)
  and `.env*` are git-ignored; keep them that way. The demo password is not in the repo.
- Read AI suggestions before applying them: the person is responsible for what the agent
  changes.
- Close every critical and high finding (bandit, pip-audit, VibeHub scans) before
  submission. Fix the cause; do not silence a finding with `# nosec`.
- Add a row to the README's "AI use log" for each AI-assisted change: date, tool, task,
  what we changed, one mistake the AI made.

## Commands (PowerShell, repo root)

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --reload    # http://127.0.0.1:8000
.venv\Scripts\python.exe -m pytest
.venv\Scripts\bandit.exe -c pyproject.toml -r app
.venv\Scripts\pip-audit.exe --disable-pip -r requirements.txt
docker build -t ceng413-tracker .
```

CI (`.github/workflows/ci.yml`) runs the same four checks on every pull request and every
push to `main`. Without `DATABASE_URL` the app uses a SQLite file in the temp folder.

## Code map

- `app/<block>/models.py` (tables) and `routes.py` (pages) for each block: `projects/` (1),
  `requirements/` (2), `testcases/` (3), `sprints/` (4), `execution/` (5).
- `app/auth/`: OPT-1. `access.py` holds the whole role matrix (pm, analyst, qa).
- `app/status.py`: status rules as pure functions. `app/execution/live_status.py` applies them.
- `app/common.py`: helpers shared by routes. `app/main.py`: probes, table creation, routers,
  the Origin check, error pages.
- `app/templates/`: Jinja2 pages per block; `_macros.html` has the project tabs and badges.
- `tests/`: one file per block. `conftest.py` fixtures: `client` (signed in as "ayse"),
  `anonymous`, `browser(username, name)` for more users. `helpers.py` makes data over HTTP.

## Conventions that matter

- **Database:** tables are created at startup with `create_all`; there is no migration tool.
  Only add new tables. Never rename, change or drop a column of an existing table: the live
  Postgres already has them.
- **Roles:** every route takes `user: CurrentUser`, loads the project and calls
  `project_access(session, project, user, Action...)`. The server answers 403; hiding a
  button is only cosmetic. Change who may do what only in `app/auth/access.py`.
- **Statuses** (test passed/failed, requirement verified/failed/waiting) are computed on every
  request and never stored.
- **Forms:** POST validates, saves and redirects with 303, or shows the form again with the
  error and 400. Missing things are 404; an archived project or a closed sprint is 409.
- **Origin check:** a POST whose `Origin` is another site gets 403. Scripts and tools that
  post forms must send `Origin` equal to the site.
- **Passwords:** form fields use `SecretField` (default None), which keeps bandit B107 quiet
  without `# nosec`. Hashing is stdlib scrypt.
- **Templates** autoescape; never mark user text `|safe`. Tests check some exact page text,
  so run `pytest` after any template change.
- **Dependencies** are pinned with hashes; see README, "Dependencies", to change them.

## VibeHub (build and deploy)

- Project "CENG413 - 220212020", service `app-220212020-web`, port 8080, probes `/healthz`
  and `/readyz`. A Postgres component is linked and injects `DATABASE_URL`: never set it or
  any PG variable by hand.
- Each person connects their own Claude Code with their own VibeHub agent token in
  `.mcp.json`. Follow the VibeHub MCP server's instructions and guidance packs
  (`.vibehub/packs/` is a git-ignored local cache).
- Builds clone `main` from GitHub, so push first. Flow: trigger the build, wait for the end,
  read the logs of secret-scan, sast, sca, image-scan and build-gate, report them, deploy
  only after an explicit yes, then check the pod is ready, `/healthz`, `/readyz` and the
  pod logs.
- Debian findings without a published fix (NOFIX) do not block. If image-scan blocks a
  Debian package that has a fix, change the date in the Dockerfile line
  `Debian security updates as of ...`: VibeHub caches build layers.
- `scripts/` is not in the image (the Dockerfile copies only `app/`), so a change there
  needs no build.

## Demo accounts

- On the live site: `demo.pm` (project manager), `demo.ba` (business analyst) and `demo.qa`
  (QA analyst), all in "Demo project". Sign-in uses the username, not an email.
- A person creates them by hand in a browser (steps in `docs/ILERLEME.md`, "Demo
  hesapları"). Get the password from the team, never from a file. An AI agent must not type
  passwords into the live site.
- `scripts/create_demo_accounts.py` does the same setup on a local copy
  (`http://127.0.0.1:8000`). It does not work on the live site: Cloudflare in front of it
  refuses non-browser requests ("error code: 1010") before they reach the app. Do not try to
  get around that check.

## Known limits (by design; say so in the demo)

- No password reset (no email), no site admin. Roles are per project: whoever creates a
  project is its PM, and a project always keeps at least one PM.
- Test cases and sprints cannot be deleted; requirements (the OPT-1 example) and steps can.
- Projects created before OPT-1 have no members, so nobody sees them. On the live site that
  is only the archived smoke-test project.

## What is left

Handed over on 2026-12-11. Live is release 20261211.5 (`main` at that time); everything after
it on `main` is docs and the local demo script, so nothing waits for a build. Next, in order:

1. The demo accounts do not exist on the live site yet. A person creates them in a browser
   (`docs/ILERLEME.md`, "Demo hesapları") and checks the roles once with all three.
2. The rest of the checklist in `docs/ILERLEME.md` ("Yapılacaklar"): each person reads and
   can explain their block, the team reviews the FR wording, prepares the slides and updates
   the AI use log rows that still say the review is pending.
3. OPT-2 and OPT-3 only if the team wants them.
