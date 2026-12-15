"""Model C: abuse filter for Paw Points (layered: rules + supervised GBM + anomaly detector).

* Rules: hard daily point cap per user (config.POINTS_POLICY).
* Supervised LightGBM: learns known attack patterns (scripted bots, click farms).
* IsolationForest: flags user-days unlike typical honest behaviour, to catch NEW attacks.

``score = max(p_gbm, p_anomaly)``; a user-day with score >= threshold has its points withheld
(sent to a human review queue, never silently confiscated).

Evaluation is split by USER, and the ``point_farmer`` family is excluded from training to
measure how the filter does on an attack it has never seen.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit

from .config import MODELS_DIR, POINTS_POLICY, RANDOM_SEED, WEB_MODELS_DIR
from .engagement import FEATURES, HELD_OUT_FAMILY

GBM_PARAMS = dict(n_estimators=150, learning_rate=0.05, num_leaves=15, min_child_samples=30,
                  subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
                  n_jobs=2, verbose=-1, random_state=RANDOM_SEED)


def _x(df: pd.DataFrame) -> np.ndarray:
    return df[FEATURES].to_numpy(dtype=np.float32)


@dataclass
class FraudModel:
    gbm: lgb.LGBMClassifier
    iso: IsolationForest
    iso_center: float  # anomaly score at which p_anomaly = 0.5
    iso_scale: float
    threshold: float = POINTS_POLICY.fraud_threshold

    def p_gbm(self, F: pd.DataFrame) -> np.ndarray:
        return self.gbm.predict_proba(_x(F))[:, 1]

    def p_anomaly(self, F: pd.DataFrame) -> np.ndarray:
        # IsolationForest.score_samples: higher = more normal. Flip and squash to [0, 1].
        raw = -self.iso.score_samples(_x(F))
        return 1.0 / (1.0 + np.exp(-(raw - self.iso_center) / self.iso_scale))

    def score(self, F: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame({"p_gbm": self.p_gbm(F), "p_anomaly": self.p_anomaly(F)}, index=F.index)
        out["score"] = out[["p_gbm", "p_anomaly"]].max(axis=1)
        out["flagged"] = out["score"] >= self.threshold
        return out

    # ------------------------------------------------------------------ persistence
    def save(self, directory: Path = MODELS_DIR) -> None:
        """Saved as a plain dict of library objects (LightGBM, scikit-learn) and numbers, so the
        file does not depend on this package's module name and survives a rename."""
        import joblib

        directory.mkdir(parents=True, exist_ok=True)
        joblib.dump({"format": 2, "gbm": self.gbm, "iso": self.iso, "iso_center": self.iso_center,
                     "iso_scale": self.iso_scale, "threshold": self.threshold},
                    directory / "fraud_model.joblib")

    @staticmethod
    def load(directory: Path = MODELS_DIR) -> "FraudModel":
        import sys

        import joblib

        # Files saved before the project was renamed pickled the whole object under the old
        # module path "pawsitive.fraud_model"; point that name at this module so they still load.
        sys.modules.setdefault("pawsitive", sys.modules[__package__])
        sys.modules.setdefault("pawsitive.fraud_model", sys.modules[__name__])
        obj = joblib.load(directory / "fraud_model.joblib")
        if isinstance(obj, FraudModel):
            return obj
        return FraudModel(obj["gbm"], obj["iso"], obj["iso_center"], obj["iso_scale"],
                          obj.get("threshold", POINTS_POLICY.fraud_threshold))


def fit_fraud_model(F_train: pd.DataFrame, y_train: np.ndarray, human_mask: np.ndarray,
                    anomaly_fpr: float = 0.005) -> FraudModel:
    """``human_mask`` marks rows believed honest; used only to place the anomaly cut-off so that
    ``anomaly_fpr`` of honest user-days cross it."""
    gbm = lgb.LGBMClassifier(**GBM_PARAMS).fit(_x(F_train), y_train)
    iso = IsolationForest(n_estimators=100, max_samples=256, random_state=RANDOM_SEED,
                          n_jobs=2).fit(_x(F_train))
    raw_h = -iso.score_samples(_x(F_train[human_mask]))
    center = float(np.quantile(raw_h, 1 - anomaly_fpr))
    scale = float(max(1e-3, np.std(raw_h) * 0.1))
    return FraudModel(gbm, iso, center, scale)


