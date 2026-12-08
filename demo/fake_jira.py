"""A pretend Jira Cloud site with a synthetic board, for recording the demos in this directory.

jdo runs for real against it: it is just another `base_url` (`http://127.0.0.1:<port>`).
Only the endpoints jdo uses are served, from an in-memory board, so moves and
edits stick for as long as the server runs and auto-refresh shows them back.
Every person, ticket and team here is made up.

    python3 -I demo/fake_jira.py --port-file <file>

It listens on a free localhost port, writes the port to <file>, and serves
until killed.
"""

import argparse
import datetime
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

BOARD_ID = 1
PROJECT = "DEMO"
SPRINT = {"id": 42, "name": "Lumen Sprint 42", "state": "active"}
NEXT_SPRINT = {"id": 43, "name": "Lumen Sprint 43", "state": "future"}
TEAM = {"id": "team-lumen", "name": "Lumen"}

# The custom-field ids demo/config.toml pins.
POINTS, ACCEPTANCE, SPRINT_FIELD, EPIC_LINK, TEAM_FIELD = (
    "customfield_10016", "customfield_10035", "customfield_10020", "customfield_10014", "customfield_10001",
)

# (id, name), in board order; one column per status.
STATUSES = [
    ("10001", "To Do"),
    ("10002", "Defined"),
    ("10003", "Blocked"),
    ("10004", "In Progress"),
    ("10005", "In Review"),
    ("10006", "Completed"),
    ("10007", "Done"),
]
COLUMNS = ["To Do", "Defined", "BLOCKED", "In Progress", "In Review", "Completed", "Done"]

PEOPLE = {
    "avery": "Avery Chen",
    "jordan": "Jordan Reyes",
    "sam": "Sam Okafor",
    "riley": "Riley Novak",
    "morgan": "Morgan Silva",
    "taylor": "Taylor Brooks",
    "casey": "Casey Lindqvist",
}
ME = "jordan"

# key, name, Jira color slot
EPICS = {
    "checkout": ("DEMO-101", "Checkout redesign", 10),
    "search": ("DEMO-102", "Search relevance v2", 9),
    "notify": ("DEMO-103", "Notifications platform", 6),
    "mobile": ("DEMO-104", "Mobile offline mode", 3),
    "billing": ("DEMO-105", "Billing migration", 7),
    "observe": ("DEMO-106", "Observability uplift", 11),
}

