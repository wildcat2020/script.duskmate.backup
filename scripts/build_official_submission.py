#!/usr/bin/env python3
"""Build the exact source-only folder proposed for Kodi's repo-scripts PR."""
import argparse
import shutil
from pathlib import Path

EXCLUDED_PARTS = {".git", ".github", ".pytest_cache", ".settings", "__pycache__", "tests", "scripts"}
EXCLUDED_NAMES = {".gitattributes", ".gitignore", "OFFICIAL_REPOSITORY_CHECKLIST.md", "SUBMISSION_PR_DRAFT.md"}
TEXT_SUFFIXES = {".json", ".md", ".po", ".py", ".txt", ".xml"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    target = args.destination.resolve() / "script.duskmate.backup"
    if target.exists():
        shutil.rmtree(target)
    for source in root.rglob("*"):
        relative = source.relative_to(root)
        if not source.is_file() or any(part in EXCLUDED_PARTS for part in relative.parts):
            continue
        if relative.name in EXCLUDED_NAMES or relative.suffix == ".pyc":
            continue
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        # Windows checkouts may use CRLF, while Kodi's repository and review bot
        # require source packages to use Unix line endings.  Normalize the exact
        # submission tree so local validation matches the Linux bot checkout.
        if destination.suffix.lower() in TEXT_SUFFIXES:
            content = destination.read_bytes().replace(b"\r\n", b"\n")
            destination.write_bytes(content)
    print(target)


if __name__ == "__main__":
    main()
