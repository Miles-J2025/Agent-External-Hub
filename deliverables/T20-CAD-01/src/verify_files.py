"""Verify an offline Release directory, including every PNG inside the ZIP."""

from pathlib import Path
import argparse
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def check(record, data):
    if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("Size or digest mismatch for " + record["name"])


def verify(directory):
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf8"))
    for asset in manifest["assets"]:
        name = asset["name"]
        if Path(name).name != name:
            raise ValueError("Expected file name only")
        check(asset, (directory / name).read_bytes())
        print("OK", name, asset["bytes"])
    files = json.loads((ROOT / "checks" / "previews.json").read_text(encoding="utf8"))
    with zipfile.ZipFile(directory / "T20-previews.zip") as z:
        if z.testzip() is not None:
            raise ValueError("Archive CRC failed")
        if set(z.namelist()) != {x["name"] for x in files if x["view"] != 1} | {"图组说明.txt", "LICENSE"}:
            raise ValueError("Unexpected archive member list")
        for item in files:
            if item["view"] == 1:
                check(item, (directory / item["name"]).read_bytes())
            else:
                check(item, z.read(item["name"]))
    print("Verified", len(files), "PNGs")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("directory", type=Path)
    verify(ap.parse_args().directory)
