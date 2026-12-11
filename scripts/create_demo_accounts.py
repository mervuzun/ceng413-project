"""Create three demo accounts and a shared demo project on a local copy of the tracker.

For a local copy (uvicorn on http://127.0.0.1:8000) or another site without a bot check.
The live site sits behind Cloudflare, which refuses non-browser requests ("error code:
1010"), so there the accounts are made by hand in a browser (docs/ILERLEME.md).

Run it yourself; it asks for one password and does not show or store it:

    .venv\\Scripts\\python.exe scripts\\create_demo_accounts.py [SITE_URL]

All three accounts get that password:

    demo.pm  Project manager  (creates "Demo project")
    demo.ba  Business analyst in "Demo project"
    demo.qa  QA analyst       in "Demo project"

Safe to run again: an existing account is signed in instead of created, and an existing
"Demo project" and its members are reused. Only the Python standard library is used.
"""

import getpass
import html
import http.cookiejar
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_SITE = "http://127.0.0.1:8000"
PROJECT_NAME = "Demo project"
PROJECT_DESCRIPTION = "Shared demo project: demo.pm is project manager, demo.ba business analyst, demo.qa QA analyst."
# username, full name, role in the demo project
ACCOUNTS = [
    ("demo.pm", "Demo PM", "pm"),
    ("demo.ba", "Demo Analyst", "analyst"),
    ("demo.qa", "Demo QA", "qa"),
]
ROLE_LABELS = {"pm": "Project manager", "analyst": "Business analyst", "qa": "QA analyst"}


class Browser:
    """One signed-in visitor: keeps its own session cookie, posts forms like a browser does."""

    def __init__(self, site: str):
        self.site = site.rstrip("/")
        cookies = urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        self.opener = urllib.request.build_opener(cookies)

    def open(self, path: str, form: dict | None = None) -> tuple[int, str, str]:
        """Return (status, final URL after redirects, page text)."""
        data = urllib.parse.urlencode(form).encode() if form is not None else None
        request = urllib.request.Request(self.site + path, data=data)
        # Browsers send Origin with every form post; the site refuses posts from other sites.
        request.add_header("Origin", self.site)
        try:
            with self.opener.open(request, timeout=30) as response:
                return response.status, response.geturl(), response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            return error.code, error.geturl(), error.read().decode("utf-8", "replace")


def error_on(page: str) -> str:
    """The red error line a form shows, as plain text."""
    match = re.search(r'<p class="error" role="alert">(.*?)</p>', page, re.S)
    return html.unescape(match.group(1)).strip() if match else ""


def sign_in(site: str, username: str, full_name: str, password: str) -> tuple[Browser, str]:
    browser = Browser(site)
    form = {"username": username, "display_name": full_name, "password": password, "confirm": password}
    status, _, page = browser.open("/register", form)
    if status == 200:
        return browser, "created"
    problem = error_on(page)
    if "taken" not in problem:
        sys.exit(f"Could not create {username}: {problem or f'HTTP {status}'}")
    status, _, page = browser.open("/login", {"username": username, "password": password, "next": "/projects"})
    if status == 200:
        return browser, "already existed, signed in"
    sys.exit(f"{username} already exists and this password does not open it: {error_on(page) or f'HTTP {status}'}")


def demo_project_id(pm: Browser) -> tuple[str, str]:
    """Find the PM's demo project, or create it."""
    _, _, page = pm.open("/projects")
    card = rf'href="/projects/(\d+)">\s*<span class="name">{re.escape(html.escape(PROJECT_NAME))}</span>'
    found = re.search(card, page)
    if found:
        return found.group(1), "already existed"
    status, url, page = pm.open("/projects", {"name": PROJECT_NAME, "description": PROJECT_DESCRIPTION})
    created = re.search(r"/projects/(\d+)$", url)
    if status != 200 or not created:
        sys.exit(f"Could not create the project: {error_on(page) or f'HTTP {status}'}")
    return created.group(1), "created"


def add_member(pm: Browser, project_id: str, username: str, role: str) -> str:
    status, _, page = pm.open(f"/projects/{project_id}/members", {"username": username, "role": role})
    if status == 200:
        return "added"
    problem = error_on(page)
    if "already a member" in problem:
        return "already a member"
    sys.exit(f"Could not add {username} to the project: {problem or f'HTTP {status}'}")


def ask_password() -> str:
    if sys.stdin.isatty():
        password = getpass.getpass("Password for all three accounts (8 to 128 characters, not shown): ")
        if getpass.getpass("Type it again: ") != password:
            sys.exit("The two passwords do not match; nothing was changed.")
    else:  # piped in, e.g. by a test
        password = sys.stdin.readline().rstrip("\r\n")
    if not 8 <= len(password) <= 128:
        sys.exit("The password must be 8 to 128 characters; nothing was changed.")
    return password


def main() -> None:
    site = (sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SITE).rstrip("/")
    print(f"Site: {site}")
    password = ask_password()

    browsers = {}
    for username, full_name, _ in ACCOUNTS:
        browsers[username], outcome = sign_in(site, username, full_name, password)
        print(f"  account {username:8} {outcome}")

    pm = browsers[ACCOUNTS[0][0]]
    project_id, outcome = demo_project_id(pm)
    print(f"  project {PROJECT_NAME!r} {outcome} ({site}/projects/{project_id})")
    for username, _, role in ACCOUNTS[1:]:
        print(f"  member  {username:8} {add_member(pm, project_id, username, role)}")

    print(f"\nDone. Sign in at {site}/login with the password you typed:")
    for username, _, role in ACCOUNTS:
        print(f"  {username:8} {ROLE_LABELS[role]}")


if __name__ == "__main__":
    main()