# status, issue type, epic, assignee (None: unassigned), points (None: unestimated), title.
# The cursor starts on the first card and grouping keeps its lane at the top of
# the screen, so that card is in the lanes sorting first (Billing, Avery).
TICKETS = [
    ("To Do", "Story", "billing", "avery", 3, "Backfill tax ids for EU customers before the billing cutover"),
    ("To Do", "Story", "notify", None, 3, "Add retry with jitter to webhook delivery when merchants return 5xx"),
    ("To Do", "Story", "search", None, None, "Index product synonyms so 'tee' and 't-shirt' return the same results"),
    ("To Do", "Story", "mobile", "riley", 8, "Queue offline edits and replay them in order once the app reconnects"),
    ("To Do", "Task", "billing", "jordan", 2, "Spike: compare invoice totals between the old and new billing engines"),
    ("To Do", "Story", "observe", "morgan", 1, "Alert on p99 latency for the cart service instead of the average"),
    ("To Do", "Bug", "notify", "casey", 1, "Fix the empty-state copy on the notification settings page"),
    ("Defined", "Story", "notify", "taylor", None, "Let support agents resend a receipt email from the order timeline"),
    ("In Progress", "Story", "checkout", "jordan", 3, "Move address autocomplete behind a feature flag for the EU rollout"),
    ("In Progress", "Story", "search", "sam", 5, "Rank search results by recent purchases for signed-in shoppers"),
    ("In Progress", "Story", "notify", "casey", 5, "Store push notification preferences per device rather than per user"),
    ("In Progress", "Story", "mobile", "riley", 5, "Resolve offline cart conflicts with the server, keeping both versions"),
    ("In Progress", "Story", "billing", "avery", 5, "Migrate annual plans to the new billing engine behind a dual write"),
    ("In Progress", "Story", "observe", "morgan", 3, "Trace checkout requests end to end across the gateway and the cart"),
    ("In Progress", "Bug", "checkout", "jordan", 2, "Fix totals rounding when a discount and tax apply to the same line"),
    ("In Progress", "Story", "search", "sam", 3, "Add typo tolerance to search for queries longer than four letters"),
    ("In Progress", "Story", "billing", "taylor", None, "Render invoice PDFs from the new template service, per locale"),
    ("In Progress", "Story", "mobile", "riley", 3, "Cache the product catalog on device for browsing without a connection"),
    ("In Review", "Story", "notify", "casey", 2, "Batch digest emails so that nobody gets more than one an hour"),
    ("In Review", "Story", "checkout", "avery", 2, "Validate postal codes per country before submitting the order"),
    ("In Review", "Story", "search", "jordan", 3, "Dashboard for search queries with zero results, grouped by week"),
    ("Completed", "Story", "billing", "taylor", 5, "Prorate mid-cycle plan upgrades in the new billing engine"),
    ("Completed", "Task", "observe", "morgan", 2, "Structured logging for the payments worker, with request ids"),
    ("Done", "Story", "checkout", "avery", 5, "Split the checkout page into steps with a progress indicator"),
    ("Done", "Story", "checkout", "jordan", 1, "Keep the promo code field open once a shopper starts typing"),
    ("Done", "Story", "search", "sam", 2, "Highlight matched words in search result titles and snippets"),
    ("Done", "Story", "search", "sam", 3, "Return search facets with counts for brand, size and color"),
    ("Done", "Task", "search", "riley", 1, "Remove the deprecated v1 search endpoint now the last client moved"),
    ("Done", "Story", "notify", "casey", 3, "Send order shipped notifications through the new delivery service"),
    ("Done", "Story", "notify", "taylor", 5, "Template engine for notification emails with per-locale strings"),
    ("Done", "Bug", "notify", "casey", 2, "Make the unsubscribe link work without signing in first"),
    ("Done", "Story", "mobile", "riley", 2, "Detect connectivity changes and show an offline banner in the app"),
    ("Done", "Story", "mobile", "riley", 3, "Keep the last viewed product list available for offline browsing"),
    ("Done", "Bug", "mobile", "avery", 1, "Crash on launch when the offline cache is from an older app version"),
    ("Done", "Story", "billing", "taylor", 3, "Export customer subscriptions from the old billing engine nightly"),
    ("Done", "Story", "billing", "avery", 5, "Reconcile payments between the old and the new billing ledgers"),
    ("Done", "Task", "billing", "jordan", 2, "Map old plan codes to new billing products with a lookup table"),
    ("Done", "Story", "billing", "taylor", 3, "Send dunning emails for failed renewals from the new billing engine"),
    ("Done", "Story", "observe", "morgan", 3, "Service level objectives for checkout availability and latency"),
    ("Done", "Task", "observe", "morgan", 1, "Ship cart service metrics to the shared metrics backend"),
    ("Done", "Task", "observe", "morgan", 1, "Write a runbook for every paging alert and link it from the alert"),
    ("Done", "Task", "observe", "jordan", 1, "Add the order id to every log line emitted during checkout"),
    ("Done", "Bug", "observe", "sam", 2, "Upgrade the HTTP client in the cart service to fix a connection leak"),
    ("Done", "Bug", "search", "sam", 1, "Keep the order of search results stable when their scores are equal"),
    ("Done", "Story", "checkout", "avery", 5, "Offer Apple Pay on the checkout payment step for supported devices"),
    ("Done", "Story", "checkout", "casey", None, "Rewrite checkout error messages in plain language, with next steps"),
]


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000+0000")


def adf(*paragraphs: str) -> dict:
    return {
        "type": "doc",
        "version": 1,
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": p}]} for p in paragraphs],
    }


def person(handle: str | None) -> dict | None:
    if handle is None:
        return None
    return {"accountId": f"demo-{handle}", "displayName": PEOPLE[handle]}


def status(name: str) -> dict:
    sid = next(i for i, n in STATUSES if n == name)
    return {"id": sid, "name": name}


def build_issues() -> dict[str, dict]:
    issues = {}
    for n, (state, kind, epic, who, points, title) in enumerate(TICKETS):
        key = f"{PROJECT}-{412 + n * 3 % 97}"
        epic_key, epic_name, color = EPICS[epic]
        issues[key] = {
            "summary": title,
            "issuetype": {"name": kind, "subtask": False},
            "status": status(state),
            "assignee": person(who),
            "priority": {"name": "Medium"},
            "labels": [],
            "description": adf(f"{title}.", "Part of the " + epic_name + " epic; see the epic for context."),
            ACCEPTANCE: adf("Works on web and mobile.", "Covered by automated tests."),
            POINTS: points,
            SPRINT_FIELD: [SPRINT],
            EPIC_LINK: None,
            TEAM_FIELD: TEAM,
            "epic": {"key": epic_key, "name": epic_name, "color": {"key": f"color_{color}"}},
            "parent": {"key": epic_key, "fields": {"summary": epic_name, "issuetype": {"name": "Epic"}}},
            "updated": now(),
            "_comments": [],
        }
    return issues


