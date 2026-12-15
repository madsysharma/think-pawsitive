"""Train and validate Model A (adoption speed), then export it for the browser.

Usage:  python scripts/train_listing_model.py [--quick]

Writes:
  models/listing_model.txt, models/feature_spec.json, models/listing_thresholds.json
  models/listing_metrics.json, models/listing_oof.csv, models/listing_importance.csv
  web/models/listing_model.onnx, web/models/feature_spec.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pawsitive.app_config import build_app_config, save_app_config  # noqa: E402
from pawsitive.config import MODELS_DIR, WEB_MODELS_DIR  # noqa: E402
from pawsitive.data import load_listings  # noqa: E402
from pawsitive.listing_model import (cross_validate, expected_class, export_onnx,  # noqa: E402
                                     train_final)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="skip the two ablation CV runs")
    args = ap.parse_args()

    df, source = load_listings()
    print(f"data: {source}  rows={len(df)}  rescuers={df['RescuerID'].nunique()}")
    MODELS_DIR.mkdir(exist_ok=True, parents=True)

    # The shipped configuration: structured fields + description statistics + rescuer volume,
    # no bag-of-words (see the ablations below for why).
    ship = dict(max_vocab=0, min_rescuers=1)
    print("[1/3] GroupKFold by rescuer: shipped model")
    main_cv = cross_validate(df, use_text=True, grouped=True, **ship)
    metrics = {"data_source": source if source == "synthetic" else "petfinder_adoption_table",
               "n_rows": int(len(df)), "n_rescuers": int(df["RescuerID"].nunique()),
               "shipped": main_cv.summary,
               "fold_metrics": main_cv.fold_metrics,
               "ablations": {}}
    print(json.dumps(main_cv.summary, indent=1))

    if not args.quick:
        print("[2/3] ablations (all GroupKFold unless stated)")
        runs = {
            "without_rescuer_listings": dict(tab_drop=("rescuer_listings",), **ship),
            "plus_tfidf_1500_words": dict(max_vocab=1500, min_rescuers=1),
            "plus_tfidf_300_words_used_by_30plus_rescuers": dict(max_vocab=300, min_rescuers=30),
        }
        for name, kw in runs.items():
            r = cross_validate(df, use_text=True, grouped=True, verbose=False, **kw)
            metrics["ablations"][name] = r.summary
            print(f"  {name}: qwk={r.summary['qwk']:.4f} "
                  f"logloss={r.summary['multi_logloss']:.4f} auc={r.summary['long_stay_auc']:.4f}")
        r = cross_validate(df, use_text=True, grouped=False, verbose=False, **ship)
        metrics["ablations"]["leaky_random_kfold_same_features"] = r.summary
        print(f"  random KFold (leaky): qwk={r.summary['qwk']:.4f} auc={r.summary['long_stay_auc']:.4f}")

    print("[3/3] final model on all rows + ONNX export")
    n_rounds = int(round(main_cv.summary["mean_best_iter"] * 1.1))
    lm = train_final(df, n_rounds=n_rounds, oof_scores=expected_class(main_cv.oof), **ship)
    lm.save(MODELS_DIR)
    metrics["final_n_rounds"] = n_rounds
    metrics["qwk_thresholds"] = lm.rounder.thresholds.tolist()
    onnx_path = export_onnx(lm)
    shutil.copy(MODELS_DIR / "feature_spec.json", WEB_MODELS_DIR / "feature_spec.json")
    metrics["onnx_bytes"] = onnx_path.stat().st_size
    save_app_config(build_app_config(main_cv.oof, lm.rounder.thresholds))

    (MODELS_DIR / "listing_metrics.json").write_text(json.dumps(metrics, indent=2))
    oof = pd.DataFrame(main_cv.oof, columns=[f"p{k}" for k in range(5)])
    oof["AdoptionSpeed"] = df["AdoptionSpeed"].to_numpy()
    oof["Type"] = df["Type"].to_numpy()
    oof["Age"] = df["Age"].to_numpy()
    oof["PhotoAmt"] = df["PhotoAmt"].to_numpy()
    oof["Sterilized"] = df["Sterilized"].to_numpy()
    oof["RescuerID"] = df["RescuerID"].astype("category").cat.codes.to_numpy()
    oof.to_csv(MODELS_DIR / "listing_oof.csv", index=False)
    main_cv.importances.head(40).rename("gain_share").to_csv(MODELS_DIR / "listing_importance.csv")
    print(f"saved. ONNX size = {metrics['onnx_bytes'] / 1e6:.2f} MB, rounds={n_rounds}")
    print("top features:\n", main_cv.importances.head(15).round(4).to_string())
    np.set_printoptions(precision=4)


if __name__ == "__main__":
    main()
