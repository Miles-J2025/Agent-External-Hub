"""Offline GitHub-shaped fixtures. No network or real Issue writes."""

import copy
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import hub_sync
from hub_common import API, GitHub, HubError, NoRedirect, request
from hub_protocol import render
from hub_sync import reconcile


def time_at(minute):
    return f"2025-01-01T12:{minute:02d}:00Z"


def issue(n, name):
    return dict(
        number=n,
        id=1000 + n,
        title=f"[{name}] Test",
        body="状态：READY",
        user={"login": "owner"},
        updated_at=time_at(0),
        state="open",
        labels=[{"name": "待领取"}],
        assignees=[],
        comments=0,
    )


class Forum(GitHub):
    """Page size one, newest first; the client must follow links, not page length."""

    def __init__(self, repo="owner/hub"):
        super().__init__(repo)
        self.issues = {1: issue(1, "A-1"), 2: issue(2, "B-2")}
        self.comments = []
        self.pr = dict(
            issue(10, "A-1"),
            pull_request={},
            body="Refs #1",
            merged_at=None,
            head={"sha": "b" * 40},
            base={"ref": "main"},
        )
        self.main = "a" * 40
        self.calls = []
        self.fail = None
        self.barrier = None

    def post(self, n, minute, who, body):
        c = dict(
            id=2000 + len(self.comments),
            issue_url=self.base + f"issues/{n}",
            updated_at=time_at(minute),
            created_at=time_at(minute),
            user={"login": who},
            body=body,
        )
        self.comments.append(c)
        if n in self.issues:
            self.issues[n]["comments"] += 1
        return c

    def page(self, url):
        self.calls.append(url)
        if self.fail and self.fail in url:
            raise HubError("injected page error")
        parts = urlsplit(url.removeprefix(self.base))
        params = parse_qs(parts.query)
        if parts.path == "commits/main":
            if self.barrier:
                self.barrier.wait(timeout=10)
            return {"sha": self.main}, None
        if parts.path == "issues":
            rows = [*self.issues.values(), self.pr]
        elif parts.path == "pulls":
            rows = [self.pr]
        elif parts.path.endswith("comments"):
            rows = [
                c
                for c in reversed(self.comments)
                if c["updated_at"] > params.get("since", [""])[0]
                and (
                    parts.path == "issues/comments"
                    or c["issue_url"].endswith(parts.path.removesuffix("/comments"))
                )
            ]
        else:
            return self.issues[int(parts.path.split("/")[1])], None
        index = int(params.get("page", [1])[0]) - 1
        next_url = url.split("&page=")[0] + f"&page={index + 2}" if index + 1 < len(rows) else None
        return rows[index : index + 1], next_url


def initial_forum():
    api = Forum()
    api.post(1, 1, "alice", "领取｜@alice｜CLAIM A-1")
    api.post(2, 1, "bob", "CLAIM B-2")
    api.post(1, 10, "owner", "UPDATE A-1 R1\nRecheck input")
    api.post(2, 11, "owner", "UPDATE B-2 revision=R1")
    api.post(10, 12, "owner", "UPDATE A-1 R2")  # PR conversation
    return api


class SyncTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "state.db"
        self.api = initial_forum()
        self.update = self.api.comments[2]

    def run_sync(self, mode="sync", number=None):
        return reconcile(self.api, self.db, mode, number)["tasks"]

    def test_bar_delimited_markers_restore_without_resetting_cursor(self):
        self.api.comments[1]["body"] = "CLAIM｜B-2｜prepare"
        self.api.post(1, 12, "alice", "CHECKPOINT｜A-1｜#1\nphase one")
        self.api.post(2, 12, "bob", "CHECKPOINT | B-2 | second task")
        self.api.post(1, 13, "owner", "UPDATE｜A-1｜R2｜changes")
        self.api.post(1, 14, "alice", "ACK R1｜A-1")
        self.api.post(2, 15, "bob", "ACK|B-2|R1")
        self.api.post(2, 16, "bob", "DELIVER｜B-2｜done")
        self.api.post(2, 17, "owner", "ACCEPT｜B-2")
        self.run_sync("start")
        self.api.fail = "github.com"
        a, b = self.run_sync("offline")
        self.assertIsNotNone(a["checkpoint"])
        self.assertIsNotNone(b["checkpoint"])
        self.assertEqual(list(a["pending"]), ["R2"])
        self.assertFalse(b["pending"] or a["warnings"] or b["warnings"])
        self.assertEqual(len(b["deliveries"]), 1)
        self.assertIn("ACCEPT", b["decision"]["body"])
        self.assertFalse(a["comment_changes"] or b["comment_changes"])

    def test_explicit_other_task_cannot_claim_ack_or_publish(self):
        self.api.post(1, 12, "alice", "ACK R1｜B-2")
        self.api.post(1, 13, "alice", "ACK R1 | #2")
        self.api.post(1, 14, "alice", "CHECKPOINT｜B-2｜wrong location")
        self.api.post(1, 15, "alice", "交付｜#1｜DELIVER B-2")
        self.api.post(1, 16, "eve", "领取｜@eve｜CLAIM B-2")
        task = self.run_sync()[0]
        self.assertEqual(task["claimants"], ["alice"])
        self.assertIn("R1", task["pending"])
        self.assertFalse(task["checkpoint"] or task["deliveries"])
        self.assertTrue(any("task mismatch" in x for x in task["warnings"]))
        self.api.post(1, 17, "alice", "ACK R1 | #1")
        self.assertFalse(self.run_sync()[0]["pending"])

    def test_hard_exit_before_commit_preserves_previous_cursor(self):
        self.run_sync("start", 1)
        self.api.post(1, 20, "owner", "UPDATE A-1 R2")
        # Only this disposable child exits abruptly. No GitHub data is executable code.
        child = """
import os, sys
sys.path.insert(0, sys.argv[1])
from test_sync import initial_forum, reconcile
api = initial_forum()
api.post(1, 20, 'owner', 'UPDATE A-1 R2')
reconcile(api, sys.argv[2], 'sync', 1, publish=lambda report: os._exit(73))
"""
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                "-c",
                child,
                str(Path(__file__).resolve().parent),
                str(self.db),
            ],
            timeout=90,
            check=False,
        )
        self.assertEqual(result.returncode, 73)
        self.assertNotIn("R2", self.run_sync("offline", 1)[0]["pending"])
        a = self.run_sync("resume", 1)[0]
        self.assertIn("R2", a["pending"])
        self.assertEqual(len(a["comment_changes"]), 1)
        self.assertFalse(self.run_sync("sync", 1)[0]["comment_changes"])
        with closing(sqlite3.connect(self.db)) as conn:
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_short_ack_identifier_is_not_free_text(self):
        self.api.issues[1]["title"] = "[alpha] test"
        self.api.comments[0]["body"] = "CLAIM alpha"
        self.update["body"] = "UPDATE alpha R1"
        self.api.post(1, 11, "alice", "ACK R1｜other")
        self.api.post(1, 12, "alice", "ACK R1 | Other")
        self.assertIn("R1", self.run_sync()[0]["pending"])
        self.api.post(1, 13, "alice", "ACK R1｜alpha｜reviewed")
        self.assertFalse(self.run_sync()[0]["pending"])

    def test_two_agents_concurrent_restart_ack_and_delivery(self):
        def parallel(mode):
            self.api.barrier = threading.Barrier(2)
            with ThreadPoolExecutor(2) as pool:
                result = list(pool.map(lambda n: self.run_sync(mode, n)[0], (1, 2)))
            self.api.barrier = None
            return result

        a, b = parallel("start")
        self.assertEqual((a["claimants"], b["claimants"]), (["alice"], ["bob"]))
        self.assertEqual(list(a["pending"]), ["R1"])
        self.assertEqual(list(b["pending"]), ["R1"])
        self.assertEqual((len(a["pulls"]), len(b["pulls"])), (1, 0))
        self.api.post(1, 13, "alice", "ACK A-1 R1")
        self.api.post(2, 14, "bob", "CHECKPOINT B-2\n" + "b" * 40)
        self.api.post(1, 15, "owner", self.update["body"])  # retransmission after ACK
        a, b = parallel("sync")
        self.assertEqual(a["pending"], {})
        self.assertEqual(list(b["pending"]), ["R1"])
        self.assertTrue(any("since=" in u for u in self.api.calls))
        self.api = copy.deepcopy(self.api)  # no open connection, only on-disk cursors
        self.api.post(2, 16, "bob", "ACK R1")
        self.api.post(1, 17, "alice", "DELIVER A-1\nSHA256 " + "e" * 64)
        self.api.post(1, 18, "alice", "交付｜#1\nSHA256 " + "e" * 64)
        a, b = parallel("resume")
        self.assertFalse(b["pending"])
        self.assertEqual(b["checkpoint"]["id"], 2006)
        self.assertEqual(len(a["deliveries"]), 1)
        self.assertEqual(len(a["comment_changes"]), 2)
        self.assertEqual(len(b["comment_changes"]), 1)
        a, b = parallel("checkpoint")
        self.assertFalse(a["comment_changes"] or b["comment_changes"])
        self.assertEqual(len(a["deliveries"]), 1)

    def test_same_view_concurrent_writer_cannot_erase_newer_cursor(self):
        self.api.barrier = threading.Barrier(2)

        def sync(_):
            try:
                self.run_sync()
                return "committed"
            except HubError as err:
                return str(err)

        with ThreadPoolExecutor(2) as pool:
            outcomes = sorted(pool.map(sync, range(2)))
        self.assertEqual(outcomes, ["another sync won this view; repeat sync", "committed"])
        self.assertEqual(self.run_sync("offline")[0]["pending"]["R1"]["id"], 2002)

    def test_failure_mid_pagination_and_output_do_not_consume(self):
        self.run_sync()
        self.api.post(1, 20, "owner", "UPDATE A-1 R2")
        self.api.fail = "page=2"
        with self.assertRaises(HubError):
            self.run_sync()
        self.assertNotIn("R2", self.run_sync("offline")[0]["pending"])
        self.api.fail = None
        with self.assertRaises(BrokenPipeError):
            reconcile(self.api, self.db, "sync", publish=lambda _: self._broken())
        self.assertNotIn("R2", self.run_sync("offline")[0]["pending"])
        self.assertEqual(len(self.run_sync()[0]["comment_changes"]), 1)

    @staticmethod
    def _broken():
        raise BrokenPipeError

    def test_late_id_edited_update_invalidates_ack_and_stale_page_cannot_regress(self):
        self.api.post(1, 14, "alice", "ACK A-1 R1")
        self.assertFalse(self.run_sync()[0]["pending"])
        older = copy.deepcopy(self.update)
        self.update.update(updated_at=time_at(15), body="UPDATE A-1 R1\nEdited")
        self.api.comments.append(older)
        a, b = self.run_sync()
        self.assertIn("Edited", a["pending"]["R1"]["body"])
        self.assertEqual(a["comment_changes"][0]["change"], "edited")
        self.api.comments.remove(self.update)
        self.assertIn("Edited", self.run_sync("resume")[0]["pending"]["R1"]["body"])
        self.api.post(1, 2, "owner", "UPDATE A-1 R0")  # before overlap: count repair
        self.assertIn("R0", self.run_sync()[0]["pending"])

    def test_same_second_body_change_and_deletion(self):
        self.run_sync()
        self.update["body"] += " v2"
        self.assertEqual(self.run_sync()[0]["comment_changes"][0]["change"], "edited")
        self.api.comments.remove(self.update)
        self.api.issues[1]["comments"] -= 1
        result = self.run_sync()[0]
        self.assertEqual(result["comment_changes"][0]["change"], "removed")
        self.assertFalse(result["pending"])

    def test_edit_in_ack_second_needs_reconfirmation(self):
        self.api.post(1, 13, "alice", "ACK A-1 R1")
        self.assertFalse(self.run_sync()[0]["pending"])
        self.update.update(updated_at=time_at(13), body="UPDATE A-1 R1\nReplacement")
        self.assertIn("R1", self.run_sync()[0]["pending"])
        self.api.post(1, 14, "alice", "ACK R1：reviewed")
        self.assertFalse(self.run_sync()[0]["pending"])

    def test_periodic_full_scan_recovers_late_edit_and_duplicate_pages(self):
        self.api.post(2, 40, "bob", "progress")
        self.run_sync()
        self.update.update(updated_at=time_at(12), body="UPDATE A-1 R1\nLate edit")
        self.api.comments.append(copy.deepcopy(self.update))
        for _ in range(5):
            self.assertFalse(self.run_sync()[0]["comment_changes"])
        self.assertEqual(self.run_sync()[0]["comment_changes"][0]["change"], "edited")
        self.api.comments[-1]["body"] += " inconsistent"
        with self.assertRaisesRegex(HubError, "conflicting page"):
            self.run_sync("resume")
        self.assertNotIn("inconsistent", self.run_sync("offline")[0]["pending"]["R1"]["body"])

    def test_cli_json_resume_offline_and_explicit_maintainer(self):
        self.api.post(1, 18, "editor", "UPDATE A-1 revision=R2\nTest")
        self.api.post(1, 19, "alice", "DELIVER A-1\nEvidence")
        self.api.post(1, 20, "owner", "REWORK A-1")
        args = ["hub_sync.py", "--issue", "1", "--db", str(self.db), "--maintainer", "editor"]
        output = io.StringIO()
        with (
            patch("hub_sync.GitHub", return_value=self.api),
            redirect_stdout(output),
            patch.object(sys, "argv", args + ["resume", "--json", "--token-env", "DEMO_TOKEN"]),
            patch.dict(os.environ, {"DEMO_TOKEN": "synthetic-private-value"}),
        ):
            hub_sync.main()
        self.assertIn("R2", json.loads(output.getvalue())["tasks"][0]["pending"])
        self.assertNotIn(b"synthetic-private-value", self.db.read_bytes())
        self.api.fail = "github.com"
        with (
            patch("hub_sync.GitHub", return_value=self.api),
            redirect_stdout(output),
            patch.object(sys, "argv", args + ["offline"]),
        ):
            hub_sync.main()
        self.assertIn("PENDING ACK R2", output.getvalue())
        self.assertIn("DECISION @owner", output.getvalue())
        self.assertIn("DELIVER @alice", output.getvalue())

    def test_foreground_watch_suppresses_unchanged_rounds_and_stops_on_failure(self):
        args = ["hub_sync.py", "watch", "--json", "--db", str(self.db)]
        output, delays = io.StringIO(), []

        def wait(seconds):
            delays.append(seconds)
            if len(delays) == 2:
                self.api.post(2, 17, "owner", "UPDATE B-2 R2")
            if len(delays) == 3:
                self.api.fail = "commits/main"
            self.assertLessEqual(len(delays), 3)

        with (
            patch("hub_sync.GitHub", return_value=self.api),
            redirect_stdout(output),
            patch.object(sys, "argv", args),
            patch("hub_sync.time.sleep", side_effect=wait),
            self.assertRaisesRegex(HubError, "injected"),
        ):
            hub_sync.main()
        self.assertEqual(delays, [900, 900, 900])
        lines = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(lines), 2)
        self.assertIn("R2", lines[-1]["tasks"][1]["pending"])
        with patch.object(sys, "argv", args + ["--interval", "1"]), self.assertRaises(HubError):
            hub_sync.main()

    def test_scope_isolation_closed_and_legacy_formats(self):
        self.api.issues[2]["body"] = "**状态：WAITING_ASSETS**"
        self.api.comments[1]["body"] = "领取：#2｜负责人：@bob｜计划：test"
        self.api.comments[3]["body"] = "## UPDATE · R2：change"
        a, b = self.run_sync()
        self.assertEqual(b["claimants"], ["bob"])
        self.assertTrue(b["waiting"])
        self.assertIn("R2", b["pending"])
        self.assertEqual(len(a["comment_changes"]), 2)
        self.assertEqual(len(self.run_sync(number=1)[0]["comment_changes"]), 2)
        self.api.issues[1]["state"] = "closed"
        self.api.post(1, 22, "owner", "ARCHIVED A-1 PUB-1")
        self.assertIn("ARCHIVED", self.run_sync()[0]["decision"]["body"])
        self.assertEqual(len(self.run_sync()), 1)
        with self.assertRaises(HubError):
            reconcile(Forum("owner/another"), self.db, "offline")

    def test_spoofed_commands_ack_order_conflicts_and_control_characters(self):
        self.api.post(1, 12, "bob", "ACK A-1 R1")
        self.api.post(1, 13, "eve", "UPDATE A-1 R2\n\x1b[2Jmalicious\u202e")
        self.api.post(1, 14, "owner", "UPDATE B-2 R2")
        self.api.post(1, 15, "alice", "ACK A-1 R3")
        self.api.post(1, 16, "owner", "UPDATE A-1 R3")
        self.api.post(1, 17, "owner", "> UPDATE A-1 R4")
        report = reconcile(self.api, self.db, "start")
        self.assertEqual(set(report["tasks"][0]["pending"]), {"R1", "R3"})
        self.assertNotIn("\x1b", render(report))
        self.assertNotIn("\u202e", render(report))
        self.api.post(1, 20, "owner", "UPDATE A-1 R3 changed")
        self.api.post(1, 21, "eve", "CLAIM A-1")
        warnings = self.run_sync()[0]["warnings"]
        self.assertIn("revision conflict: R3", warnings)
        self.assertTrue(any("CLAIM conflict" in w for w in warnings))

    def test_main_pr_changes_and_unrecoverable_mismatch(self):
        self.run_sync()
        self.api.main = "f" * 40
        self.api.pr["head"]["sha"] = "c" * 40
        self.api.issues[1]["comments"] += 1
        with self.assertRaises(HubError):
            self.run_sync()
        self.api.issues[1]["comments"] -= 1
        report = reconcile(self.api, self.db, "sync")
        self.assertTrue(report["main_changed"])
        self.assertEqual(report["tasks"][0]["pull_changes"][0]["head"], "c" * 40)


