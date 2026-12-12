"""Strict manifest, policy and anonymous public-source checks for hub_archive."""

import hashlib
import re
import unicodedata
from pathlib import PurePosixPath
from urllib.parse import quote

from hub_common import REPO, SHA, TASK, GitHub, request, require

DIGEST = re.compile("[0-9a-f]{64}")
MAX_FILE = 16 * 1024 * 1024
MAX_BATCH = 64 * 1024 * 1024
MAX_JSON = 1024 * 1024
TEXT = {".txt", ".md", ".json", ".csv", ".py", ".step", ".stp"}
TYPES = TEXT | {".png", ".glb"}
DEVICES = re.compile(r"(?:aux|con|nul|prn|com[0-9]|lpt[0-9])", re.I)
UNSAFE = {"hooks", "__pycache__", "sitecustomize.py", "usercustomize.py", "desktop.ini"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def positive_id(value):
    return type(value) is int and 0 < value < 2**63


def safe_path(path):
    require(
        isinstance(path, str)
        and 0 < len(path.encode()) <= 240
        and unicodedata.normalize("NFKC", path) == path,
        "unsafe path",
    )
    parts = path.split("/")
    require(len(parts) <= 12, "path too deep")
    for part in parts:
        require(
            re.fullmatch(r"[\w][\w .-]{0,95}", part)
            and not part.endswith((" ", "."))
            and not DEVICES.fullmatch(part.split(".")[0].rstrip())
            and part.casefold() not in UNSAFE,
            "unsafe path",
        )
    return parts


def validate(manifest, policies):
    """Policy is local. No target, URL override, script or extra field is accepted."""
    required = {
        "schema",
        "task",
        "issue",
        "source",
        "version",
        "license",
        "license_note",
        "files",
        "reproduce",
    }
    require(
        isinstance(manifest, dict)
        and set(manifest) == required
        and type(manifest["schema"]) is int
        and manifest["schema"] == 1,
        "unknown manifest schema",
    )
    task = manifest["task"]
    require(re.fullmatch(TASK, task) and task in policies, "task not mapped")
    policy = policies[task]
    require(
        set(policy)
        in (
            {"repository", "issue", "licenses", "extensions"},
            {"repository", "issue", "licenses", "extensions", "target", "base", "folder"},
        ),
        "invalid local policy",
    )
    require(
        manifest["issue"] == policy["issue"]
        and re.fullmatch(r"https://github\.com/" + REPO.pattern + r"/issues/[1-9][0-9]*", manifest["issue"]),
        "unexpected Issue",
    )
    require(re.fullmatch(r"[\w.-]{1,64}", manifest["version"]), "invalid version")
    require(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+-]{0,95}", manifest["license"])
        and isinstance(policy["licenses"], list)
        and manifest["license"] in policy["licenses"]
        and isinstance(manifest["license_note"], str)
        and manifest["license_note"].strip(),
        "license missing or not allowed",
    )
    require(
        isinstance(manifest["reproduce"], list)
        and manifest["reproduce"]
        and all(isinstance(s, str) and s.strip() for s in manifest["reproduce"]),
        "missing reproduction",
    )
    source = manifest["source"]
    release = "release_id" in source
    fields = {"repository", "commit"} | ({"tag", "release_id"} if release else set())
    require(
        set(source) == fields
        and REPO.fullmatch(source["repository"])
        and policy["repository"] == source["repository"]
        and SHA.fullmatch(source["commit"]),
        "expected approved repository and full commit",
    )
    if release:
        require(
            positive_id(source["release_id"])
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", source["tag"])
            and ".." not in source["tag"],
            "invalid release pin",
        )
    files = manifest["files"]
    require(isinstance(files, list) and 0 < len(files) <= 256, "invalid file count")
    require(
        isinstance(policy["extensions"], list) and set(policy["extensions"]) <= TYPES,
        "unsupported local type policy",
    )
    names, dirs, assets = set(), {}, set()
    total = 0
    for item in files:
        fields = {"path", "bytes", "sha256"} | ({"asset_id"} if release else set())
        require(set(item) == fields, "unknown file fields")
        name = item["path"]
        parts = safe_path(name)
        require(PurePosixPath(name).suffix.lower() in policy["extensions"], "disallowed file type")
        for i in range(1, len(parts)):
            folder = "/".join(parts[:i])
            key = folder.casefold()
            require(key not in names and dirs.setdefault(key, folder) == folder, "path collision")
        require(name.casefold() not in names | dirs.keys(), "path collision")
        names.add(name.casefold())
        if release:
            require(
                positive_id(item["asset_id"]) and item["asset_id"] not in assets,
                "invalid or duplicate asset id",
            )
            assets.add(item["asset_id"])
        require(
            type(item["bytes"]) is int
            and 0 <= item["bytes"] <= MAX_FILE
            and DIGEST.fullmatch(item["sha256"]),
            "invalid size or digest",
        )
        total += item["bytes"]
    require(total <= MAX_BATCH, "oversized batch")
    return policy


