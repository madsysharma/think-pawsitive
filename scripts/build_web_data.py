"""Copy model metrics and lookup tables into web/data/ for the static site.

Usage:  python scripts/build_web_data.py
Writes: web/data/metrics.json, web/data/breeds.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from pawsitive.config import DATA_DIR, MODELS_DIR, WEB_DIR  # noqa: E402


def main() -> None:
    out = WEB_DIR / "data"
    out.mkdir(parents=True, exist_ok=True)
    listing = json.loads((MODELS_DIR / "listing_metrics.json").read_text())
    listing.pop("fold_metrics", None)
    metrics = {
        "listing": listing,
        "fraud": json.loads((MODELS_DIR / "fraud_metrics.json").read_text()),
        "matching": json.loads((MODELS_DIR / "matching_metrics.json").read_text()),
        "economics": json.loads((MODELS_DIR / "economics.json").read_text()),
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1))

    breeds = pd.read_csv(DATA_DIR / "breed_labels.csv")
    rows = [{"id": int(r.BreedID), "type": int(r.Type), "name": str(r.BreedName)}
            for r in breeds.itertuples()]
    # Put the most common choices first in each list.
    common = {307: 0, 266: 0, 265: 1, 264: 2}
    rows.sort(key=lambda b: (common.get(b["id"], 9), b["name"]))
    (out / "breeds.json").write_text(json.dumps(rows))
    print(f"wrote {out / 'metrics.json'} and {len(rows)} breeds")


if __name__ == "__main__":
    main()
