"""Simulate engagement, train and evaluate the Paw Points abuse filter, export for the browser.

Usage:  python scripts/train_fraud_model.py
Writes: models/fraud_model.joblib, models/fraud_metrics.json, web/models/fraud_*.onnx|json
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore", category=UserWarning)

from pawsitive.config import MODELS_DIR  # noqa: E402
from pawsitive.engagement import simulate_events, user_day_features  # noqa: E402
from pawsitive.fraud_model import export_onnx, train_and_evaluate  # noqa: E402


def main() -> None:
    events, users = simulate_events(n_users=6000, n_days=3)
    F = user_day_features(events).merge(users[["user_id", "family"]], on="user_id")
    model, metrics = train_and_evaluate(F, F["family"], F["user_id"])
    metrics["simulated_users"] = int(len(users))
    metrics["simulated_events"] = int(len(events))
    model.save(MODELS_DIR)
    export_onnx(model)
    (MODELS_DIR / "fraud_metrics.json").write_text(json.dumps(metrics, indent=2))
    F.sample(400, random_state=0).to_csv(MODELS_DIR / "fraud_feature_sample.csv", index=False)
    a, b = metrics["test_all_families"], metrics["after_one_review_cycle"]
    print(f"known attacks caught: {metrics['test_seen_families_only']['fraud_user_days_caught']:.3f}")
    print(f"unseen family caught (before review): {a['per_family_flag_rate']['point_farmer']:.3f}")
    print(f"unseen family caught (after 1 review cycle): {b['per_family_flag_rate']['point_farmer']:.3f}")
    print(f"honest user-days flagged: {b['honest_user_days_flagged']:.4f}")
    print(f"share of payout to fraud: none={a['share_of_unfiltered_payout_to_fraud']:.3f} "
          f"filtered={a['share_of_filtered_payout_to_fraud']:.3f} "
          f"after-review={b['share_of_filtered_payout_to_fraud']:.3f}")


if __name__ == "__main__":
    main()