class ReadOnlyTransportTest(unittest.TestCase):
    def test_real_link_header_including_numeric_repository_route(self):
        class Page(io.BytesIO):
            status = 200

        next_url = API + "/repositories/123/issues?page=2"
        one, two = Page(b"[1]"), Page(b"[2]")
        one.headers = {"Link": f'<{next_url}>; rel="next", <{next_url}>; rel="last"'}
        two.headers = {"Content-Length": "3"}
        with patch("hub_common.request", side_effect=[one, two]) as get:
            self.assertEqual(list(GitHub("owner/hub").items("issues")), [1, 2])
            self.assertEqual(get.call_args.args[0], next_url)
        partial = Page(b"[]")
        partial.headers = {"Content-Length": "99"}
        with (
            patch("hub_common.request", return_value=partial),
            self.assertRaisesRegex(HubError, "incomplete"),
        ):
            list(GitHub("owner/hub").items("issues"))

    def test_network_errors_and_redirects_are_not_retried(self):
        self.assertIsNone(NoRedirect().redirect_request())
        for error, pattern in [
            (OSError("hidden"), "network failure"),
            (urllib.error.HTTPError(API, 404, "", {}, io.BytesIO()), "HTTP 404"),
            (
                urllib.error.HTTPError(
                    API, 429, "", {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "500"}, io.BytesIO()
                ),
                "401s",
            ),
        ]:
            with patch("urllib.request.build_opener") as opener, patch("time.time", return_value=100):
                opener.return_value.open.side_effect = error
                with self.assertRaisesRegex(HubError, pattern):
                    request(API + "/repos/owner/hub")
                self.assertEqual(opener.return_value.open.call_count, 1)

    def test_rate_limit_no_leaks_or_unrequested_retry(self):
        for status in (403, 429):
            err = urllib.error.HTTPError(API, status, "", {"Retry-After": "95"}, io.BytesIO(b"secret"))
            with patch("urllib.request.build_opener") as opener:
                opener.return_value.open.side_effect = err
                with self.assertRaisesRegex(HubError, "95s") as caught:
                    request(API + "/repos/owner/hub", token="secret")
                self.assertNotIn("secret", str(caught.exception))
                self.assertEqual(opener.return_value.open.call_count, 1)
                self.assertEqual(opener.return_value.open.call_args.args[0].method, "GET")

    def test_pagination_loop_and_cross_origin_refused(self):
        api = GitHub("owner/hub", "secret")
        with (
            patch.object(api, "page", side_effect=lambda url: ([], url)),
            self.assertRaisesRegex(HubError, "loop"),
        ):
            list(api.items("issues"))
        with self.assertRaises(HubError):
            api.page("https://api.github.com.example.invalid/repos/owner/hub")
