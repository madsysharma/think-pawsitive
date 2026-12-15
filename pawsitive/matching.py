"""Model D: Sponsor Match, a donor-to-pet recommender that learns from a few swipes.

Each donor gets a tiny online logistic-regression model over one-hot pet attributes. It
updates after every "Sponsor" / "Skip" in the browser (no server, no personal data stored).
Recommendations rank pets by ``p(like) * (0.6 + 0.4 * need/100)``, so among pets a donor
likes, the ones who need money most come first. 15% of cards are random to keep exploring.

The browser version lives in ``web/js/match.js``. ``evaluate_by_simulation`` compares the
policy with two baselines on simulated donors with hidden preferences (synthetic: there is
no public donor-behaviour data), reporting how often donors like what they are shown and how
much need-weighted value their final top-5 carries.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import RANDOM_SEED


def pet_vector(pet: dict) -> np.ndarray:
    age = float(pet.get("Age", 12))
    age_grp = 0 if age < 6 else 1 if age < 24 else 2 if age < 84 else 3
    v = [1.0]  # bias
    v += [1.0 if pet.get("Type", 1) == 1 else 0.0, 1.0 if pet.get("Type", 1) == 2 else 0.0]
    v += [1.0 if age_grp == k else 0.0 for k in range(4)]
    v += [1.0 if int(pet.get("MaturitySize", 2)) == k else 0.0 for k in (1, 2, 3, 4)]
    v += [1.0 if int(pet.get("FurLength", 1)) == k else 0.0 for k in (1, 2, 3)]
    v += [1.0 if int(pet.get("Gender", 1)) == k else 0.0 for k in (1, 2, 3)]
    v += [1.0 if int(pet.get("Color1", 1)) == k else 0.0 for k in range(1, 8)]
    tier = pet.get("risk_tier", "medium")
    v += [1.0 if tier == t else 0.0 for t in ("low", "medium", "high")]
    return np.asarray(v, dtype=float)


N_DIM = 1 + 2 + 4 + 4 + 3 + 3 + 7 + 3


class OnlineMatcher:
    def __init__(self, lr: float = 0.5, l2: float = 0.01, explore: float = 0.15, seed: int = 0):
        self.w = np.zeros(N_DIM)
        self.lr, self.l2, self.explore = lr, l2, explore
        self.rng = np.random.default_rng(seed)

    def p_like(self, X: np.ndarray) -> np.ndarray:
        return 1.0 / (1.0 + np.exp(-(X @ self.w)))

    def update(self, x: np.ndarray, liked: bool) -> None:
        p = 1.0 / (1.0 + np.exp(-(x @ self.w)))
        self.w += self.lr * ((1.0 if liked else 0.0) - p) * x - self.lr * self.l2 * self.w

    def next_card(self, X: np.ndarray, seen: set[int]) -> int:
        unseen = [i for i in range(len(X)) if i not in seen]
        if self.rng.random() < self.explore:
            return int(self.rng.choice(unseen))
        p = self.p_like(X[unseen])
        return int(unseen[int(np.argmax(p))])

    def rank(self, X: np.ndarray, need: np.ndarray) -> np.ndarray:
        return np.argsort(-(self.p_like(X) * (0.6 + 0.4 * need / 100.0)))


def evaluate_by_simulation(pets: list[dict], n_donors: int = 400, n_swipes: int = 12,
                           seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Policies: 'pawsitive' (online LR + exploration + need weighting), 'random', 'need_only'."""
    rng = np.random.default_rng(seed)
    X = np.vstack([pet_vector(p) for p in pets])
    need = np.asarray([float(p.get("need_score", 50)) for p in pets])
    rows = []
    for d in range(n_donors):
        theta = rng.normal(0, 1.2, N_DIM)
        theta[0] = -0.8  # most pets are not a match for a given donor
        true_p = 1 / (1 + np.exp(-(X @ theta)))
        for policy in ("pawsitive", "random", "need_only"):
            m = OnlineMatcher(seed=d)
            seen: set[int] = set()
            likes = 0
            for _ in range(n_swipes):
                if policy == "pawsitive":
                    i = m.next_card(X, seen)
                elif policy == "random":
                    i = int(rng.choice([k for k in range(len(X)) if k not in seen]))
                else:
                    i = int(max((k for k in range(len(X)) if k not in seen), key=lambda k: need[k]))
                liked = rng.random() < true_p[i]
                likes += liked
                m.update(X[i], liked)
                seen.add(i)
            remaining = np.asarray([k for k in range(len(X)) if k not in seen])
            if policy == "pawsitive":
                order = remaining[m.rank(X[remaining], need[remaining])]
            elif policy == "random":
                order = rng.permutation(remaining)
            else:
                order = remaining[np.argsort(-need[remaining])]
            top = order[:5]
            rows.append({"donor": d, "policy": policy, "like_rate_during_swipes": likes / n_swipes,
                         "top5_true_like_prob": float(true_p[top].mean()),
                         "top5_need_weighted_value": float((true_p[top] * need[top]).mean())})
    return pd.DataFrame(rows)
