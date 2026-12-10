"""Prepare or resume a GitHub release draft for an existing tag."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time


def prepare_draft(tag: str, paths: list[Path]) -> None:
    expected = {}
    for path in paths:
        with path.open("rb") as stream:
            expected[path.name] = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()

    # A GitHub write can take effect even if its response reports a server error.
    for delay in (1, 2, 4, 8, 0):
        response = subprocess.run(
            ["gh", "release", "view", tag, "--json", "isDraft,assets"],
            capture_output=True,
            text=True,
        )
        if response.returncode == 0:
            release = json.loads(response.stdout)
            uploaded = {
                asset["name"]: asset.get("digest")
                for asset in release["assets"]
                if asset["state"] == "uploaded"
            }
            missing = [str(path) for path in paths if path.name not in uploaded]
            mismatched = [
                name for name, digest in expected.items() if name in uploaded and uploaded[name] != digest
            ]
            if mismatched:
                raise RuntimeError(f"SHA-256 mismatch for {tag}: {', '.join(mismatched)}")
            if not missing:
                print(f"OK: all {len(paths)} assets of {tag} match the validated build")
                return
            if not release["isDraft"]:
                raise RuntimeError(f"Published release {tag} is missing: {', '.join(missing)}")
            if delay:
                subprocess.run(["gh", "release", "upload", tag, *missing])
        elif response.stderr.strip() == "release not found":
            if delay:
                subprocess.run(["gh", "release", "create", tag, "--verify-tag", "--draft", "--generate-notes"])
        else:
            print(response.stderr.strip(), flush=True)

        if delay:
            time.sleep(delay)
    raise RuntimeError(f"Could not verify release assets for {tag} after retries")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("assets", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        prepare_draft(args.tag, args.assets)
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
