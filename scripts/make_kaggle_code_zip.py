"""Build pawsitive-code.zip: the code the Kaggle notebook imports, ready to upload as a Kaggle dataset.

Works the same in PowerShell, cmd and bash:

    python scripts/make_kaggle_code_zip.py

The zip holds only the ``pawsitive/`` package and the two small label files. It deliberately
leaves out ``data/train.csv`` and any other downloaded competition data, because the dataset
you upload to Kaggle will be public.
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABEL_FILES = ["data/breed_labels.csv", "data/color_labels.csv"]


def build(root: Path, out: Path) -> list[str]:
    names = []
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted((root / "pawsitive").rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            arc = path.relative_to(root).as_posix()  # forward slashes, also when built on Windows
            zf.write(path, arc)
            names.append(arc)
        for rel in LABEL_FILES:
            path = root / rel
            if path.exists():
                zf.write(path, rel)
                names.append(rel)
    return names


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "pawsitive-code.zip")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if not (args.root / "pawsitive" / "__init__.py").exists():
        ap.error(f"no pawsitive/ package under {args.root}")
    names = build(args.root, args.out)
    print(f"Wrote {args.out} ({len(names)} files, {args.out.stat().st_size / 1024:.0f} KB)")
    print("Upload it on Kaggle: Datasets > New Dataset > name it 'pawsitive-code' > make it Public.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
