"""Abuse filter, ledger settlement and unit economics."""

import numpy as np
import pandas as pd

from pawsitive.config import POINTS_POLICY
from pawsitive.economics import monthly_cost_rm, simulate_funds_per_1k
from pawsitive.engagement import FEATURES, simulate_events, user_day_features
from pawsitive.ledger import Ledger, hash_network


def _bot_events(user="bot", n=300, start=86400 * 5 + 3600):
    t = start + np.cumsum(np.full(n, 5.0) + np.linspace(-0.2, 0.2, n))
    return [{"user_id": user, "ts": float(x), "action": "share_card" if i % 2 else "vote_duel",
             "pet_id": f"p{i % 40}", "shelter_id": "s1", "dwell_s": 1.0, "caption": "",
             "device_id": f"dev-{user}", "ip": "dc1", "account_age_days": 1.0} for i, x in enumerate(t)]


def _human_events(user="alice", start=86400 * 5 + 13 * 3600, seed=0):
    rng = np.random.default_rng(seed)
    t = start + np.cumsum(rng.lognormal(np.log(20), 1.0, 12))
    acts = ["view_pet"] * 8 + ["vote_duel", "vote_duel", "share_card", "caption_written"]
    return [{"user_id": user, "ts": float(x), "action": a, "pet_id": f"p{i}", "shelter_id": "s2",
             "dwell_s": float(rng.lognormal(np.log(20), 0.6)),
             "caption": "She has the softest ears" if a == "caption_written" else "",
             "device_id": f"dev-{user}", "ip": f"home-{user}", "account_age_days": 3.0}
            for i, (x, a) in enumerate(zip(t, acts))]


def test_simulator_and_features_shape():
    ev, users = simulate_events(n_users=200, n_days=1, seed=3)
    F = user_day_features(ev)
    assert list(F.columns[2:]) == FEATURES
    assert F["n_events"].min() >= 1 and set(users["family"]) <= {
        "human_casual", "human_superfan", "human_shared_device", "bot_scripted", "click_farm", "point_farmer"}


def test_filter_flags_bot_and_passes_new_human(fraud_model):
    F = user_day_features(pd.DataFrame(_bot_events() + _human_events()))
    s = fraud_model.score(F).set_index(F["user_id"])
    assert s.loc["bot", "flagged"]
    assert not s.loc["alice", "flagged"]  # a brand-new, honest account must not be penalised


def test_settlement_pays_verified_points_within_pool(fraud_model):
    led = Ledger(":memory:")
    led.add_events(_bot_events() + _human_events(), ip="203.0.113.9")
    res = led.settle_day(5, fraud_model, sponsor_pool_rm=100.0)
    assert res["flagged_users"] == 1
    human_pts = 2 * 1 + 5 + 10  # two votes, a share, a caption
    assert res["points_verified"] == human_pts
    assert abs(res["rm_total"] - human_pts * POINTS_POLICY.rm_per_point) < 1e-9
    assert set(res["shelters"]) == {"s2"}  # nothing reaches the bot's target shelter
    tiny = led.settle_day(5, fraud_model, sponsor_pool_rm=0.1)
    assert tiny["rm_total"] <= 0.1 + 1e-9  # never pays more than the sponsor committed
    assert len(led.review_queue()) == 1


def test_ip_is_never_stored_raw():
    led = Ledger(":memory:")
    led.add_events([{"user_id": "u", "action": "view_pet", "ts": 1.0}], ip="198.51.100.77")
    stored = led.conn.execute("SELECT ip FROM events").fetchone()[0]
    assert "198.51" not in stored and stored == hash_network("198.51.100.77")


def test_ledger_rejects_unknown_actions():
    assert Ledger().add_events([{"user_id": "u", "action": "free_money", "ts": 1.0}]) == 0


def test_costs_free_tier_then_paid():
    assert monthly_cost_rm(1_000)["infra_rm"] == 0
    big = monthly_cost_rm(1_000_000)
    assert big["workers_tier"] == "paid" and big["infra_rm_per_1k_mau"] < 0.1


def test_funds_simulation_positive():
    df = simulate_funds_per_1k(n=2000)
    assert (df["total_rm"] > 0).all()
    assert (df["total_without_sponsor_rm"] <= df["total_rm"]).all()
