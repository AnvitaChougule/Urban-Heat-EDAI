"""Download and unpack the data the app needs (about 680 MB download, 1.1 GB unpacked).

    python scripts/fetch_data.py                 # download from the GitHub Release and unpack at the repo root
    python scripts/fetch_data.py --zip FILE.zip  # use a zip you already downloaded
    python scripts/fetch_data.py --check         # only verify the files on disk against data/v6/MANIFEST.json

For the private GitHub repository, set GH_TOKEN or GITHUB_TOKEN with repository read access.
Every file is checked against the SHA-256 in data/v6/MANIFEST.json. Existing files that already match are kept.
Uses only the Python standard library.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "v6" / "MANIFEST.json"
REPO = "AnvitaChougule/Urban-Heat-EDAI"
TAG = "data-v1"
API = f"https://api.github.com/repos/{REPO}"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest() -> dict:
    if not MANIFEST.exists():
        sys.exit(f"{MANIFEST.relative_to(ROOT)} not found - pull the latest code first.")
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)


def check(manifest: dict) -> list:
    bad = []
    for rel, meta in manifest["files"].items():
        p = ROOT / rel
        if not p.exists() or p.stat().st_size != meta["bytes"] or sha256(p) != meta["sha256"]:
            bad.append(rel)
    return bad


def download(url: str, dest: Path):
    print(f"Downloading {url}")
    with urllib.request.urlopen(url) as r, open(dest, "wb") as f:
        _copy_response(r, f)


def _copy_response(response, dest):
    total = int(response.headers.get("Content-Length") or 0)
    done = 0
    while True:
        chunk = response.read(1 << 20)
        if not chunk:
            break
        dest.write(chunk)
        done += len(chunk)
        if total:
            print(f"\r  {done / 2**20:7.0f} / {total / 2**20:.0f} MB", end="", flush=True)
    print()


def _github_request(url: str, token: str, accept: str):
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": accept,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Urban-Heat-EDAI-data-fetcher",
        },
    )
    try:
        return urllib.request.urlopen(request)
    except urllib.error.HTTPError as error:
        if error.code in (401, 403, 404):
            sys.exit(
                "GitHub denied access to the release. Set GH_TOKEN (or GITHUB_TOKEN) "
                "to a token with read access to this private repository."
            )
        raise


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def download_release_asset(name: str, dest: Path, token: str):
    release_url = f"{API}/releases/tags/{TAG}"
    with _github_request(release_url, token, "application/vnd.github+json") as response:
        release = json.load(response)
    asset = next((item for item in release["assets"] if item["name"] == name), None)
    if asset is None:
        sys.exit(f"Release {TAG} does not contain the expected archive: {name}")

    asset_url = f"{API}/releases/assets/{asset['id']}"
    request = urllib.request.Request(
        asset_url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/octet-stream",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Urban-Heat-EDAI-data-fetcher",
        },
    )
    opener = urllib.request.build_opener(_NoRedirectHandler)
    try:
        response = opener.open(request)
    except urllib.error.HTTPError as error:
        if error.code in (301, 302, 303, 307, 308):
            download_url = error.headers.get("Location")
            error.close()
            if not download_url:
                sys.exit("GitHub returned an empty redirect for the release archive.")
            response = urllib.request.urlopen(download_url)
        elif error.code in (401, 403, 404):
            sys.exit(
                "GitHub denied access to the release asset. Check that your token has "
                "read access to this private repository."
            )
        else:
            raise

    print(f"Downloading GitHub Release asset {name}")
    with response, open(dest, "wb") as output:
        _copy_response(response, output)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", help="path to an already-downloaded data zip")
    ap.add_argument("--url", help="override the download URL")
    ap.add_argument("--check", action="store_true", help="only verify the data on disk")
    args = ap.parse_args()
    m = load_manifest()

    missing = check(m)
    if args.check or not missing:
        print("All data files present and verified." if not missing else
              f"{len(missing)} file(s) missing or different:\n  " + "\n  ".join(missing))
        sys.exit(0 if not missing else 1)

    print(f"{len(missing)} of {len(m['files'])} data files missing or out of date.")
    tmp = None
    if args.zip:
        zpath = Path(args.zip)
    elif args.url:
        tmp = Path(tempfile.mkdtemp())
        zpath = tmp / m["zip"]["name"]
        download(args.url, zpath)
    else:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            sys.exit(
                "This repository is private. Set GH_TOKEN (or GITHUB_TOKEN) to a "
                "token with read access, or provide a local archive with --zip."
            )
        tmp = Path(tempfile.mkdtemp())
        zpath = tmp / m["zip"]["name"]
        download_release_asset(m["zip"]["name"], zpath, token)
    if sha256(zpath) != m["zip"]["sha256"]:
        sys.exit("Zip checksum does not match data/v6/MANIFEST.json (wrong or incomplete download).")

    with zipfile.ZipFile(zpath) as z:
        for rel in missing:
            target = ROOT / rel
            if ".." in Path(rel).parts:
                sys.exit(f"refusing unsafe path {rel}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(rel) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            print(f"  unpacked {rel}")
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)
    still = check(m)
    if still:
        sys.exit(f"Verification failed for: {still}")
    print("Done: all data files verified.")


if __name__ == "__main__":
    main()
