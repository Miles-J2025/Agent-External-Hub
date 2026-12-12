"""Interpret conventions for display only. An Issue always outranks this summary."""

import re
import unicodedata

from hub_common import TASK

REVISION = r"(?:(?:revision|rev)[=: ]+)?([a-zA-Z0-9._-]{1,48})"
DELIM = r"(?=$|[\s:：|｜])"
REF = rf"(?:#[0-9]+|{TASK})"


def task_id(issue):
    match = re.match(rf"\[({TASK})\]", issue["title"])
    return match[1] if match else f"#{issue['number']}"


def classify(comment, task, number):
    """Only an unquoted first line can carry a marker. Never interpret its payload."""
    line = (comment["body"].strip().splitlines() or [""])[0]
    line = re.sub(r"^#{1,6}\s+", "", line)
    target = rf"(?:{re.escape(task)}|#{number})"
    claim = re.match(rf"领取[:：]\s*#{number}[｜|]负责人[:：]\s*@([\w-]+)\s*[｜|]", line)
    claim = claim or re.match(r"领取[｜|]\s*@([\w-]+)\s*[｜|]", line)
    legacy = re.match(r"(进度|交付)[｜|]\s*#?([a-zA-Z0-9_-]+)" + DELIM, line)
    if claim or legacy:
        if claim:
            if claim[1].lower() != comment["author"].lower():
                return "COMMENT", None
            action, tail = "CLAIM", line[claim.end() :]
        else:
            if legacy[2].lower() not in {str(number), task.lstrip("#").lower()}:
                return "MISMATCH", None
            action = {"进度": "CHECKPOINT", "交付": "DELIVER"}[legacy[1]]
            tail = line[legacy.end() :]
        explicit = re.match(rf"{action}[\s|｜]+({REF}){DELIM}", tail.lstrip(" \t|｜·"), re.I)
        if explicit and not re.fullmatch(target, explicit[1], re.I):
            return "MISMATCH", None
        return action, None

    # Normalize only for parsing. The original text and stored versions stay intact.
    line = line.replace("｜", " ").replace("|", " ").strip()
    match = re.match(rf"(UPDATE|ACK)\s+{target}\s+{REVISION}{DELIM}", line, re.I)
    if match:
        return match[1].upper(), match[2]
    match = re.match(rf"UPDATE\s*·\s*(R[0-9]+){DELIM}", line, re.I)
    if match:
        return "UPDATE", match[1]
    match = re.fullmatch(rf"ACK\s+{REVISION}", line, re.I) or re.match(rf"ACK\s+(R[0-9]+){DELIM}", line, re.I)
    if match and match[1].lower() != task.lower():
        # The next identifier in a short ACK is a task or Issue reference,
        # regardless of case. A colon introduces free text instead.
        suffix = re.match(rf"\s+({REF}){DELIM}", line[match.end() :])
        if suffix and not re.fullmatch(target, suffix[1], re.I):
            return "MISMATCH", None
        return "ACK", match[1]
    match = re.match(rf"(CLAIM|CHECKPOINT|DELIVER|ACCEPT|REWORK|ARCHIVED)\s+{target}{DELIM}", line, re.I)
    return (match[1].upper(), None) if match else ("COMMENT", None)


def related(pull, task, number):
    return bool(
        re.search(rf"(?<![\w-]){re.escape(task)}(?![\w-])", pull["title"], re.I)
        or re.search(rf"(?<!\w)#{number}\b", pull["title"] + "\n" + pull["body"])
    )


def order(c):
    return c["created_at"], c["id"]


def interpret(issue, comments, trusted):
    task = task_id(issue)
    claims, updates, acks, deliveries = {}, {}, {}, {}
    conflicts, checkpoints, decisions, warnings = set(), [], [], []
    for c in sorted(comments, key=order):
        action, rev = classify(c, task, issue["number"])
        author = c["author"].lower()
        if action == "MISMATCH":
            warnings.append(f"#{c['id']} task mismatch; check original Issue")
        elif action in ("UPDATE", "REWORK", "ACCEPT", "ARCHIVED") and author not in trusted:
            warnings.append(f"#{c['id']} untrusted {action}")
        elif action == "CLAIM" and author:
            claims.setdefault(author, c)
        elif action == "UPDATE":
            if rev in updates and updates[rev]["body"].strip() != c["body"].strip():
                conflicts.add(rev)
            updates.setdefault(rev, c)
        elif action in ("ACK", "CHECKPOINT", "DELIVER"):
            if not claims or author != next(iter(claims)):
                warnings.append(f"#{c['id']} {action} outside first claim")
                # Preserve legacy deliveries as evidence, without accepting them.
                if action != "DELIVER":
                    continue
            if action == "ACK":
                acks[rev] = c
            elif action == "CHECKPOINT":
                checkpoints.append(c)
            else:
                digest = re.search(r"(?i)\b[0-9a-f]{64}\b", c["body"])
                key = (author, digest[0].lower() if digest else c["body"].strip())
                deliveries[key] = c
        elif action in ("ACCEPT", "REWORK", "ARCHIVED"):
            decisions.append(c)
    if len(claims) > 1:
        warnings.append("CLAIM conflict; maintainer decision required")
    if conflicts:
        warnings.append("revision conflict: " + ", ".join(sorted(conflicts)))
    pending = {}
    for rev, update in updates.items():
        ack = acks.get(rev)
        if (
            rev in conflicts
            or len(claims) != 1
            or not ack
            or order(ack) <= order(update)
            or ack["created_at"] < update["updated_at"]
            or (update["created_at"] != update["updated_at"] == ack["created_at"])
        ):
            pending[rev] = update
    waiting = "WAITING_ASSETS" in issue["labels"] or re.search(
        r"(?im)^\s*(?:[-* ]*(?:状态|Status)\s*[:：]\s*)?[*\x60 ]*WAITING_ASSETS\b", issue["body"]
    )
    return dict(
        task=task,
        claimants=list(claims),
        waiting=bool(waiting),
        warnings=warnings,
        latest=max(comments, default=None, key=order),
        updates=updates,
        pending=pending,
        deliveries=list(deliveries.values()),
        checkpoint=checkpoints[-1] if checkpoints else None,
        decision=decisions[-1] if decisions else None,
    )


