"""Builds ``app_config.json``: the numbers the browser and the API share (cut-offs, costs, policy)."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from .config import (ADOPTION_CLASS_DAYS, ADOPTION_CLASS_LABELS, CARE_COSTS, MODELS_DIR,
                     POINTS_POLICY, WEB_MODELS_DIR)


def build_app_config(oof_probs: np.ndarray, qwk_thresholds) -> dict:
    p_long = np.asarray(oof_probs)[:, 4]
    quantiles = np.quantile(p_long, np.linspace(0, 1, 101))
    return {
        "p_long_quantiles": [round(float(q), 5) for q in quantiles],
        # "medium" = above the median risk, "high" = top quarter of risk
        "risk_cuts": {"medium": round(float(np.quantile(p_long, 0.5)), 4),
                      "high": round(float(np.quantile(p_long, 0.75)), 4)},
        "qwk_thresholds": [round(float(t), 5) for t in qwk_thresholds],
        "class_days": ADOPTION_CLASS_DAYS,
        "class_labels": ADOPTION_CLASS_LABELS,
        "care_costs": asdict(CARE_COSTS),
        "points_policy": asdict(POINTS_POLICY),
    }


def save_app_config(cfg: dict) -> None:
    for d in (MODELS_DIR, WEB_MODELS_DIR):
        Path(d).mkdir(parents=True, exist_ok=True)
        (Path(d) / "app_config.json").write_text(json.dumps(cfg, indent=1))


def load_app_config(directory: Path = MODELS_DIR) -> dict:
    return json.loads((Path(directory) / "app_config.json").read_text())
