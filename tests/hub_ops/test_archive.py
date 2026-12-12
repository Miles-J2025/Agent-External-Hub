"""Offline public fixtures and disposable real Git targets. Never use a real destination."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from hub_archive import archive, canonical, main, plain
from hub_common import API, GitHub, HubError, decode, request
from hub_manifest import MAX_FILE, sha256, validate, verify


class Response(io.BytesIO):
    status = 200


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.target = self.root / "target"
        self.dest = self.root / "isolated"
        self.policy = self.root / "private.json"
        self.file = self.root / "manifest.json"
        self.payload = b"raise RuntimeError('do not run this source')\n"
        self.item = dict(path="source/demo.py", bytes=len(self.payload), sha256=sha256(self.payload))
        self.source = dict(repository="author/project", commit="1" * 40)
        self.manifest = dict(
            schema=1,
            task="DEMO-1",
            version="1.0",
            source=self.source,
            issue="https://github.com/owner/hub/issues/1",
            license="MIT",
            license_note="Synthetic test only",
            reproduce=["never execute me"],
            files=[self.item],
        )
        self.rule = dict(
            repository="author/project",
            issue=self.manifest["issue"],
            licenses=["MIT"],
            extensions=[".py", ".md"],
            target=str(self.target),
            base="0" * 40,
            folder="reviewed",
        )
        self.policies = {"DEMO-1": self.rule}
        blob = hashlib.sha1(
            f"blob {len(self.payload)}\0".encode() + self.payload, usedforsecurity=False
        ).hexdigest()
        self.entry = dict(
            path=self.item["path"], mode="100644", type="blob", size=len(self.payload), sha=blob
        )
        self.tree = dict(sha="2" * 40, truncated=False, tree=[self.entry])
        self.api = {
            "git/commits/" + self.source["commit"]: dict(sha="1" * 40, tree={"sha": "2" * 40}),
            "git/trees/" + self.tree["sha"] + "?recursive=1": self.tree,
        }
        self.write_inputs()
        fake_api = patch.object(GitHub, "get", side_effect=self.api.__getitem__)
        fake_get = patch("hub_manifest.request", side_effect=lambda *a, **k: Response(self.payload))
        self.metadata, self.get = fake_api.start(), fake_get.start()
        self.addCleanup(fake_api.stop)
        self.addCleanup(fake_get.stop)

    def write_inputs(self):
        self.policy.write_bytes(canonical(self.policies))
        self.file.write_bytes(canonical(self.manifest))
        self.digest = sha256(self.file.read_bytes())

    def check(self, **args):
        return archive(self.file, self.policy, **args)

    def git(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.run(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "core.autocrlf=false",
                *args,
            ],
            cwd=self.target,
            env=env,
            check=True,
            capture_output=True,
        ).stdout

    def init_target(self):
        self.target.mkdir()
        self.git("init", "--quiet", "--initial-branch=main")
        (self.target / "existing.md").write_bytes(b"existing\n")
        self.git("add", "existing.md")
        self.git("commit", "-q", "-m", "base")
        self.rule["base"] = self.git("rev-parse", "HEAD").decode().strip()
        self.write_inputs()

    def apply(self, **kwargs):
        flags = dict(apply=self.dest, reviewed_sha256=self.digest, acceptance="PUB-0001")
        flags.update(kwargs)
        return self.check(**flags)

    def test_dry_run_without_git_or_filesystem_writes(self):
        before = list(self.root.iterdir())
        with patch("hub_archive.subprocess.run", side_effect=AssertionError):
            report = self.check()
        self.assertIn("dry-run: 1 files", report)
        self.assertIn(self.digest, report)
        self.assertEqual(before, list(self.root.iterdir()))
        self.assertEqual(
            self.get.call_args.args[0],
            "https://raw.githubusercontent.com/author/project/" + "1" * 40 + "/source/demo.py",
        )

    def test_cli_defaults_to_dry_run_and_sanitizes_errors(self):
        args = ["hub_archive.py", str(self.file), "--policy", str(self.policy)]
        output = io.StringIO()
        with patch.object(sys, "argv", args), redirect_stdout(output):
            main()
        self.assertIn("dry-run", output.getvalue())
        self.assertNotIn(str(self.root), output.getvalue())
        self.file.write_bytes(b"{")
        command = [sys.executable, "-B", str(Path(__file__).resolve().parents[2] / "tools" / args[0])]
        result = subprocess.run(command + args[1:], capture_output=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"invalid UTF-8 JSON", result.stderr)
        self.assertNotIn(str(self.root).encode(), result.stderr)
        self.assertNotIn(b"ARCHIVED", result.stdout)

    def test_quarantine_review_git_import_dedup_and_public_receipt(self):
        self.init_target()
        hook = self.target / ".git" / "hooks" / "reference-transaction"
        hook.parent.mkdir(exist_ok=True)
        hook.write_bytes(b"#!/bin/sh\nexit 1\n")
        hook.chmod(0o700)
        # Protect both staged and unstaged edits of the maintainer.
        (self.target / "existing.md").write_bytes(b"staged\n")
        self.git("add", "existing.md")
        (self.target / "existing.md").write_bytes(b"modified\n")
        index = self.target / ".git" / "index"
        original = index.read_bytes()
        self.assertIn("quarantined", self.check(quarantine=self.dest))
        self.assertEqual((self.dest / "0000.blob").read_bytes(), self.payload)
        self.assertFalse((self.dest / "source").exists())
        self.get.side_effect = self.metadata.side_effect = AssertionError("apply must stay offline")
        with patch.dict(os.environ, {"GIT_DIR": str(self.root / "wrong-target")}):
            output = self.apply()
        self.assertEqual(output, "imported\nARCHIVED DEMO-1 " + "1" * 40 + " PUB-0001")
        self.assertEqual(index.read_bytes(), original)
        self.assertEqual(self.git("branch", "--show-current"), b"main\n")
        self.assertEqual(self.git("rev-parse", "HEAD").decode().strip(), self.rule["base"])
        self.assertFalse((self.target / "reviewed").exists())
        self.assertEqual((self.target / "existing.md").read_bytes(), b"modified\n")
        ref = self.git("for-each-ref", "--format=%(refname)", "refs/heads/archive").decode().strip()
        self.assertTrue(ref.startswith("refs/heads/archive/DEMO-1/"))
        self.assertEqual(self.git("show", ref + ":reviewed/files/source/demo.py"), self.payload)
        self.assertEqual(self.git("show", ref + ":reviewed/manifest.json"), self.file.read_bytes())
        record = json.loads(self.git("show", ref + ":reviewed/record.json"))
        self.assertEqual(record["manifest_sha256"], self.digest)
        self.assertEqual(record["source"], self.source)
        self.assertEqual(record["accepted"], "PUB-0001")
        self.assertEqual(record["ref"], ref)
        self.assertEqual(self.git("rev-parse", ref + "^").decode().strip(), self.rule["base"])
        refs = self.git("show-ref")
        self.assertTrue(self.apply().startswith("duplicate\n"))
        with self.assertRaisesRegex(HubError, "differs"):
            self.apply(acceptance="PUB-0002")
        self.assertEqual(refs, self.git("show-ref"))
        self.git("fsck", "--strict", "--no-dangling")

    def test_denies_unreviewed_and_tampered_bytes(self):
        self.check(quarantine=self.dest)
        with self.assertRaises(HubError):
            self.check(apply=self.dest)
        with self.assertRaises(HubError):
            self.apply(reviewed_sha256="a" * 64)
        with self.assertRaises(HubError):
            self.apply(acceptance="private/target")
        with self.assertRaises(FileExistsError):
            self.check(quarantine=self.dest)
        with self.assertRaisesRegex(HubError, "outside"):
            self.check(quarantine=self.target / "stage")
        (self.dest / "0000.blob").write_bytes(b"x" * len(self.payload))
        with self.assertRaisesRegex(HubError, "SHA256"):
            self.apply()
        self.assertFalse(self.target.exists())

    def test_existing_destination_and_foreign_ref_cannot_be_overwritten(self):
        self.init_target()
        self.check(quarantine=self.dest)
        self.rule["folder"] = "EXISTING.md"
        self.write_inputs()
        with self.assertRaisesRegex(HubError, "occupied"):
            self.apply()
        self.rule["folder"] = "reviewed"
        self.write_inputs()
        self.assertIn("imported", self.apply())
        ref = self.git("for-each-ref", "--format=%(refname)", "refs/heads/archive").decode().strip()
        self.git("update-ref", ref, self.rule["base"])  # simulate an unrelated branch at the same name
        before = self.git("show-ref")
        with self.assertRaises(HubError):
            self.apply()
        self.assertEqual(before, self.git("show-ref"))

    def test_invalid_nested_target_cannot_fall_back_to_parent_git(self):
        self.init_target()
        before = self.git("show-ref")
        nested = self.target / "wrong"
        (nested / ".git").mkdir(parents=True)
        self.rule["target"] = str(nested)
        self.write_inputs()
        self.check(quarantine=self.dest)
        with self.assertRaisesRegex(HubError, "local git"):
            self.apply()
        self.assertEqual(before, self.git("show-ref"))

    def test_two_concurrent_importers_publish_one_ref(self):
        self.init_target()
        self.check(quarantine=self.dest)
        barrier = threading.Barrier(2)
        native = subprocess.run

        def together(args, **kwargs):
            if "update-ref" in args:
                barrier.wait(timeout=90)
            return native(args, **kwargs)

        def import_once(_):
            try:
                return self.apply().splitlines()[0]
            except HubError as err:
                if "update-ref failed" not in str(err):
                    raise
                return "guarded"

        # Both importers must reach the final creation step. The real Git
        # processes, not a mocked response, decide who creates the branch.
        with patch("subprocess.run", together), ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(import_once, range(2))), ["guarded", "imported"])
        refs = self.git("for-each-ref", "--format=%(refname)", "refs/heads/archive").splitlines()
        self.assertEqual(len(refs), 1)
        self.assertTrue(self.apply().startswith("duplicate"))
        self.assertEqual(self.git("rev-parse", "HEAD").decode().strip(), self.rule["base"])
        self.assertEqual(self.git("status", "--porcelain"), b"")
        self.git("fsck", "--strict", "--no-dangling")

    def test_wrong_hash_truncation_download_failure_and_blob_id(self):
        self.item["sha256"] = "a" * 64
        self.write_inputs()
        with self.assertRaisesRegex(HubError, "SHA256"):
            self.check(quarantine=self.dest)
        self.item["sha256"] = sha256(self.payload)
        self.write_inputs()
        self.entry["sha"] = "3" * 40
        with self.assertRaisesRegex(HubError, "blob identity"):
            self.check(quarantine=self.dest)
        self.get.side_effect = lambda *a, **k: Response(self.payload[:-1])
        with self.assertRaisesRegex(HubError, "size"):
            self.check(quarantine=self.dest)
        self.get.side_effect = HubError("network failure during GET")
        with self.assertRaisesRegex(HubError, "network failure"):
            self.check(quarantine=self.dest)
        self.assertFalse(self.dest.exists() or self.target.exists())

    def test_denies_traversal_platform_aliases_and_active_extensions(self):
        for name in (
            "../file.md",
            "/outside.md",
            "C:/file.md",
            "x\\y.md",
            "dir//x.md",
            "file.md:stream",
            "a/./b.md",
            ".git/config.md",
            ".github/workflows/a.md",
            "f%2Fx.md",
            "PRN.md",
            "com1.md",
            "x./a.md",
            "aux /z.md",
            "a\u202eb.md",
            "a.zip",
            "run.cmd",
            "sitecustomize.py",
            "x.sh",
            "x.dll",
            "hooks/p.py",
        ):
            with self.subTest(name=name), self.assertRaises(HubError):
                self.item["path"] = name
                validate(self.manifest, self.policies)
        self.get.assert_not_called()

    def test_license_limits_pins_and_unknown_fields(self):
        for edit in (
            dict(license="Unapproved"),
            dict(license_note=""),
            dict(target="elsewhere"),
            dict(source=dict(self.source, commit="main")),
            dict(source=dict(self.source, repository="another/project")),
            dict(files=[dict(self.item, bytes=MAX_FILE + 1)]),
            dict(files=[dict(self.item, url="https://example.invalid")]),
            dict(files=[self.item, dict(self.item, path="SOURCE/DEMO.py")]),
            dict(files=[self.item, dict(self.item, path="source/demo.py/x.md")]),
        ):
            with self.subTest(edit=edit), self.assertRaises(HubError):
                validate(dict(self.manifest, **edit), self.policies)
        with self.assertRaises(HubError):
            decode(b'{"a":1,"a":2}')

    def test_denies_git_links_submodules_exec_truncated_and_local_hardlinks(self):
        for mode in ("120000", "160000", "100755"):
            self.entry["mode"] = mode
            with self.assertRaisesRegex(HubError, "linked"):
                self.check()
        self.tree["truncated"] = True
        with self.assertRaisesRegex(HubError, "incomplete"):
            self.check()
        self.get.assert_not_called()
        alias = self.root / "alias"
        os.link(self.file, alias)
        with self.assertRaisesRegex(HubError, "single regular"):
            plain(alias)

    def test_quarantine_hardlink_substitution_and_extra_files(self):
        self.check(quarantine=self.dest)
        extra = self.dest / "unexpected"
        extra.write_bytes(b"unexpected")
        with self.assertRaisesRegex(HubError, "incomplete or changed"):
            self.apply()
        extra.unlink()
        os.link(self.dest / "0000.blob", self.root / "outside")
        with self.assertRaisesRegex(HubError, "single regular file"):
            self.apply()

    def test_header_checks_for_explicit_binary_types(self):
        for path, data in (
            ("view.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"),
            ("asset.glb", b"glTF\x02\x00\x00\x00\x0c\x00\x00\x00"),
        ):
            item = dict(path=path, bytes=len(data), sha256=sha256(data))
            self.assertEqual(verify(item, data), data)
            corrupted = bytes(len(data))
            with self.assertRaises(HubError):
                verify(dict(item, sha256=sha256(corrupted)), corrupted)

    def test_release_metadata_tag_asset_id_and_digest(self):
        self.source.update(tag="v1", release_id=9)
        self.item["asset_id"] = 51
        asset = dict(
            id=51,
            state="uploaded",
            name="demo.py",
            size=len(self.payload),
            digest="sha256:" + self.item["sha256"],
        )
        self.api["releases/tags/v1"] = dict(id=9, tag_name="v1", draft=False, assets=[asset])
        self.api["git/ref/tags/v1"] = {"object": dict(type="tag", sha="a" * 40)}
        annotated = dict(type="commit", sha=self.source["commit"])
        self.api["git/tags/" + "a" * 40] = {"object": annotated}
        self.write_inputs()
        self.assertTrue(self.check().startswith("dry-run"))
        self.assertEqual(self.get.call_args.args[0], API + "/repos/author/project/releases/assets/51")
        self.assertTrue(self.get.call_args.kwargs["asset"])
        asset["digest"] = "sha256:" + "a" * 64
        with self.assertRaisesRegex(HubError, "asset"):
            self.check()
        annotated["sha"] = "f" * 40
        with self.assertRaisesRegex(HubError, "tag moved"):
            self.check()

    def test_same_content_different_origin_needs_review(self):
        self.init_target()
        self.check(quarantine=self.dest)
        self.apply()
        refs = self.git("show-ref")
        self.source["commit"] = "6" * 40
        self.api["git/commits/" + self.source["commit"]] = dict(sha="6" * 40, tree={"sha": "2" * 40})
        self.dest = self.root / "new-isolated"
        self.write_inputs()
        self.check(quarantine=self.dest)
        with self.assertRaisesRegex(HubError, "differs"):
            self.apply()
        self.assertEqual(self.git("show-ref"), refs)

    def test_rejects_active_content_and_pointer(self):
        for data in (
            b"MZ...",
            b"#! /bin/sh",
            b"\0text",
            b"PK\x03\x04",
            b"version https://git-lfs.github.com/spec/v1",
        ):
            item = dict(self.item, bytes=len(data), sha256=sha256(data))
            with self.subTest(data=data), self.assertRaises(HubError):
                verify(item, data)


class AssetTransportTest(unittest.TestCase):
    def test_redirect_is_anonymous_single_hop_and_allowlisted(self):
        for prefix in ("https://release-assets.githubusercontent.com/", "https://example.invalid/"):
            url = API + "/repos/owner/repo/releases/assets/27"
            redirect = urllib.error.HTTPError(url, 302, "", {"Location": prefix + "fixture"}, io.BytesIO())
            with patch("urllib.request.build_opener") as opener:
                opener.return_value.open.side_effect = [redirect, Response(b"data")]
                if "invalid" in prefix:
                    with self.assertRaises(HubError):
                        request(url, asset=True)
                else:
                    with request(url, asset=True) as response:
                        self.assertEqual(response.read(), b"data")
                    req = opener.return_value.open.call_args.args[0]
                    self.assertIsNone(req.get_header("Authorization"))
                    self.assertEqual(req.full_url, prefix + "fixture")
