"""Package the data the app needs into one zip for a GitHub Release, plus a checksum manifest.

    python scripts/package_data.py            # -> release/urban-heat-edai-data-<version>.zip + data/v6/MANIFEST.json

The zip holds paths relative to the repo root (data/...), so unzipping at the repo root restores the layout.
data/v6/extras/ (files the app does not read) is not included. Commit data/v6/MANIFEST.json; upload the zip as a
Release asset under the tag named in scripts/fetch_data.py.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCLUDE = ["data/cb_res_mean.cbm", "data/v6/dataset", "data/v6/model", "data/v6/outputs"]
# already-compressed formats are stored, everything else is deflated
STORE = {".parquet", ".png", ".pkl", ".cbm"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def files() -> list:
    out = []
    for item in INCLUDE:
        p = ROOT / item
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            out += sorted(x for x in p.rglob("*") if x.is_file() and x.name != "MANIFEST.json")
        else:
            sys.exit(f"missing: {item}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    args = ap.parse_args()
    fs = files()
    manifest = {"version": args.version, "created": time.strftime("%Y-%m-%d"),
                "files": {}}
    out_dir = ROOT / "release"
    out_dir.mkdir(exist_ok=True)
    zpath = out_dir / f"urban-heat-edai-data-{args.version}.zip"
    with zipfile.ZipFile(zpath, "w", allowZip64=True) as z:
        for p in fs:
            rel = p.relative_to(ROOT).as_posix()
            manifest["files"][rel] = {"bytes": p.stat().st_size, "sha256": sha256(p)}
            comp = zipfile.ZIP_STORED if p.suffix.lower() in STORE else zipfile.ZIP_DEFLATED
            z.write(p, rel, compress_type=comp, compresslevel=6 if comp == zipfile.ZIP_DEFLATED else None)
            print(f"  + {rel} ({p.stat().st_size / 2**20:.1f} MB)")
    manifest["zip"] = {"name": zpath.name, "bytes": zpath.stat().st_size, "sha256": sha256(zpath)}
    (ROOT / "data" / "v6").mkdir(parents=True, exist_ok=True)
    with open(ROOT / "data" / "v6" / "MANIFEST.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    total = sum(v["bytes"] for v in manifest["files"].values())
    print(f"\n{len(fs)} files, {total / 2**20:.0f} MB -> {zpath.relative_to(ROOT)} ({zpath.stat().st_size / 2**20:.0f} MB)")
    print(f"zip sha256 {manifest['zip']['sha256']}")
    print("Wrote data/v6/MANIFEST.json (commit it). Upload the zip as a GitHub Release asset.")


if __name__ == "__main__":
    main()