class Site:
    def __init__(self):
        self.lock = threading.Lock()
        self.issues = build_issues()

    def public(self, key: str) -> dict:
        fields = {k: v for k, v in self.issues[key].items() if not k.startswith("_")}
        return {"key": key, "fields": fields}

    def board(self) -> list[dict]:
        return [self.public(key) for key in self.issues]


SITE = Site()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send(self, code: int, body=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self):
        url = urlparse(self.path)
        path, query = url.path, parse_qs(url.query)
        with SITE.lock:
            if path == f"/rest/agile/1.0/board/{BOARD_ID}/configuration":
                columns = [
                    {"name": col, "statuses": [{"id": sid}]} for col, (sid, _) in zip(COLUMNS, STATUSES)
                ]
                return self.send(200, {"name": "Lumen Team", "columnConfig": {"columns": columns, "constraintType": "none"}})
            if path == f"/rest/agile/1.0/board/{BOARD_ID}":
                return self.send(200, {"type": "scrum", "location": {"projectKey": PROJECT}})
            if path == f"/rest/agile/1.0/board/{BOARD_ID}/sprint":
                return self.send(200, {"values": [SPRINT, NEXT_SPRINT]})
            if path in (f"/rest/agile/1.0/board/{BOARD_ID}/sprint/{SPRINT['id']}/issue", f"/rest/agile/1.0/board/{BOARD_ID}/issue"):
                issues = SITE.board()
                start = int(query.get("startAt", ["0"])[0])
                size = int(query.get("maxResults", ["50"])[0])
                return self.send(200, {"startAt": start, "maxResults": size, "total": len(issues), "issues": issues[start:start + size]})
            if path == "/rest/api/3/myself":
                return self.send(200, person(ME))
            if path == "/rest/api/3/search/jql":
                words = unquote(query.get("jql", [""])[0]).lower()
                text = re.search(r'text ~ "([^"]*)"', words)
                needle = text.group(1).strip("*") if text else ""
                hits = [SITE.public(k) for k, f in SITE.issues.items() if needle and needle in f["summary"].lower()]
                return self.send(200, {"issues": hits[:20]})
            m = re.fullmatch(r"/rest/api/3/issue/([A-Z]+-\d+)(/transitions|/comment)?", path)
            if m and m.group(1) in SITE.issues:
                key, sub = m.groups()
                if sub == "/transitions":
                    current = SITE.issues[key]["status"]["id"]
                    transitions = [
                        {"id": f"t{sid}", "name": name, "to": {"id": sid, "name": name}, "isAvailable": True, "fields": {}}
                        for sid, name in STATUSES
                        if sid != current
                    ]
                    return self.send(200, {"transitions": transitions})
                if sub == "/comment":
                    return self.send(200, {"comments": SITE.issues[key]["_comments"]})
                return self.send(200, SITE.public(key))
        self.send(404, {"errorMessages": [f"the demo site doesn't serve {path}"]})

    def do_POST(self):
        m = re.fullmatch(r"/rest/api/3/issue/([A-Z]+-\d+)/transitions", urlparse(self.path).path)
        with SITE.lock:
            if m and m.group(1) in SITE.issues:
                target = self.body().get("transition", {}).get("id", "").removeprefix("t")
                name = dict(STATUSES).get(target)
                if name is None:
                    return self.send(400, {"errorMessages": ["no such transition"]})
                SITE.issues[m.group(1)].update(status=status(name), updated=now())
                return self.send(204)
        self.send(404, {"errorMessages": ["the demo site doesn't serve that"]})

    def do_PUT(self):
        m = re.fullmatch(r"/rest/api/3/issue/([A-Z]+-\d+)", urlparse(self.path).path)
        with SITE.lock:
            if m and m.group(1) in SITE.issues:
                fields = self.body().get("fields", {})
                issue = SITE.issues[m.group(1)]
                if "assignee" in fields:
                    who = (fields.pop("assignee") or {}).get("accountId")
                    issue["assignee"] = person(who.removeprefix("demo-")) if who else None
                issue.update(fields, updated=now())
                return self.send(204)
        self.send(404, {"errorMessages": ["the demo site doesn't serve that"]})


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port-file", required=True, help="where to write the port the site listens on")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    with open(args.port_file, "w") as f:
        f.write(str(server.server_address[1]))
    server.serve_forever()


if __name__ == "__main__":
    main()
