"""Replace the YOUR_GITHUB_USER / YOUR_KAGGLE_USER / YOUR_VIDEO_ID placeholders in text files.

Works the same in PowerShell, cmd and bash, and keeps files as UTF-8 without changing their
line endings. Run it from anywhere:

    python scripts/fill_placeholders.py --github madsysharma --kaggle <kaggle-user> --video <youtube-id>

Leave out --kaggle or --video until you have them; run it again later to fill those in.
Add --dry-run to see which files would change without writing anything.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".md", ".ipynb", ".html", ".py", ".js", ".mjs", ".json", ".yml", ".yaml", ".txt"}
SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".pytest_cache", ".ipynb_checkpoints"}
# Files that mention the placeholders on purpose (instructions and this script).
SKIP_FILES = {Path("scripts/fill_placeholders.py"), Path("docs/SUBMISSION_CHECKLIST.md"),
              Path("tests/test_tools.py")}

PATTERNS = {
    "github": (r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", "YOUR_GITHUB_USER"),
    "kaggle": (r"[A-Za-z0-9_-]{1,40}", "YOUR_KAGGLE_USER"),
    "video": (r"[A-Za-z0-9_-]{6,20}", "YOUR_VIDEO_ID"),
}


def text_files(root: Path):
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts) or rel in SKIP_FILES:
            continue
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
            yield path


def fill(root: Path, values: dict[str, str], dry_run: bool = False) -> list[tuple[Path, int]]:
    changed = []
    for path in text_files(root):
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue  # not a UTF-8 text file; leave it alone
        new, count = text, 0
        for key, value in values.items():
            placeholder = PATTERNS[key][1]
            count += new.count(placeholder)
            new = new.replace(placeholder, value)
        if count:
            changed.append((path.relative_to(root), count))
            if not dry_run:
                path.write_bytes(new.encode("utf-8"))  # bytes in, bytes out: line endings unchanged
    return changed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--github", required=True, help="GitHub user or organisation that hosts the repo")
    ap.add_argument("--kaggle", help="Kaggle username (for the notebook link)")
    ap.add_argument("--video", help="YouTube video ID (the part after watch?v= or youtu.be/)")
    ap.add_argument("--dry-run", action="store_true", help="only list the files that would change")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    values = {}
    for key in ("github", "kaggle", "video"):
        value = getattr(args, key)
        if value is None:
            continue
        if not re.fullmatch(PATTERNS[key][0], value):
            ap.error(f"--{key} {value!r} does not look valid")
        values[key] = value

    changed = fill(args.root, values, args.dry_run)
    verb = "Would update" if args.dry_run else "Updated"
    for rel, count in changed:
        print(f"{verb} {rel} ({count} placeholder{'s' if count != 1 else ''})")
    if not changed:
        print("No placeholders found for the values given (already filled in?).")
    remaining = [k for k in PATTERNS if k not in values]
    if remaining:
        print("Still to fill later: " + ", ".join(PATTERNS[k][1] for k in remaining))
    return 0


if __name__ == "__main__":
    sys.exit(main())