def changes(old, new, kind):
    previous = old.get(kind, {})
    current = new[kind]
    return [
        dict(item, change="new" if key not in previous else "edited")
        for key, item in current.items()
        if previous.get(key) != item
    ] + [dict(item, change="removed") for key, item in previous.items() if key not in current]


def summarize(repo, mode, number, maintainers, old, new):
    trusted = {m.lower() for m in [repo.split("/")[0], *maintainers]}
    comments = changes(old, new, "comments")
    issues = changes(old, new, "issues")
    pulls = changes(old, new, "pulls")
    tasks = []
    for i in sorted(new["issues"].values(), key=lambda x: x["number"]):
        n = i["number"]
        info = interpret(i, [c for c in new["comments"].values() if c["number"] == n], trusted)
        pr = [p for p in new["pulls"].values() if related(p, info["task"], n)]
        delta = sorted((c for c in comments if c["number"] == n), key=lambda c: (c["updated_at"], c["id"]))
        issue_change = next((x["change"] for x in issues if x["number"] == n), None)
        pr_changes = [p for p in pulls if related(p, info["task"], n)]
        if i["state"] == "open" or number or (old and (issue_change or delta or pr_changes)):
            tasks.append(
                dict(
                    info,
                    issue=i,
                    issue_change=issue_change,
                    comment_changes=delta,
                    pulls=pr,
                    pull_changes=pr_changes,
                )
            )
    return dict(
        repo=repo,
        mode=mode,
        main=new["main"],
        main_changed=old.get("main") != new["main"],
        removed=[i["number"] for i in issues if i["change"] == "removed"],
        tasks=tasks,
    )


def clean(value):
    # Prevent terminal control sequences, bidi tricks and fake multiline records.
    return "".join(" " if unicodedata.category(x)[0] in "CZ" else x for x in value)


def render(report):
    base = f"https://github.com/{report['repo']}"
    lines = [f"{report['mode']} {base} main={report['main']}" + (" *" if report["main_changed"] else "")]
    if report["removed"]:
        lines.append(f"No longer visible: {report['removed']}")
    for t in report["tasks"]:
        i = t["issue"]
        url = f"{base}/issues/{i['number']}"
        status = "WAITING_ASSETS" if t["waiting"] else "labels: " + (", ".join(i["labels"]) or "-")
        lines.append("")
        lines.append(f"{url} {i['title']} ({i['state']}, {status})")
        lines.append(
            "  CLAIM: "
            + (", ".join(t["claimants"]) or "-")
            + "  assignees: "
            + (", ".join(i["assignees"]) or "-")
        )
        if t["issue_change"] or report["mode"] in ("resume", "offline", "checkpoint"):
            lines.append(f"  Issue {t['issue_change'] or 'cached'} {i['updated_at']}: {i['body'][:240]}")
        for warning in t["warnings"]:
            lines.append("  ! " + warning)

        def show(kind, c, link=url):
            if c:
                lines.append(
                    f"  {kind} @{c['author']} {c['updated_at']} "
                    f"{link}#issuecomment-{c['id']} {c['body'][:360]}"
                )

        highlighted = [("PENDING ACK " + rev, c) for rev, c in t["pending"].items()]
        highlighted += [("CHECKPOINT", t["checkpoint"]), ("DECISION", t["decision"])]
        highlighted += [("DELIVER", c) for c in t["deliveries"]]
        markers = {c["id"]: (kind, c) for kind, c in highlighted if c}
        for c in t["comment_changes"]:
            kind = markers.pop(c["id"], ("", None))[0]
            show((c["change"] + " " + kind).strip(), c)
        latest = t["latest"]
        if (
            report["mode"] in ("resume", "offline", "checkpoint")
            and not t["comment_changes"]
            and latest
            and latest["id"] not in markers
        ):
            show("LATEST", latest)
        for kind, c in markers.values():
            show(kind, c)
        pr_changes = {p["number"]: p["change"] for p in t["pull_changes"]}
        for p in t["pulls"]:
            state = "merged" if p["merged"] else p["state"]
            marker = pr_changes.get(p["number"], "current")
            lines.append(f"  PR {marker} {base}/pull/{p['number']} {state} {p['head']} {p['title']}")
        for n, change in pr_changes.items():
            if change == "removed":
                lines.append(f"  PR removed {base}/pull/{n}")
    return "\n".join(map(clean, lines))
