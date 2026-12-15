"""Data loading.

Search order for the PetFinder.my listing table (columns as in the PetFinder.my data dictionary,
including ``AdoptionSpeed``):

1. the path in the ``PAWSITIVE_DATA`` environment variable;
2. any ``train.csv`` under ``/kaggle/input`` that has an ``AdoptionSpeed`` column (this is how the
   Kaggle notebook picks up the competition's starter dataset);
3. ``data/train.csv`` or ``data/train/train.csv`` in this repository (``scripts/get_data.sh``
   downloads it with the Kaggle CLI);
4. a clearly labelled SYNTHETIC fallback, so tests and CI run offline. Metrics computed on the
   synthetic fallback are meaningless and the loader says so loudly.
"""

from __future__ import annotations

import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from .config import DATA_DIR, RANDOM_SEED

STATE_NAMES = {
    41336: "Johor", 41325: "Kedah", 41367: "Kelantan", 41401: "Kuala Lumpur",
    41415: "Labuan", 41324: "Melaka", 41332: "Negeri Sembilan", 41335: "Pahang",
    41330: "Perak", 41380: "Perlis", 41327: "Pulau Pinang", 41345: "Sabah",
    41342: "Sarawak", 41326: "Selangor", 41361: "Terengganu",
}
GENDER_NAMES = {1: "Male", 2: "Female", 3: "Mixed group"}
YES_NO_UNSURE = {1: "Yes", 2: "No", 3: "Not sure"}
HEALTH_NAMES = {1: "Healthy", 2: "Minor injury", 3: "Serious injury"}
SIZE_NAMES = {1: "Small", 2: "Medium", 3: "Large", 4: "Extra large", 0: "Not specified"}
FUR_NAMES = {1: "Short", 2: "Medium", 3: "Long", 0: "Not specified"}


def _candidate_paths() -> list[Path]:
    paths: list[Path] = []
    env = os.environ.get("PAWSITIVE_DATA")
    if env:
        paths.append(Path(env))
    kaggle_input = Path("/kaggle/input")
    if kaggle_input.exists():
        paths.extend(sorted(kaggle_input.rglob("train.csv")))
    paths += [DATA_DIR / "train.csv", DATA_DIR / "train" / "train.csv"]
    return paths


def find_listing_table() -> Path | None:
    for path in _candidate_paths():
        if path.is_file():
            try:
                cols = pd.read_csv(path, nrows=1).columns
            except Exception:  # pragma: no cover - unreadable file
                continue
            if "AdoptionSpeed" in cols and "Description" in cols:
                return path
    return None


def load_listings(allow_synthetic: bool = True, n_synthetic: int = 3000) -> tuple[pd.DataFrame, str]:
    """Return (dataframe, source description)."""
    path = find_listing_table()
    if path is not None:
        df = pd.read_csv(path)
        return add_rescuer_listings(df), f"real:{path}"
    if not allow_synthetic:
        raise FileNotFoundError(
            "No PetFinder.my listing table found. Run scripts/get_data.sh or set PAWSITIVE_DATA."
        )
    warnings.warn(
        "Real PetFinder.my data not found: using SYNTHETIC listings. Metrics are NOT meaningful.",
        stacklevel=2,
    )
    return add_rescuer_listings(make_synthetic_listings(n_synthetic)), "synthetic"


def add_rescuer_listings(df: pd.DataFrame) -> pd.DataFrame:
    """How many listings the same rescuer has on the platform. The product asks rescuers for
    this number (or reads it from their PetFinder.my account when integrated)."""
    df = df.copy()
    if "RescuerID" not in df.columns:
        df["RescuerID"] = np.arange(len(df)).astype(str)
    if "RescuerListings" not in df.columns:
        df["RescuerListings"] = df.groupby("RescuerID")["RescuerID"].transform("size")
    return df


def load_breed_names() -> dict[int, str]:
    path = DATA_DIR / "breed_labels.csv"
    if not path.exists():
        return {307: "Mixed Breed", 266: "Domestic Short Hair", 265: "Domestic Medium Hair",
                264: "Domestic Long Hair"}
    df = pd.read_csv(path)
    return {int(r.BreedID): str(r.BreedName) for r in df.itertuples()}


def load_color_names() -> dict[int, str]:
    path = DATA_DIR / "color_labels.csv"
    if not path.exists():
        return {1: "Black", 2: "Brown", 3: "Golden", 4: "Yellow", 5: "Cream", 6: "Gray", 7: "White"}
    df = pd.read_csv(path)
    return {int(r.ColorID): str(r.ColorName) for r in df.itertuples()}


# --------------------------------------------------------------------------- synthetic fallback
_WORDS_GOOD = ["playful", "friendly", "vaccinated", "dewormed", "healthy", "cute", "active",
               "toilet", "trained", "loving", "gentle", "adopt", "home", "kids"]
_WORDS_BAD = ["urgent", "sick", "injured", "found", "street", "abandoned", "shy", "old"]


def make_synthetic_listings(n: int = 3000, seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Plausible-looking fake listings with a learnable signal. For tests and offline CI ONLY."""
    rng = np.random.default_rng(seed)
    is_cat = rng.random(n) < 0.45
    age = np.where(rng.random(n) < 0.6, rng.integers(1, 6, n), rng.integers(6, 120, n))
    photo = rng.poisson(3.5, n).clip(0, 30)
    fee = np.where(rng.random(n) < 0.85, 0, rng.integers(50, 500, n))
    vacc = rng.choice([1, 2, 3], n, p=[0.4, 0.45, 0.15])
    descs, names = [], []
    for i in range(n):
        k = int(rng.integers(5, 60))
        pool = _WORDS_GOOD if rng.random() < 0.7 else _WORDS_BAD
        descs.append(" ".join(rng.choice(pool, k)))
        names.append("" if rng.random() < 0.1 else f"Pet{i % 97}")
    score = (0.03 * age - 0.25 * photo + 0.002 * fee + 0.4 * (vacc == 2)
             + rng.normal(0, 1.0, n) + np.array([0.6 if "urgent" in d else 0 for d in descs]))
    speed = np.digitize(score, np.quantile(score, [0.03, 0.24, 0.5, 0.72]))
    return pd.DataFrame({
        "Type": np.where(is_cat, 2, 1), "Name": names, "Age": age,
        "Breed1": np.where(is_cat, 266, 307), "Breed2": 0,
        "Gender": rng.choice([1, 2, 3], n), "Color1": rng.integers(1, 8, n),
        "Color2": rng.integers(0, 8, n), "Color3": 0,
        "MaturitySize": rng.choice([1, 2, 3], n), "FurLength": rng.choice([1, 2, 3], n),
        "Vaccinated": vacc, "Dewormed": rng.choice([1, 2, 3], n),
        "Sterilized": rng.choice([1, 2, 3], n), "Health": rng.choice([1, 2], n, p=[0.95, 0.05]),
        "Quantity": rng.choice([1, 1, 1, 2, 3], n), "Fee": fee,
        "State": rng.choice([41326, 41401, 41327], n), "RescuerID": rng.integers(0, n // 3, n).astype(str),
        "VideoAmt": (rng.random(n) < 0.05).astype(int), "Description": descs,
        "PetID": [f"syn{i:05d}" for i in range(n)], "PhotoAmt": photo, "AdoptionSpeed": speed,
    })
