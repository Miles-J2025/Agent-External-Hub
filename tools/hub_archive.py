"""Check public files by default. Explicit quarantine and offline import are separate steps."""

import argparse
import http.client
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from hub_common import SHA, HubError, decode, require
from hub_manifest import MAX_JSON, download, safe_path, sha256, validate, verify


def plain(path, *, folder=False):
    """Reject symlinks, Windows reparse points and nonregular files before opening."""
    path = Path(path).absolute()
    require(".." not in path.parts, "unsafe local path")
    for entry in (*reversed(path.parents), path):
        info = entry.lstat()
        require(
            not stat.S_ISLNK(info.st_mode)
            and not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
            "linked local path",
        )
        if entry != path or folder:
            require(stat.S_ISDIR(info.st_mode), "not an ordinary directory")
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "not a single regular file")
    return path


def read(path, limit=MAX_JSON):
    with plain(path).open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "oversized local file")
    return data


def stage(dest, raw, payloads):
    """Never materialize contributor filenames or populate an existing directory."""
    plain(dest.parent, folder=True)
    dest.mkdir(mode=0o700)
    for n, data in enumerate(payloads):
        with (dest / f"{n:04d}.blob").open("xb") as stream:
            stream.write(data)
    with (dest / "manifest.json").open("xb") as stream:
        stream.write(raw)


def reviewed(dest, raw, items):
    plain(dest, folder=True)
    expected = {f"{n:04d}.blob" for n in range(len(items))} | {"manifest.json"}
    require(
        {p.name for p in dest.iterdir()} == expected and read(dest / "manifest.json") == raw,
        "quarantine incomplete or changed",
    )
    # Read once. The bytes rechecked here are the exact bytes sent to hash-object.
    return [verify(item, read(dest / f"{n:04d}.blob", item["bytes"])) for n, item in enumerate(items)]


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def write_branch(policy, manifest, raw, payloads, acceptance):
    """Use a private index, raw blobs and a create-only ref. No checkout or push."""
    require(
        "target" in policy and Path(policy["target"]).is_absolute() and SHA.fullmatch(policy["base"]),
        "missing local target or full base SHA",
    )
    target = plain(policy["target"], folder=True)
    plain(target / ".git", folder=True)
    folder, base = policy["folder"], policy["base"]
    require(len(safe_path(folder)) == 1, "expected a fresh top-level folder")
    task = manifest["task"]
    pairs = sorted((f["path"], f["sha256"]) for f in manifest["files"])
    key = sha256(canonical([task, pairs]))
    ref = f"refs/heads/archive/{task}/{key}"
    record = dict(
        accepted=acceptance,
        issue=manifest["issue"],
        source=manifest["source"],
        manifest_sha256=sha256(raw),
        task=task,
        base=base,
        folder=folder,
        ref=ref,
    )
    content = {"manifest.json": raw, "record.json": canonical(record)}
    for item, data in zip(manifest["files"], payloads, strict=True):
        content["files/" + item["path"]] = data

    git = shutil.which("git")
    require(git, "Git required on PATH")
    with tempfile.TemporaryDirectory() as tmp:
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(
            GIT_DIR=str(target / ".git"),
            GIT_WORK_TREE=str(target),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_NO_LAZY_FETCH="1",
            GIT_NO_REPLACE_OBJECTS="1",
            GIT_TERMINAL_PROMPT="0",
            GIT_INDEX_FILE=str(Path(tmp) / "index"),
        )
        options = [
            git,
            "-c",
            "user.name=Hub Archive",
            "-c",
            "user.email=archive@example.invalid",
            "-c",
            f"core.hooksPath={Path(tmp) / 'disabled'}",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "protocol.allow=never",
            "-c",
            "commit.gpgSign=false",
            "-c",
            "core.splitIndex=false",
        ]

        def run(*args, data=b""):
            proc = subprocess.run(
                options + list(args),
                cwd=target,
                input=data,
                env=env,
                capture_output=True,
                timeout=60,
                check=False,
            )
            require(proc.returncode == 0, f"local git {args[0]} failed; check mapping or concurrent import")
            return proc.stdout.rstrip(b"\n")

        require(run("cat-file", "-t", base) == b"commit", "invalid base commit")
        roots = run("ls-tree", "-z", "--name-only", base).decode("utf-8").split("\0")
        require(
            folder.casefold() not in {x.casefold() for x in roots} and not os.path.lexists(target / folder),
            "destination already occupied",
        )
        prior = run("for-each-ref", "--format=%(objectname)", ref)
        if prior:
            require(
                run("rev-list", "--parents", "-1", ref) == prior + b" " + base.encode()
                and run("cat-file", "blob", f"{ref}:{folder}/record.json")
                == content["record.json"].rstrip(b"\n"),
                "existing archive differs; manual review required",
            )
        run("read-tree", base)
        for name, blob in content.items():
            oid = run("hash-object", "--no-filters", "-w", "--stdin", data=blob).decode()
            run("update-index", "--add", "--cacheinfo", "100644", oid, f"{folder}/{name}")
        tree = run("write-tree")
        if prior:
            require(
                run("rev-parse", ref + "^{tree}") == tree, "existing archive differs; manual review required"
            )
            return "duplicate"
        message = f"Archive {task} {acceptance}\n\nManifest-SHA256: {sha256(raw)}\n"
        commit = run("commit-tree", tree.decode(), "-p", base, data=message.encode()).decode()
        run("update-ref", "--no-deref", ref, commit, "0" * 40)
        return "imported"


