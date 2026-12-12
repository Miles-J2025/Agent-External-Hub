"""Read GitHub task state, reconcile revisions and publish a local cursor atomically."""

import argparse
import http.client
import json
import os
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from hub_common import SHA, GitHub, HubError, require
from hub_protocol import render, summarize

DEFAULT_REPO = "Miles-J2025/Agent-External-Hub"
STAMP = "%Y-%m-%dT%H:%M:%SZ"


def normalize(row, kind):
    """Keep the evidence necessary for discovery and recovery, never HTML."""
    stamp = row["updated_at"]
    datetime.strptime(stamp, STAMP)
    require(type(row["id"]) is int and row["id"] > 0, "invalid event id")
    event = dict(
        id=row["id"],
        updated_at=stamp,
        author=(row.get("user") or {}).get("login", ""),
        body=row.get("body") or "",
    )
    if kind == "comments":
        event["number"] = int(row["issue_url"].rsplit("/", 1)[-1])
        event["created_at"] = row["created_at"]
        datetime.strptime(event["created_at"], STAMP)
    else:
        event.update(number=row["number"], title=row["title"], state=row["state"])
        if kind == "issues":
            event.update(
                labels=sorted(x["name"] for x in row["labels"]),
                count=row["comments"],
                assignees=sorted(x["login"] for x in row["assignees"]),
            )
        else:
            event.update(
                head=row["head"]["sha"],
                base=row["base"]["ref"],
                merged=bool(row["merged_at"]),
                draft=row.get("draft", False),
            )
    return event


def collect(kind, rows, old, incremental=False):
    """Deduplicate within a scan and never regress on late, older versions."""
    seen = {}
    for row in rows:
        item = normalize(row, kind)
        key = str(item["id"])
        prev = seen.get(key)
        if prev and prev["updated_at"] == item["updated_at"]:
            require(prev == item, "conflicting page versions; repeat sync")
        if not prev or prev["updated_at"] < item["updated_at"]:
            seen[key] = item
    result = old.copy() if incremental else {}
    for key, item in seen.items():
        prior = old.get(key)
        result[key] = prior if prior and prior["updated_at"] > item["updated_at"] else item
    return result


def snapshot(api, number, old, mode):
    main = api.get("commits/main")["sha"]
    require(SHA.fullmatch(main), "invalid main SHA")
    if number:
        rows = [api.get(f"issues/{number}")]
        require("pull_request" not in rows[0] and rows[0]["number"] == number, "expected task Issue")
    else:
        # Include closures to catch ACCEPT / ARCHIVED between two checks.
        rows = (i for i in api.items("issues", state="all", direction="asc") if "pull_request" not in i)
    issues = collect("issues", rows, old.get("issues", {}))
    pulls = collect("pulls", api.items("pulls", state="all", direction="asc"), old.get("pulls", {}))
    numbers = {i["number"] for i in issues.values()}
    prior = old.get("comments", {})
    delta = mode == "sync" and prior and old.get("round", 0) < 5 and issues.keys() == old["issues"].keys()
    params = {}
    if delta:
        last = max(c["updated_at"] for c in prior.values())
        params["since"] = (datetime.strptime(last, STAMP) - timedelta(minutes=5)).strftime(STAMP)
    endpoint = f"issues/{number}/comments" if number else "issues/comments"
    if not number:
        params.update(sort="updated", direction="asc")
    rows = (c for c in api.items(endpoint, **params) if int(c["issue_url"].rsplit("/", 1)[-1]) in numbers)
    comments = collect("comments", rows, prior, bool(delta))
    # A deletion, missed page or concurrent edit can invalidate the count.
    # Repair only affected issues. Never advance on a still-inconsistent view.
    for issue in issues.values():
        n = issue["number"]
        keys = [k for k, c in comments.items() if c["number"] == n]
        if len(keys) != issue["count"]:
            repair = collect("comments", api.items(f"issues/{n}/comments"), prior)
            require(
                len(repair) == issue["count"] and all(c["number"] == n for c in repair.values()),
                "comments changed during scan; repeat sync",
            )
            for key in keys:
                del comments[key]
            comments.update(repair)
    return dict(
        main=main,
        issues=issues,
        pulls=pulls,
        comments=comments,
        round=old.get("round", 0) + 1 if delta else 0,
    )


def reconcile(api, db, mode, number=None, maintainers=(), publish=None):
    """Use separate cursors per repository and view. Don't lock during network I/O."""
    db = Path(db)
    db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = (api.repo.lower(), number or 0)
    with closing(sqlite3.connect(db, timeout=20)) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS snapshots(
            repo TEXT, scope INTEGER, generation INTEGER, data TEXT, PRIMARY KEY(repo, scope))""")

        def current():
            return conn.execute(
                "SELECT generation, data FROM snapshots WHERE repo=? AND scope=?", key
            ).fetchone() or (0, "{}")

        generation, raw = current()
        old = json.loads(raw)
        if mode == "offline":
            require(generation, "no local snapshot for this view; run start first")
            new = old
        else:
            new = snapshot(api, number, old, mode)
        report = summarize(api.repo, mode, number, maintainers, old, new)
        with conn:
            if mode != "offline":
                conn.execute("BEGIN IMMEDIATE")
                require(current()[0] == generation, "another sync won this view; repeat sync")
                conn.execute(
                    "INSERT OR REPLACE INTO snapshots VALUES (?,?,?,?)",
                    (*key, generation + 1, json.dumps(new, ensure_ascii=False)),
                )
            if publish:
                publish(report)  # flush before commit; a broken pipe must not consume events
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "mode",
        nargs="?",
        default="sync",
        choices=("start", "sync", "resume", "checkpoint", "offline", "watch"),
    )
    parser.add_argument("--repo", default=DEFAULT_REPO)
    parser.add_argument("--issue", type=int, help="independent view for one task (even if closed)")
    parser.add_argument("--db", type=Path, default=Path.home() / ".agent-external-hub" / "sync.db")
    parser.add_argument("--maintainer", action="append", default=[], help="additional trusted login")
    parser.add_argument("--token-env", help="opt in to a read-only token from this environment variable")
    parser.add_argument("--json", action="store_true", help="machine-readable UTF-8 JSON")
    parser.add_argument(
        "--interval", type=int, help="watch only: seconds between scans (default 900, min 600)"
    )
    args = parser.parse_args()
    require(args.issue is None or args.issue > 0, "invalid issue number")
    watch = args.mode == "watch"
    require(args.interval is None or (watch and args.interval >= 600), "watch interval must be >= 600s")
    token = os.environ.get(args.token_env) if args.token_env else None
    require(not args.token_env or token or args.mode == "offline", "missing token environment variable")
    api = GitHub(args.repo, token)

    first = True

    def display(report):
        if (
            watch
            and not first
            and not (
                report["main_changed"]
                or report["removed"]
                or any(
                    t["issue_change"] or t["comment_changes"] or t["pull_changes"] for t in report["tasks"]
                )
            )
        ):
            return
        if args.json:
            print(json.dumps(report, ensure_ascii=True, indent=None if watch else 2), flush=True)
        else:
            print(render(report), flush=True)

    while True:
        reconcile(api, args.db, "sync" if watch else args.mode, args.issue, args.maintainer, display)
        if not watch:
            break
        first = False
        time.sleep(args.interval or 900)  # foreground only, no lock held, stop on error


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except HubError as err:
        sys.exit(f"sync: {err}")
    except (
        OSError,
        sqlite3.Error,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
        http.client.HTTPException,
    ):
        sys.exit("sync: incomplete response, network or local state error; check and retry")
