"""Paw Points engagement: event simulation and per-user-day features for the abuse filter.

Pawsitive pays shelters for VERIFIED engagement: a sponsor (for example a pet-food brand's
CSR budget) funds a pool, and each verified point a user earns on a pet's card turns into
money for that pet's rescuer. That only works if fake engagement is filtered out, so every
user-day is scored before any points convert into money.

There is no public labelled abuse data for PetFinder.my, so the filter is developed on a
simulator with human and attacker "families". One attacker family (``point_farmer``, which
imitates human timing) is held out of training entirely, to test whether the filter catches
an attack it has never seen. Real deployment re-trains on labelled production data (see
docs/MODEL_CARD.md).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import POINTS_POLICY, RANDOM_SEED

ACTIONS = ["view_pet", "vote_duel", "share_card", "caption_written", "referral_signup"]
MYT_OFFSET_H = 8  # Malaysia time = UTC+8

FAMILIES = {
    # name: (share of users, is_fraud)
    "human_casual": (0.66, 0),
    "human_superfan": (0.13, 0),
    "human_shared_device": (0.06, 0),
    "bot_scripted": (0.05, 1),
    "click_farm": (0.06, 1),
    "point_farmer": (0.04, 1),  # held out of training
}
HELD_OUT_FAMILY = "point_farmer"

FEATURES = [
    "n_events", "n_view", "n_vote", "n_share", "n_caption", "n_referral", "points_raw",
    "share_ratio", "gap_median", "gap_cv", "gap_min", "frac_gaps_lt2", "dwell_mean", "dwell_cv",
    "night_frac", "pet_diversity", "top_pet_share", "accounts_on_device", "accounts_on_ip",
    "account_age_days", "caption_dup_ratio",
]

CAPTION_TEMPLATES = [f"template caption {i}" for i in range(6)]
COMMON_HUMAN_CAPTIONS = ["so cute!", "adopt me please", "look at this face", "sayang", "good boy"]


def _hours_human(rng, n):
    """Session start hours (MYT): lunchtime and evening peaks."""
    peak = rng.choice([12.5, 21.0, 9.0, 2.0], size=n, p=[0.33, 0.48, 0.14, 0.05])  # some night owls
    return np.clip(rng.normal(peak, 1.6), 0, 23.9)


def simulate_events(n_users: int = 6000, n_days: int = 3, n_pets: int = 300,
                    seed: int = RANDOM_SEED) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (events, users). ``ts`` is seconds since the start of day 0 (UTC)."""
    rng = np.random.default_rng(seed)
    names = list(FAMILIES)
    probs = np.array([FAMILIES[f][0] for f in names])
    fam = rng.choice(names, size=n_users, p=probs / probs.sum())
    pet_pop = 1.0 / np.arange(1, n_pets + 1) ** 0.8
    pet_pop /= pet_pop.sum()

    users = pd.DataFrame({"user_id": np.arange(n_users), "family": fam})
    users["is_fraud"] = users["family"].map(lambda f: FAMILIES[f][1])
    users["device_id"] = users["user_id"].astype(str)
    users["ip"] = rng.integers(0, 5000, n_users).astype(str)
    # Honest users include plenty of brand-new sign-ups, so "new account" alone is not
    # treated as suspicious (it would penalise every first-time visitor).
    users["account_age_days"] = np.where(rng.random(n_users) < 0.25, rng.uniform(0, 14, n_users),
                                         rng.exponential(180, n_users))

    # shared family devices: 2-3 accounts per device and IP
    shared = users.index[users.family == "human_shared_device"].to_numpy()
    for i in range(0, len(shared), 3):
        grp = shared[i:i + int(rng.integers(2, 4))]
        users.loc[grp, "device_id"] = f"fam{i}"
        users.loc[grp, "ip"] = f"famip{i}"
    # click farms: groups of ~20 accounts on 3 devices and 1 IP, new accounts
    farm = users.index[users.family == "click_farm"].to_numpy()
    for i in range(0, len(farm), 20):
        grp = farm[i:i + 20]
        users.loc[grp, "device_id"] = [f"farm{i}_{k % 3}" for k in range(len(grp))]
        users.loc[grp, "ip"] = f"farmip{i}"
        users.loc[grp, "account_age_days"] = rng.uniform(0, 10, len(grp))
    bots = users.index[users.family == "bot_scripted"].to_numpy()
    users.loc[bots, "ip"] = [f"dc{k}" for k in rng.integers(0, 15, len(bots))]  # data-centre IPs
    users.loc[bots, "account_age_days"] = rng.uniform(0, 4, len(bots))
    pf = users.index[users.family == "point_farmer"].to_numpy()
    users.loc[pf, "account_age_days"] = rng.uniform(3, 40, len(pf))

    farm_targets = {i: rng.choice(n_pets, 3, replace=False) for i in range(0, len(farm), 20)}
    farm_group = {int(uid): (pos // 20) * 20 for pos, uid in enumerate(farm)}
    rows = []
    for u in users.itertuples():
        for day in range(n_days):
            base = day * 86400.0
            f = u.family
            if f in ("human_casual", "human_shared_device", "human_superfan"):
                superfan = f == "human_superfan"
                if rng.random() < (0.35 if not superfan else 0.1):
                    continue  # inactive today
                n_sess = int(rng.poisson(3.5 if superfan else 1.2)) + 1
                starts = _hours_human(rng, n_sess)
                for h in starts:
                    n_ev = int(rng.poisson(14 if superfan else 6)) + 1
                    gaps = rng.lognormal(np.log(10 if superfan else 22), 1.0, n_ev)
                    t = base + (h - MYT_OFFSET_H) % 24 * 3600 + np.cumsum(gaps)
                    act = rng.choice(ACTIONS, n_ev, p=([0.55, 0.25, 0.10, 0.08, 0.02] if superfan
                                                       else [0.74, 0.16, 0.06, 0.03, 0.01]))
                    pets = rng.choice(n_pets, n_ev, p=pet_pop)
                    dwell = rng.lognormal(np.log(14 if superfan else 20), 0.8, n_ev)
                    for k in range(n_ev):
                        cap = ""
                        if act[k] == "caption_written":  # some honest captions are common phrases
                            cap = (str(rng.choice(COMMON_HUMAN_CAPTIONS)) if rng.random() < 0.2
                                   else f"human caption {u.user_id}-{day}-{k}")
                        rows.append((u.user_id, t[k], act[k], pets[k], dwell[k], cap))
            elif f == "bot_scripted":
                n_ev = int(rng.integers(120, 500))
                start = base + rng.uniform(0, 86400)
                period = rng.uniform(3, 12)
                gaps = period + rng.uniform(-0.4, 0.4, n_ev) * period * rng.uniform(0.05, 0.4)
                t = start + np.cumsum(gaps)
                act = rng.choice(ACTIONS, n_ev, p=[0.15, 0.45, 0.35, 0.0, 0.05])
                pets = rng.choice(n_pets, n_ev)
                dwell = rng.uniform(0.5, 2.5, n_ev)
                rows += [(u.user_id, t[k], act[k], pets[k], dwell[k], "") for k in range(n_ev)]
            elif f == "click_farm":
                if rng.random() < 0.15:
                    continue
                n_ev = int(rng.integers(40, 160))
                h = rng.uniform(9, 18)
                gaps = rng.lognormal(np.log(7), 0.6, n_ev)
                t = base + (h - MYT_OFFSET_H) % 24 * 3600 + np.cumsum(gaps)
                act = rng.choice(ACTIONS, n_ev, p=[0.2, 0.45, 0.35, 0.0, 0.0])
                targets = farm_targets[farm_group[int(u.user_id)]]
                pets = np.where(rng.random(n_ev) < 0.8, rng.choice(targets, n_ev),
                                rng.choice(n_pets, n_ev, p=pet_pop))
                dwell = rng.lognormal(np.log(4), 0.5, n_ev)
                rows += [(u.user_id, t[k], act[k], pets[k], dwell[k], "") for k in range(n_ev)]
            else:  # point_farmer: human-like timing, aims for the daily cap, recycled captions
                if rng.random() < 0.1:
                    continue
                n_sess = int(rng.integers(2, 5))
                for h in _hours_human(rng, n_sess):
                    n_ev = int(rng.integers(10, 25))
                    gaps = rng.lognormal(np.log(14), 0.9, n_ev)
                    t = base + (h - MYT_OFFSET_H) % 24 * 3600 + np.cumsum(gaps)
                    act = rng.choice(ACTIONS, n_ev, p=[0.25, 0.25, 0.25, 0.2, 0.05])
                    pets = rng.choice(n_pets, n_ev, p=pet_pop)
                    dwell = rng.lognormal(np.log(9), 0.7, n_ev)
                    for k in range(n_ev):
                        cap = (str(rng.choice(CAPTION_TEMPLATES))
                               if act[k] == "caption_written" else "")
                        rows.append((u.user_id, t[k], act[k], pets[k], dwell[k], cap))
    events = pd.DataFrame(rows, columns=["user_id", "ts", "action", "pet_id", "dwell_s", "caption"])
    events = events.merge(users[["user_id", "device_id", "ip", "account_age_days"]], on="user_id")
    return events.sort_values(["user_id", "ts"]).reset_index(drop=True), users


def _gap_stats(ts: np.ndarray) -> tuple[float, float, float, float]:
    if len(ts) < 2:
        return 600.0, 1.0, 600.0, 0.0
    gaps = np.diff(np.sort(ts))
    mean = gaps.mean()
    cv = float(gaps.std() / mean) if mean > 0 else 0.0
    return float(np.median(gaps)), cv, float(gaps.min()), float((gaps < 2).mean())


def user_day_features(events: pd.DataFrame, policy=POINTS_POLICY) -> pd.DataFrame:
    """One row per (user_id, day) with the FEATURES columns.

    ``events`` needs: user_id, ts, action, pet_id, dwell_s, caption, device_id, ip,
    account_age_days.
    """
    ev = events.copy()
    ev["day"] = (ev["ts"] // 86400).astype(int)
    ev["points"] = ev["action"].map(policy.points_per_action).fillna(0)
    hour_myt = ((ev["ts"] % 86400) / 3600 + MYT_OFFSET_H) % 24
    ev["night"] = (hour_myt < 6).astype(float)
    # how many distinct accounts used the same device / IP that day
    dev_n = ev.groupby(["day", "device_id"])["user_id"].nunique().rename("accounts_on_device")
    ip_n = ev.groupby(["day", "ip"])["user_id"].nunique().rename("accounts_on_ip")
    ev = ev.join(dev_n, on=["day", "device_id"]).join(ip_n, on=["day", "ip"])
    caps = ev[ev["caption"].astype(str).str.len() > 0]
    cap_users = caps.groupby(["day", "caption"])["user_id"].nunique().rename("cap_users")
    ev = ev.join(cap_users, on=["day", "caption"])
    ev["cap_dup"] = ((ev["cap_users"].fillna(0) >= 2) & (ev["action"] == "caption_written")).astype(float)

    rows = []
    for (uid, day), g in ev.groupby(["user_id", "day"], sort=True):
        n = len(g)
        counts = g["action"].value_counts()
        gm, gcv, gmin, glt2 = _gap_stats(g["ts"].to_numpy())
        dw = g["dwell_s"].to_numpy(dtype=float)
        pets = g["pet_id"].value_counts()
        n_cap = int(counts.get("caption_written", 0))
        rows.append({
            "user_id": uid, "day": day,
            "n_events": n,
            "n_view": int(counts.get("view_pet", 0)),
            "n_vote": int(counts.get("vote_duel", 0)),
            "n_share": int(counts.get("share_card", 0)),
            "n_caption": n_cap,
            "n_referral": int(counts.get("referral_signup", 0)),
            "points_raw": float(g["points"].sum()),
            "share_ratio": float(counts.get("share_card", 0)) / n,
            "gap_median": gm, "gap_cv": gcv, "gap_min": gmin, "frac_gaps_lt2": glt2,
            "dwell_mean": float(dw.mean()),
            "dwell_cv": float(dw.std() / dw.mean()) if dw.mean() > 0 else 0.0,
            "night_frac": float(g["night"].mean()),
            "pet_diversity": float(pets.size) / n,
            "top_pet_share": float(pets.iloc[0]) / n,
            "accounts_on_device": float(g["accounts_on_device"].max()),
            "accounts_on_ip": float(g["accounts_on_ip"].max()),
            "account_age_days": float(g["account_age_days"].iloc[0]),
            "caption_dup_ratio": float(g["cap_dup"].sum()) / n_cap if n_cap else 0.0,
        })
    return pd.DataFrame(rows)
