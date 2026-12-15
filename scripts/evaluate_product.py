"""Build the demo catalogue, evaluate Sponsor Match, and compute unit economics.

Usage:  python scripts/evaluate_product.py
Writes: web/data/demo_pets.json, models/matching_metrics.json, models/economics.json
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

from pawsitive.app_config import load_app_config  # noqa: E402
from pawsitive.catalog import DEMO_SHELTERS, build_demo_catalog  # noqa: E402
from pawsitive.config import MODELS_DIR, WEB_DIR  # noqa: E402
from pawsitive.data import load_listings  # noqa: E402
from pawsitive.economics import unit_economics_report  # noqa: E402
from pawsitive.listing_model import ListingModel  # noqa: E402
from pawsitive.matching import evaluate_by_simulation  # noqa: E402


def main() -> None:
    df, source = load_listings()
    lm = ListingModel.load()
    cfg = load_app_config()
    pets = build_demo_catalog(df, lm.predict_proba, cfg)
    out = WEB_DIR / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "demo_pets.json").write_text(json.dumps(
        {"note": "SYNTHETIC demo pets: attributes sampled from the PetFinder.my distribution, "
                 "names/descriptions/shelters invented. Risk and goals are real model outputs.",
         "shelters": [{"id": a, "name": b, "state": c} for a, b, c in DEMO_SHELTERS],
         "pets": pets}, indent=1))
    print(f"demo pets: {len(pets)}  tiers: "
          f"{ {t: sum(p['risk_tier'] == t for p in pets) for t in ('low', 'medium', 'high')} }")

    sim = evaluate_by_simulation(pets)
    summary = sim.groupby("policy")[["like_rate_during_swipes", "top5_true_like_prob",
                                     "top5_need_weighted_value"]].mean().round(4)
    print(summary.to_string())
    (MODELS_DIR / "matching_metrics.json").write_text(json.dumps(
        {"n_simulated_donors": int(sim["donor"].nunique()), "swipes_per_donor": 12,
         "by_policy": summary.to_dict(orient="index"),
         "note": "Synthetic donors with hidden preferences; measures learning, not real behaviour."},
        indent=2))

    econ = unit_economics_report()
    (MODELS_DIR / "economics.json").write_text(json.dumps(econ, indent=2, default=float))
    print(json.dumps({k: econ[k] for k in ("funds_per_1k_mau_rm", "worst_infra_rm_per_1k_mau",
                                           "p5_funds_to_cost_ratio")}, indent=1, default=float))
    for row in econ["infra_cost_by_scale"]:
        print(row)


if __name__ == "__main__":
    main()
