#!/usr/bin/env python3
"""Run the same KDK add-on rules used by the kodi-review bot."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


KDK_COMMIT = "26e44c73d2be1b9039f5bc5a518a4d449c6de9eb"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kdk-source", type=Path, required=True)
    parser.add_argument("--release", choices=("omega", "piers"), required=True)
    args = parser.parse_args()
    source = args.kdk_source.resolve()
    commit = subprocess.run(
        ["git", "-C", str(source), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if commit != KDK_COMMIT:
        raise SystemExit("KDK commit mismatch: expected %s, got %s" % (KDK_COMMIT, commit))
    env = os.environ.copy()
    env["PYTHONPATH"] = str(source / "src")
    env["KDK_NO_UPDATE_CHECK"] = "1"
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="duskmate-kodi-review-") as temporary:
        subprocess.run(
            [sys.executable, str(root / "scripts" / "build_official_submission.py"), temporary],
            check=True,
        )
        command = [
            sys.executable, "-m", "kdk", "addon", "validate", "--isolated",
            "--release", args.release, str(Path(temporary) / "script.duskmate.backup"),
        ]
        return subprocess.call(command, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