def evaluate(model: FraudModel, F: pd.DataFrame, families: pd.Series, policy=POINTS_POLICY) -> dict:
    s = model.score(F)
    fam = families.to_numpy()
    is_fraud = ~pd.Series(fam).str.startswith("human").to_numpy()
    flagged = s["flagged"].to_numpy()
    points = np.minimum(F["points_raw"].to_numpy(), policy.daily_point_cap_per_user)
    out = {
        "roc_auc": float(roc_auc_score(is_fraud, s["score"])),
        "pr_auc": float(average_precision_score(is_fraud, s["score"])),
        "roc_auc_gbm_only": float(roc_auc_score(is_fraud, s["p_gbm"])),
        "roc_auc_anomaly_only": float(roc_auc_score(is_fraud, s["p_anomaly"])),
        "honest_user_days_flagged": float(flagged[~is_fraud].mean()),
        "fraud_user_days_caught": float(flagged[is_fraud].mean()),
        "fraud_points_blocked": float(points[is_fraud & flagged].sum() / max(1, points[is_fraud].sum())),
        "honest_points_withheld": float(points[~is_fraud & flagged].sum() / max(1, points[~is_fraud].sum())),
        "per_family_flag_rate": {f: float(flagged[fam == f].mean()) for f in sorted(set(fam))},
        "per_family_flag_rate_gbm_only": {
            f: float((s["p_gbm"].to_numpy()[fam == f] >= model.threshold).mean()) for f in sorted(set(fam))},
        "per_family_flag_rate_anomaly_only": {
            f: float((s["p_anomaly"].to_numpy()[fam == f] >= model.threshold).mean()) for f in sorted(set(fam))},
    }
    # Of all money a sponsor would pay without any filter, how much went to fraud?
    paid_unfiltered = points.sum()
    out["share_of_unfiltered_payout_to_fraud"] = float(points[is_fraud].sum() / max(1, paid_unfiltered))
    out["share_of_filtered_payout_to_fraud"] = float(
        points[is_fraud & ~flagged].sum() / max(1, points[~flagged].sum()))
    return out


def train_and_evaluate(F: pd.DataFrame, families: pd.Series, user_ids: pd.Series) -> tuple[FraudModel, dict]:
    """User-level split; the held-out attack family never appears in training."""
    split = GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=RANDOM_SEED)
    tr, te = next(split.split(F, groups=user_ids))
    fam_tr = families.iloc[tr]
    keep = (fam_tr != HELD_OUT_FAMILY).to_numpy()
    F_tr = F.iloc[tr][keep]
    y_tr = (~fam_tr[keep].str.startswith("human")).to_numpy().astype(int)
    model = fit_fraud_model(F_tr, y_tr, human_mask=(y_tr == 0))
    test_fam = families.iloc[te]
    metrics = {
        "train_user_days": int(len(F_tr)),
        "test_user_days": int(len(te)),
        "held_out_family": HELD_OUT_FAMILY,
        "test_all_families": evaluate(model, F.iloc[te], test_fam),
    }
    seen = (test_fam != HELD_OUT_FAMILY).to_numpy()
    metrics["test_seen_families_only"] = evaluate(model, F.iloc[te][seen], test_fam[seen])

    # Review-and-retrain loop: in the TRAINING users, reviewers confirm only the held-out-family
    # user-days that the filter flagged (the rest stay unknown and are left out). Retrain on
    # those labels, then measure on the untouched test users.
    F_tr_all, fam_tr_all = F.iloc[tr], families.iloc[tr]
    s_tr = model.score(F_tr_all)
    is_new = (fam_tr_all == HELD_OUT_FAMILY).to_numpy()
    confirmed = is_new & s_tr["flagged"].to_numpy()
    use = ~is_new | confirmed
    y2 = (~fam_tr_all[use].str.startswith("human")).to_numpy().astype(int)
    model2 = fit_fraud_model(F_tr_all[use], y2, human_mask=(y2 == 0))
    metrics["after_one_review_cycle"] = {
        "confirmed_labels_used": int(confirmed.sum()),
        **evaluate(model2, F.iloc[te], test_fam),
    }
    return model2, metrics


def export_onnx(model: FraudModel, directory: Path = WEB_MODELS_DIR) -> dict:
    """Two ONNX graphs for the browser demo (production scoring runs server-side)."""
    from onnxmltools import convert_lightgbm
    from onnxmltools.convert.common.data_types import FloatTensorType
    from skl2onnx import convert_sklearn
    from skl2onnx.common.data_types import FloatTensorType as SkFloat

    directory.mkdir(parents=True, exist_ok=True)
    n = len(FEATURES)
    gbm_onx = convert_lightgbm(model.gbm.booster_, initial_types=[("features", FloatTensorType([None, n]))],
                               zipmap=False, target_opset=15)
    (directory / "fraud_gbm.onnx").write_bytes(gbm_onx.SerializeToString())
    iso_onx = convert_sklearn(model.iso, initial_types=[("features", SkFloat([None, n]))],
                              target_opset={"": 15, "ai.onnx.ml": 3})
    (directory / "fraud_iso.onnx").write_bytes(iso_onx.SerializeToString())
    meta = {"features": FEATURES, "iso_center": model.iso_center, "iso_scale": model.iso_scale,
            "threshold": model.threshold,
            "note": "p_anomaly = sigmoid((-score_samples - iso_center) / iso_scale); "
                    "the ONNX IsolationForest outputs 'scores' = decision_function = "
                    "score_samples - offset_, so -score_samples = -(scores + offset_).",
            "iso_offset": float(model.iso.offset_)}
    (directory / "fraud_meta.json").write_text(json.dumps(meta, indent=1))
    return meta