def verify(item, data):
    require(len(data) == item["bytes"], "wrong file size")
    require(sha256(data) == item["sha256"], "SHA256 mismatch")
    ext = PurePosixPath(item["path"]).suffix.lower()
    if ext in TEXT:
        text = data.decode("utf-8-sig")
        require(
            "\x00" not in text
            and not text.lstrip().startswith(
                ("#!", "MZ", "PK\x03\x04", "version https://git-lfs.github.com/spec/")
            ),
            "unsafe content or LFS pointer",
        )
    elif ext == ".png":
        require(data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR", "bad PNG header")
    elif ext == ".glb":
        require(
            data.startswith(b"glTF\x02\x00\x00\x00") and int.from_bytes(data[8:12], "little") == len(data),
            "bad GLB header",
        )
    return data


def commit_urls(api, source, files):
    commit = api.get("git/commits/" + source["commit"])
    tree_id = commit["tree"]["sha"]
    require(commit["sha"] == source["commit"] and SHA.fullmatch(tree_id), "wrong commit")
    tree = api.get(f"git/trees/{tree_id}?recursive=1")
    require(tree["sha"] == tree_id and tree["truncated"] is False, "incomplete Git tree")
    entries = {entry["path"]: entry for entry in tree["tree"]}
    for item in files:
        entry = entries.get(item["path"])
        require(
            entry
            and entry["mode"] == "100644"
            and entry["type"] == "blob"
            and entry["size"] == item["bytes"]
            and SHA.fullmatch(entry["sha"]),
            "source is missing, executable, linked or wrong size",
        )
        url = f"https://raw.githubusercontent.com/{api.repo}/{commit['sha']}/{quote(item['path'])}"
        yield url, entry["sha"]


def release_urls(api, source, files):
    tag = source["tag"]
    release = api.get("releases/tags/" + tag)
    require(
        release["id"] == source["release_id"] and release["tag_name"] == tag and release["draft"] is False,
        "unpublished or changed release",
    )
    obj = api.get("git/ref/tags/" + tag)["object"]
    for _ in range(5):
        if obj["type"] != "tag":
            break
        require(SHA.fullmatch(obj["sha"]), "invalid tag")
        obj = api.get("git/tags/" + obj["sha"])["object"]
    require(obj["type"] == "commit" and obj["sha"] == source["commit"], "release tag moved")
    assets = {a["id"]: a for a in release["assets"]}
    for item in files:
        asset = assets.get(item["asset_id"])
        require(
            asset
            and asset["state"] == "uploaded"
            and asset["size"] == item["bytes"]
            and asset["name"] == PurePosixPath(item["path"]).name
            and (not asset.get("digest") or asset["digest"] == "sha256:" + item["sha256"]),
            "release asset missing or changed",
        )
        yield api.base + "releases/assets/" + str(item["asset_id"]), None


def download(manifest):
    source, files = manifest["source"], manifest["files"]
    api = GitHub(source["repository"])
    getter = release_urls if "release_id" in source else commit_urls
    urls = list(getter(api, source, files))
    payloads = []
    for item, (url, oid) in zip(files, urls, strict=True):
        with request(url, asset=oid is None, accept="application/octet-stream") as response:
            require(response.status == 200, "unexpected download status")
            data = response.read(item["bytes"] + 1)
        payloads.append(verify(item, data))
        if oid:
            header = f"blob {len(data)}\0".encode()
            require(
                hashlib.sha1(header + data, usedforsecurity=False).hexdigest() == oid,
                "Git blob identity mismatch",
            )
    return payloads
