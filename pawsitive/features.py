"""Feature engineering shared by training, the Python API and the browser.

The browser re-implements exactly this logic in ``web/js/features.js``. A parity test
(``tests/test_parity.py``) feeds the same listings through both and checks the outputs match,
so the model sees identical inputs no matter where it runs.

Design rules that keep Python and JavaScript in lock-step:
* text is tokenised with one ASCII regex ``[a-z0-9]{2,}`` after lower-casing;
* lengths are counted in Unicode code points;
* every feature is a plain float; no category encoders that need a fitted library object;
* the only fitted state (breed frequencies, TF-IDF vocabulary and IDF weights) is stored in a
  JSON "feature spec" that both sides load.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping

import numpy as np
import pandas as pd

TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
GENERIC_NAME_RE = re.compile(
    r"(no\s*name|unnamed|not\s*named|puppy|puppies|pup|kitten|kittens|kitty|kitties|"
    r"dog|dogs|cat|cats|baby|babies|anak|\d)"
)

MIXED_BREED_ID = 307  # "Mixed Breed" in breed_labels.csv

# Input fields a listing must provide (same names as the PetFinder.my data dictionary).
LISTING_FIELDS = [
    "Type", "Name", "Age", "Breed1", "Breed2", "Gender", "Color1", "Color2", "Color3",
    "MaturitySize", "FurLength", "Vaccinated", "Dewormed", "Sterilized", "Health",
    "Quantity", "Fee", "State", "VideoAmt", "PhotoAmt", "Description", "RescuerListings",
]

NUMERIC_DEFAULTS = {
    "Type": 1, "Age": 3, "Breed1": MIXED_BREED_ID, "Breed2": 0, "Gender": 1, "Color1": 1,
    "Color2": 0, "Color3": 0, "MaturitySize": 2, "FurLength": 1, "Vaccinated": 3,
    "Dewormed": 3, "Sterilized": 3, "Health": 1, "Quantity": 1, "Fee": 0, "State": 41326,
    "VideoAmt": 0, "PhotoAmt": 0, "RescuerListings": 1,
}

TAB_FEATURES = [
    "is_cat", "age_months", "breed1_id", "breed2_id", "breed1_freq", "breed2_freq",
    "is_mixed", "is_pure", "gender", "color1", "color2", "color3", "n_colors",
    "maturity_size", "fur_length", "vaccinated", "dewormed", "sterilized", "health",
    "quantity", "fee", "fee_per_pet", "is_free", "state", "video_amt", "photo_amt",
    "has_name", "name_len", "name_generic", "desc_chars", "desc_words",
    "desc_nonascii_ratio", "desc_upper_ratio", "desc_exclaims", "rescuer_listings",
]


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall((text or "").lower())


def _num(listing: Mapping, key: str) -> float:
    value = listing.get(key, NUMERIC_DEFAULTS.get(key, 0))
    try:
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return float(NUMERIC_DEFAULTS.get(key, 0))
        return float(value)
    except (TypeError, ValueError):
        return float(NUMERIC_DEFAULTS.get(key, 0))


def _text(listing: Mapping, key: str) -> str:
    value = listing.get(key, "")
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return str(value)


@dataclass
class FeatureSpec:
    """Fitted state needed to turn a raw listing into a feature vector."""

    breed_freq: dict[str, float]
    vocab: list[str]
    idf: list[float]
    version: int = 1

    @property
    def n_features(self) -> int:
        return len(TAB_FEATURES) + len(self.vocab)

    @property
    def feature_names(self) -> list[str]:
        return TAB_FEATURES + [f"w_{w}" for w in self.vocab]

    # ------------------------------------------------------------------ fitting
    @classmethod
    def fit(cls, df: pd.DataFrame, max_vocab: int = 300, min_df: int = 5,
            min_rescuers: int = 30) -> "FeatureSpec":
        """Fit breed frequencies and the description vocabulary.

        ``min_rescuers``: a word is kept only if at least this many DIFFERENT rescuers use it.
        Without this filter the vocabulary memorises individual rescuers' writing style, which
        looks predictive under a random split but does not generalise to new rescuers.
        """
        n = len(df)
        b1 = df["Breed1"].fillna(0).astype(int)
        b2 = df["Breed2"].fillna(0).astype(int)
        counts = pd.concat([b1, b2[b2 > 0]]).value_counts()
        breed_freq = {str(int(k)): round(float(v) / n, 6) for k, v in counts.items() if k > 0}

        docs = [set(tokenize(t)) for t in df["Description"].fillna("").astype(str)]
        rescuers = (df["RescuerID"].astype(str).tolist() if "RescuerID" in df.columns
                    else [str(i) for i in range(n)])
        df_counts: dict[str, int] = {}
        rescuer_sets: dict[str, set] = {}
        for toks, rid in zip(docs, rescuers):
            for tok in toks:
                df_counts[tok] = df_counts.get(tok, 0) + 1
                rescuer_sets.setdefault(tok, set()).add(rid)
        eligible = [(w, c) for w, c in df_counts.items()
                    if c >= min_df and len(rescuer_sets[w]) >= min_rescuers]
        # Most frequent first; ties broken alphabetically so the vocabulary is deterministic.
        eligible.sort(key=lambda wc: (-wc[1], wc[0]))
        vocab = sorted(w for w, _ in eligible[:max_vocab])
        idf = [round(math.log((1 + n) / (1 + df_counts[w])) + 1.0, 6) for w in vocab]
        return cls(breed_freq=breed_freq, vocab=vocab, idf=idf)

    # ------------------------------------------------------------- persistence
    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "tab_features": TAB_FEATURES,
            "breed_freq": self.breed_freq,
            "vocab": self.vocab,
            "idf": self.idf,
            "token_regex": TOKEN_RE.pattern,
        }

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), separators=(",", ":")))

    @classmethod
    def load(cls, path: str | Path) -> "FeatureSpec":
        d = json.loads(Path(path).read_text())
        return cls(breed_freq=d["breed_freq"], vocab=d["vocab"], idf=d["idf"],
                   version=d.get("version", 1))

    # -------------------------------------------------------------- transforms
    def tabular(self, listing: Mapping) -> list[float]:
        b1 = int(_num(listing, "Breed1"))
        b2 = int(_num(listing, "Breed2"))
        is_mixed = 1.0 if (b1 == MIXED_BREED_ID or (b2 != 0 and b2 != b1)) else 0.0
        colors = [_num(listing, c) for c in ("Color1", "Color2", "Color3")]
        quantity = max(1.0, _num(listing, "Quantity"))
        fee = max(0.0, _num(listing, "Fee"))
        name = _text(listing, "Name").strip()
        name_l = name.lower()
        desc = _text(listing, "Description")
        n_chars = len(desc)
        letters = sum(1 for c in desc if ("a" <= c <= "z") or ("A" <= c <= "Z"))
        uppers = sum(1 for c in desc if "A" <= c <= "Z")
        nonascii = sum(1 for c in desc if ord(c) > 127)
        words = desc.split()
        return [
            1.0 if _num(listing, "Type") == 2 else 0.0,
            _num(listing, "Age"),
            float(b1),
            float(b2),
            float(self.breed_freq.get(str(b1), 0.0)),
            float(self.breed_freq.get(str(b2), 0.0)) if b2 else 0.0,
            is_mixed,
            1.0 if (is_mixed == 0.0 and b1 != MIXED_BREED_ID) else 0.0,
            _num(listing, "Gender"),
            colors[0], colors[1], colors[2],
            float(sum(1 for c in colors if c > 0)),
            _num(listing, "MaturitySize"),
            _num(listing, "FurLength"),
            _num(listing, "Vaccinated"),
            _num(listing, "Dewormed"),
            _num(listing, "Sterilized"),
            _num(listing, "Health"),
            quantity,
            fee,
            fee / quantity,
            1.0 if fee == 0 else 0.0,
            _num(listing, "State"),
            _num(listing, "VideoAmt"),
            _num(listing, "PhotoAmt"),
            1.0 if name else 0.0,
            float(len(name)),
            1.0 if (not name or GENERIC_NAME_RE.search(name_l)) else 0.0,
            float(n_chars),
            float(len(words)),
            (nonascii / n_chars) if n_chars else 0.0,
            (uppers / letters) if letters else 0.0,
            float(desc.count("!")),
            max(1.0, _num(listing, "RescuerListings")),
        ]

    def text_vector(self, text: str) -> np.ndarray:
        index = self._index
        counts: dict[int, int] = {}
        for tok in tokenize(text):
            j = index.get(tok)
            if j is not None:
                counts[j] = counts.get(j, 0) + 1
        vec = np.zeros(len(self.vocab), dtype=np.float32)
        if not counts:
            return vec
        for j, c in counts.items():
            vec[j] = (1.0 + math.log(c)) * self.idf[j]
        norm = math.sqrt(float(np.sum(vec.astype(np.float64) ** 2)))
        if norm > 0:
            vec /= norm
        return vec

    @property
    def _index(self) -> dict[str, int]:
        cached = getattr(self, "_index_cache", None)
        if cached is None:
            cached = {w: i for i, w in enumerate(self.vocab)}
            object.__setattr__(self, "_index_cache", cached)
        return cached

    def transform_one(self, listing: Mapping) -> np.ndarray:
        tab = np.asarray(self.tabular(listing), dtype=np.float32)
        return np.concatenate([tab, self.text_vector(_text(listing, "Description"))])

    def transform(self, listings: Iterable[Mapping] | pd.DataFrame) -> np.ndarray:
        if isinstance(listings, pd.DataFrame):
            listings = listings.to_dict(orient="records")
        rows = [self.transform_one(x) for x in listings]
        if not rows:
            return np.zeros((0, self.n_features), dtype=np.float32)
        return np.vstack(rows).astype(np.float32)


_CATEGORICAL_RULES = [
    ("Gender", (1.0, 2.0, 3.0), 1.0), ("MaturitySize", (0.0, 1.0, 2.0, 3.0, 4.0), 0.0),
    ("FurLength", (0.0, 1.0, 2.0, 3.0), 0.0), ("Vaccinated", (1.0, 2.0, 3.0), 3.0),
    ("Dewormed", (1.0, 2.0, 3.0), 3.0), ("Sterilized", (1.0, 2.0, 3.0), 3.0),
    ("Health", (1.0, 2.0, 3.0), 1.0),
]


def clean_listing(raw: Mapping) -> dict:
    """Validate and normalise an incoming listing (API / browser form) into model inputs."""
    out: dict = {}
    for key in LISTING_FIELDS:
        if key in ("Name", "Description"):
            out[key] = _text(raw, key)[:5000]
        else:
            out[key] = _num(raw, key)
    out["Type"] = 2.0 if out["Type"] == 2 else 1.0
    for key, allowed, fallback in _CATEGORICAL_RULES:
        if out[key] not in allowed:
            out[key] = fallback
    out["Age"] = float(min(max(out["Age"], 0), 300))
    out["Quantity"] = float(min(max(out["Quantity"], 1), 20))
    out["Fee"] = float(min(max(out["Fee"], 0), 5000))
    out["PhotoAmt"] = float(min(max(out["PhotoAmt"], 0), 30))
    out["VideoAmt"] = float(min(max(out["VideoAmt"], 0), 10))
    return out