def archive(
    manifest_file, policy_file, *, quarantine=None, apply=None, reviewed_sha256=None, acceptance=None
):
    require(not (quarantine and apply), "choose one operation")
    raw = read(manifest_file)
    digest = sha256(raw)
    manifest, policies = decode(raw), decode(read(policy_file))
    policy = validate(manifest, policies)
    if apply:
        require(
            reviewed_sha256 == digest
            and acceptance
            and re.fullmatch("PUB-[A-Z0-9][A-Z0-9-]{0,47}", acceptance),
            "apply needs exact reviewed SHA256 and public acceptance id",
        )
        data = reviewed(Path(apply), raw, manifest["files"])
        result = write_branch(policy, manifest, raw, data, acceptance)
        return f"{result}\nARCHIVED {manifest['task']} {manifest['source']['commit']} {acceptance}"
    require(reviewed_sha256 is None and acceptance is None, "review flags only apply to import")
    if quarantine and "target" in policy:
        require(
            not Path(quarantine).absolute().is_relative_to(Path(policy["target"]).absolute()),
            "quarantine must be outside the target",
        )
    data = download(manifest)
    if quarantine:
        stage(Path(quarantine), raw, data)
    mode = "quarantined" if quarantine else "dry-run"
    return f"{mode}: {len(data)} files, {sum(map(len, data))} bytes, manifest SHA256 {digest}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--policy", required=True, type=Path, help="trusted local mappings only")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--quarantine", type=Path, help="write numbered blobs to a NEW directory")
    group.add_argument("--apply", type=Path, help="offline import of reviewed quarantine")
    parser.add_argument("--reviewed-sha256", help="digest of the exact reviewed manifest bytes")
    parser.add_argument("--acceptance", help="maintainer-issued public id, e.g. PUB-42")
    args = parser.parse_args()
    print(
        archive(
            args.manifest,
            args.policy,
            quarantine=args.quarantine,
            apply=args.apply,
            reviewed_sha256=args.reviewed_sha256,
            acceptance=args.acceptance,
        )
    )


if __name__ == "__main__":
    try:
        main()
    except HubError as err:
        sys.exit(f"archive: {err}")
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
        http.client.HTTPException,
        subprocess.SubprocessError,
    ):
        sys.exit("archive: invalid input, download failure or unavailable local path; review and retry")
