"""Points ledger and daily settlement (server side, SQLite).

Money flow for Paw Points (see docs/BUSINESS_MODEL.md):

1. Users' engagement events are logged against pets.
2. Once a day, every user-day is scored by the abuse filter. Flagged user-days go to a review
   queue; their points are WITHHELD, not deleted, until a reviewer decides.
3. Verified points (capped per user per day) are valued at ``rm_per_point`` and paid from the
   sponsor's pool. If the pool is smaller than the verified total, all payouts scale down
   pro rata, so a sponsor never owes more than it committed.
4. Each user's paid points are attributed to the pets they engaged with, and so to each pet's
   shelter. The settlement statement lists RM owed per shelter; the sponsor pays shelters
   directly (Pawsitive never holds the money).

IP addresses are never stored: only a salted hash of the /24 network prefix.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import time
from pathlib import Path

import pandas as pd

from .config import POINTS_POLICY
from .engagement import user_day_features
from .fraud_model import FraudModel

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT NOT NULL, ts REAL NOT NULL, action TEXT NOT NULL, pet_id TEXT,
  shelter_id TEXT, dwell_s REAL, caption TEXT, device_id TEXT, ip TEXT,
  account_age_days REAL
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);
CREATE TABLE IF NOT EXISTS settlements (
  day INTEGER, user_id TEXT, points_raw REAL, points_capped REAL, score REAL,
  flagged INTEGER, points_paid REAL, rm_paid REAL, review_status TEXT,
  PRIMARY KEY (day, user_id)
);
CREATE TABLE IF NOT EXISTS payouts (
  day INTEGER, shelter_id TEXT, rm REAL, PRIMARY KEY (day, shelter_id)
);
"""

ALLOWED_ACTIONS = set(POINTS_POLICY.points_per_action)


def hash_network(ip: str, salt: str | None = None) -> str:
    """Salted hash of the /24 (IPv4) or /48 (IPv6) prefix; the raw address is never stored."""
    salt = salt if salt is not None else os.environ.get("PAWSITIVE_IP_SALT", "change-me")
    if ":" in ip:
        prefix = ":".join(ip.split(":")[:3])
    else:
        prefix = ".".join(ip.split(".")[:3])
    return hashlib.sha256((salt + prefix).encode()).hexdigest()[:16]


class Ledger:
    def __init__(self, path: str | Path = ":memory:"):
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.executescript(SCHEMA)

    # ------------------------------------------------------------------ ingest
    def add_events(self, events: list[dict], ip: str = "0.0.0.0") -> int:
        net = hash_network(ip)
        rows = []
        for e in events:
            action = str(e.get("action", ""))
            if action not in ALLOWED_ACTIONS:
                continue
            rows.append((str(e["user_id"]), float(e.get("ts", time.time())), action,
                         str(e.get("pet_id", "")), str(e.get("shelter_id", "")),
                         float(e.get("dwell_s", 0.0)), str(e.get("caption", ""))[:280],
                         str(e.get("device_id", "")), str(e.get("ip", net)),
                         float(e.get("account_age_days", 0.0))))
        self.conn.executemany(
            "INSERT INTO events (user_id, ts, action, pet_id, shelter_id, dwell_s, caption, "
            "device_id, ip, account_age_days) VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
        self.conn.commit()
        return len(rows)

    def events_for_day(self, day: int) -> pd.DataFrame:
        return pd.read_sql_query("SELECT * FROM events WHERE ts >= ? AND ts < ?", self.conn,
                                 params=(day * 86400.0, (day + 1) * 86400.0))

    # ------------------------------------------------------------------ settle
    def settle_day(self, day: int, model: FraudModel, sponsor_pool_rm: float,
                   policy=POINTS_POLICY) -> dict:
        ev = self.events_for_day(day)
        if ev.empty:
            return {"day": day, "users": 0, "shelters": {}, "rm_total": 0.0}
        F = user_day_features(ev, policy)
        scores = model.score(F)
        F = F.join(scores)
        F["points_capped"] = F["points_raw"].clip(upper=policy.daily_point_cap_per_user)
        F["points_paid"] = F["points_capped"].where(~F["flagged"], 0.0)
        verified_rm = float(F["points_paid"].sum() * policy.rm_per_point)
        scale = min(1.0, sponsor_pool_rm / verified_rm) if verified_rm > 0 else 0.0
        F["rm_paid"] = F["points_paid"] * policy.rm_per_point * scale

        # attribute each user's RM to shelters in proportion to the points they earned per pet
        ev = ev.copy()
        ev["points"] = ev["action"].map(policy.points_per_action).fillna(0.0)
        per_user_shelter = ev.groupby(["user_id", "shelter_id"])["points"].sum().reset_index()
        per_user_total = per_user_shelter.groupby("user_id")["points"].transform("sum")
        per_user_shelter["frac"] = per_user_shelter["points"] / per_user_total.where(per_user_total > 0, 1)
        rm_by_user = F.set_index(F["user_id"].astype(str))["rm_paid"]
        per_user_shelter["rm"] = per_user_shelter["frac"] * per_user_shelter["user_id"].astype(str).map(rm_by_user).fillna(0.0)
        shelters = per_user_shelter.groupby("shelter_id")["rm"].sum().round(2)

        with self.conn:
            self.conn.execute("DELETE FROM settlements WHERE day = ?", (day,))
            self.conn.execute("DELETE FROM payouts WHERE day = ?", (day,))
            self.conn.executemany(
                "INSERT INTO settlements VALUES (?,?,?,?,?,?,?,?,?)",
                [(day, str(r.user_id), float(r.points_raw), float(r.points_capped), float(r.score),
                  int(r.flagged), float(r.points_paid), float(r.rm_paid),
                  "pending_review" if r.flagged else "auto_approved") for r in F.itertuples()])
            self.conn.executemany("INSERT INTO payouts VALUES (?,?,?)",
                                  [(day, str(k), float(v)) for k, v in shelters.items() if k and v > 0])
        return {
            "day": day,
            "users": int(len(F)),
            "flagged_users": int(F["flagged"].sum()),
            "points_raw": float(F["points_raw"].sum()),
            "points_verified": float(F["points_paid"].sum()),
            "points_withheld": float(F.loc[F["flagged"], "points_capped"].sum()),
            "pool_scale": round(scale, 4),
            "rm_total": round(float(F["rm_paid"].sum()), 2),
            "shelters": {str(k): float(v) for k, v in shelters.items() if k and v > 0},
        }

    def review_queue(self) -> pd.DataFrame:
        return pd.read_sql_query(
            "SELECT * FROM settlements WHERE review_status = 'pending_review' ORDER BY score DESC",
            self.conn)

    def payouts(self) -> pd.DataFrame:
        return pd.read_sql_query(
            "SELECT shelter_id, ROUND(SUM(rm), 2) AS rm FROM payouts GROUP BY shelter_id", self.conn)
