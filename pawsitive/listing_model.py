"""Model A: how long will this pet wait for a home?

A LightGBM multiclass model predicts the PetFinder.my ``AdoptionSpeed`` class (0-4) from the
listing's structured fields and its description text. The product uses two derived quantities:

* ``p_long_stay``: probability the pet is NOT adopted within 100 days (class 4);
* ``expected_days``: probability-weighted length of stay (see ``config.ADOPTION_CLASS_DAYS``).

Validation is grouped by ``RescuerID`` (GroupKFold), because one rescuer's listings share
writing style and photo habits; a random split leaks that and overstates accuracy. The
vocabulary and breed statistics are re-fitted inside every fold for the same reason.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy import optimize
from scipy import sparse
from sklearn.metrics import (accuracy_score, brier_score_loss, cohen_kappa_score, log_loss,
                             roc_auc_score)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, KFold

from .config import ADOPTION_CLASS_DAYS, MODELS_DIR, RANDOM_SEED, WEB_MODELS_DIR
from .features import TAB_FEATURES, FeatureSpec

LGB_PARAMS = dict(
    objective="multiclass",
    num_class=5,
    learning_rate=0.05,
    num_leaves=24,
    min_child_samples=40,
    colsample_bytree=0.4,
    subsample=0.8,
    subsample_freq=1,
    reg_lambda=2.0,
    max_bin=63,
    n_jobs=2,
    verbose=-1,
    random_state=RANDOM_SEED,
)


# ----------------------------------------------------------------------------- metrics
def qwk(y_true, y_pred) -> float:
    return float(cohen_kappa_score(y_true, y_pred, weights="quadratic"))


def expected_class(probs: np.ndarray) -> np.ndarray:
    return probs @ np.arange(probs.shape[1])


def expected_days(probs: np.ndarray) -> np.ndarray:
    return probs @ np.asarray(ADOPTION_CLASS_DAYS)


class ThresholdRounder:
    """Turns the expected class into a hard 0-4 label with thresholds tuned for QWK."""

    def __init__(self, thresholds=(0.5, 1.5, 2.5, 3.5)):
        self.thresholds = np.sort(np.asarray(thresholds, dtype=float))

    def predict(self, scores: np.ndarray) -> np.ndarray:
        return np.digitize(scores, self.thresholds)

    def fit(self, scores: np.ndarray, y: np.ndarray) -> "ThresholdRounder":
        def loss(t):
            return -qwk(y, np.digitize(scores, np.sort(t)))

        res = optimize.minimize(loss, self.thresholds, method="Nelder-Mead",
                                options={"xatol": 1e-3, "maxiter": 400})
        self.thresholds = np.sort(res.x)
        return self


def expected_calibration_error(y_true: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    ece = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            ece += m.mean() * abs(p[m].mean() - y_true[m].mean())
    return float(ece)


def summarise(y: np.ndarray, probs: np.ndarray, rounder_scores: np.ndarray | None = None) -> dict:
    y = np.asarray(y).astype(int)
    long_true = (y == 4).astype(int)
    fast_true = (y <= 1).astype(int)
    p_long = probs[:, 4]
    out = {
        "multi_logloss": float(log_loss(y, probs, labels=[0, 1, 2, 3, 4])),
        "accuracy_argmax": float(accuracy_score(y, probs.argmax(1))),
        "long_stay_auc": float(roc_auc_score(long_true, p_long)),
        "long_stay_brier": float(brier_score_loss(long_true, p_long)),
        "long_stay_ece": expected_calibration_error(long_true, p_long),
        "fast_adoption_auc": float(roc_auc_score(fast_true, probs[:, 0] + probs[:, 1])),
        "expected_days_spearman": float(pd.Series(expected_days(probs)).corr(
            pd.Series(np.asarray(ADOPTION_CLASS_DAYS)[y]), method="spearman")),
    }
    if rounder_scores is not None:
        out["qwk"] = qwk(y, rounder_scores)
    return out


# ----------------------------------------------------------------------------- training
@dataclass
class CVResult:
    oof: np.ndarray
    best_iters: list[int]
    fold_metrics: list[dict]
    summary: dict
    seconds: float
    importances: pd.Series = field(default_factory=pd.Series)


def _matrix(spec: FeatureSpec, df: pd.DataFrame, use_text: bool,
            tab_drop: tuple = ()) -> sparse.csr_matrix:
    X = spec.transform(df)
    if not use_text:
        X = X[:, : len(TAB_FEATURES)]
    if tab_drop:
        X = X.copy()
        for name in tab_drop:  # neutralise a feature (ablation) without changing the layout
            X[:, TAB_FEATURES.index(name)] = 0.0
    return sparse.csr_matrix(X)


def _fit_booster(X_tr, y_tr, X_es, y_es, max_rounds: int = 2000):
    model = lgb.LGBMClassifier(n_estimators=max_rounds, **LGB_PARAMS)
    model.fit(X_tr, y_tr, eval_X=(X_es,), eval_y=(y_es,), eval_metric="multi_logloss",
              callbacks=[lgb.early_stopping(100, verbose=False)])
    return model


def cross_validate(df: pd.DataFrame, use_text: bool = True, grouped: bool = True,
                   n_splits: int = 5, max_vocab: int = 300, min_rescuers: int = 30,
                   tab_drop: tuple = (), verbose: bool = True) -> CVResult:
    """Out-of-fold predictions. Early stopping uses a slice of each TRAINING fold, never the
    validation fold, so the reported metrics are not tuned on the data they are measured on."""
    t0 = time.time()
    y = df["AdoptionSpeed"].astype(int).to_numpy()
    groups = df["RescuerID"].astype(str).to_numpy()
    splitter = (GroupKFold(n_splits=n_splits) if grouped
                else KFold(n_splits=n_splits, shuffle=True, random_state=RANDOM_SEED))
    split_iter = splitter.split(df, y, groups) if grouped else splitter.split(df, y)
    oof = np.zeros((len(df), 5))
    best_iters, fold_metrics = [], []
    gain = None
    names = None
    for fold, (tr, va) in enumerate(split_iter):
        df_tr, df_va = df.iloc[tr], df.iloc[va]
        # inner split for early stopping (grouped when the outer split is grouped)
        inner = (GroupShuffleSplit(n_splits=1, test_size=0.1, random_state=RANDOM_SEED + fold)
                 .split(df_tr, groups=groups[tr]) if grouped else
                 KFold(n_splits=10, shuffle=True, random_state=RANDOM_SEED + fold).split(df_tr))
        fit_idx, es_idx = next(inner)
        spec = FeatureSpec.fit(df_tr.iloc[fit_idx], max_vocab=max_vocab, min_rescuers=min_rescuers)
        X_fit = _matrix(spec, df_tr.iloc[fit_idx], use_text, tab_drop)
        X_es = _matrix(spec, df_tr.iloc[es_idx], use_text, tab_drop)
        X_va = _matrix(spec, df_va, use_text, tab_drop)
        model = _fit_booster(X_fit, y[tr][fit_idx], X_es, y[tr][es_idx])
        oof[va] = model.predict_proba(X_va)
        best_iters.append(int(model.best_iteration_ or model.n_estimators))
        names = TAB_FEATURES + ([f"w_{w}" for w in spec.vocab] if use_text else [])
        g = pd.Series(model.booster_.feature_importance("gain"), index=names)
        # vocabularies differ between folds; aggregate by name
        gain = g if gain is None else gain.add(g, fill_value=0)
        m = summarise(y[va], oof[va])
        m["best_iter"] = best_iters[-1]
        fold_metrics.append(m)
        if verbose:
            print(f"  fold {fold}: logloss={m['multi_logloss']:.4f} "
                  f"longAUC={m['long_stay_auc']:.4f} iters={best_iters[-1]}", flush=True)

    # QWK with thresholds fitted on the OTHER folds' out-of-fold scores (no tuning on the
    # data being scored).
    scores = expected_class(oof)
    hard = np.zeros(len(df), dtype=int)
    split_iter = splitter.split(df, y, groups) if grouped else splitter.split(df, y)
    for tr, va in split_iter:
        rounder = ThresholdRounder().fit(scores[tr], y[tr])
        hard[va] = rounder.predict(scores[va])
    summary = summarise(y, oof, hard)
    summary["prior_logloss"] = float(log_loss(y, np.tile(np.bincount(y, minlength=5) / len(y),
                                                         (len(y), 1))))
    summary["mean_best_iter"] = float(np.mean(best_iters))
    imp = (gain / gain.sum()).sort_values(ascending=False) if gain is not None else pd.Series()
    return CVResult(oof, best_iters, fold_metrics, summary, time.time() - t0, imp)


@dataclass
class ListingModel:
    spec: FeatureSpec
    booster: lgb.Booster
    rounder: ThresholdRounder

    def predict_proba(self, listings) -> np.ndarray:
        if isinstance(listings, dict):
            listings = [listings]
        X = self.spec.transform(listings)
        return np.asarray(self.booster.predict(X), dtype=np.float64).reshape(-1, 5)

    def predict_class(self, listings) -> np.ndarray:
        return self.rounder.predict(expected_class(self.predict_proba(listings)))

    # --------------------------------------------------------------------- persistence
    def save(self, directory: Path = MODELS_DIR) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        self.spec.save(directory / "feature_spec.json")
        self.booster.save_model(str(directory / "listing_model.txt"))
        (directory / "listing_thresholds.json").write_text(
            json.dumps({"thresholds": self.rounder.thresholds.tolist()}))

    @classmethod
    def load(cls, directory: Path = MODELS_DIR) -> "ListingModel":
        spec = FeatureSpec.load(directory / "feature_spec.json")
        booster = lgb.Booster(model_file=str(directory / "listing_model.txt"))
        th = json.loads((directory / "listing_thresholds.json").read_text())["thresholds"]
        return cls(spec, booster, ThresholdRounder(th))


def train_final(df: pd.DataFrame, n_rounds: int, oof_scores: np.ndarray | None = None,
                max_vocab: int = 300, min_rescuers: int = 30) -> ListingModel:
    y = df["AdoptionSpeed"].astype(int).to_numpy()
    spec = FeatureSpec.fit(df, max_vocab=max_vocab, min_rescuers=min_rescuers)
    X = sparse.csr_matrix(spec.transform(df))
    model = lgb.LGBMClassifier(n_estimators=int(n_rounds), **LGB_PARAMS)
    model.fit(X, y)
    rounder = ThresholdRounder()
    if oof_scores is not None:
        rounder.fit(oof_scores, y)
    return ListingModel(spec, model.booster_, rounder)


# ----------------------------------------------------------------------------- ONNX export
def export_onnx(lm: ListingModel, path: Path = WEB_MODELS_DIR / "listing_model.onnx") -> Path:
    """Convert the booster to ONNX (input ``features`` float[N, F] -> ``probabilities`` [N, 5])."""
    from onnxmltools import convert_lightgbm
    from onnxmltools.convert.common.data_types import FloatTensorType

    onx = convert_lightgbm(lm.booster,
                           initial_types=[("features", FloatTensorType([None, lm.spec.n_features]))],
                           zipmap=False, target_opset=15)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(onx.SerializeToString())
    return path
