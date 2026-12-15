"""Unit economics: monthly cost per 1,000 active users versus expected funds raised.

Costs are built bottom-up from usage (requests, storage, payment fees) and published price
lists (checked Dec 2026, see docs/BUSINESS_MODEL.md for sources). Funds use wide assumption
ranges in a Monte Carlo, because Pawsitive has no live traffic yet; every range is printed
in the report so a judge can disagree with any single number and re-run it.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from .config import POINTS_POLICY, RANDOM_SEED


@dataclass(frozen=True)
class CostAssumptions:
    usd_to_rm: float = 4.2  # ASSUMPTION: check the current rate
    # usage per monthly active user (MAU)
    dynamic_requests_per_mau: float = 12.0  # batched event uploads + a few API reads
    event_bytes_per_mau: float = 40 * 250  # ~40 events x 250 bytes stored
    # Cloudflare Workers (developers.cloudflare.com/workers/platform/pricing):
    # free = 100k requests/day; paid = USD 5/month incl. 10M requests, then USD 0.30/M.
    workers_free_requests_per_day: float = 100_000
    workers_paid_base_usd: float = 5.0
    workers_paid_included_requests: float = 10_000_000
    workers_paid_usd_per_million: float = 0.30
    # Static hosting of the site and ONNX models: Cloudflare Pages / GitHub Pages / HF static
    # Space: static requests are free and unlimited on Cloudflare.
    static_hosting_usd: float = 0.0
    # In-browser inference: runs on the visitor's device.
    inference_usd: float = 0.0
    # Payment gateway: FPX via toyyibPay at RM1 per transaction (paid out of the donation).
    fpx_fee_rm: float = 1.0


@dataclass(frozen=True)
class FundAssumptions:
    """(low, mode, high) triangular ranges per month. ASSUMPTIONS, not measurements."""

    donor_rate: tuple = (0.005, 0.015, 0.04)  # share of MAU who donate in a month
    gift_rm: tuple = (10.0, 25.0, 80.0)  # average gift
    points_active_share: tuple = (0.10, 0.25, 0.45)  # share of MAU earning Paw Points
    verified_points_per_active: tuple = (40.0, 120.0, 300.0)
    rescuer_share: tuple = (0.03, 0.08, 0.15)  # share of MAU who list pets
    boost_uptake: tuple = (0.03, 0.10, 0.25)  # rescuers who buy a Boost Pack
    boost_price_rm: tuple = (5.0, 10.0, 20.0)  # pay-what-you-can average


def monthly_cost_rm(mau: float, a: CostAssumptions = CostAssumptions()) -> dict:
    """Infrastructure cost for the whole platform at ``mau`` monthly active users."""
    reqs = mau * a.dynamic_requests_per_mau
    free_month = a.workers_free_requests_per_day * 30
    if reqs <= free_month * 0.8:  # stay well under the daily free cap (traffic is not flat)
        workers_usd, tier = 0.0, "free"
    else:
        extra = max(0.0, reqs - a.workers_paid_included_requests)
        workers_usd, tier = a.workers_paid_base_usd + extra / 1e6 * a.workers_paid_usd_per_million, "paid"
    total_usd = workers_usd + a.static_hosting_usd + a.inference_usd
    return {"mau": mau, "dynamic_requests": reqs, "workers_tier": tier,
            "infra_usd": total_usd, "infra_rm": total_usd * a.usd_to_rm,
            "infra_rm_per_1k_mau": total_usd * a.usd_to_rm / mau * 1000}


def _tri(rng, lmh, n):
    lo, mode, hi = lmh
    return rng.triangular(lo, mode, hi, n)


def simulate_funds_per_1k(n: int = 20000, f: FundAssumptions = FundAssumptions(),
                          c: CostAssumptions = CostAssumptions(), seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Monte Carlo of monthly money reaching shelters per 1,000 MAU, by stream (RM)."""
    rng = np.random.default_rng(seed)
    mau = 1000
    donors = mau * _tri(rng, f.donor_rate, n)
    gift = _tri(rng, f.gift_rm, n)
    donations_net = donors * (gift - c.fpx_fee_rm)
    points = mau * _tri(rng, f.points_active_share, n) * _tri(rng, f.verified_points_per_active, n)
    sponsor = points * POINTS_POLICY.rm_per_point
    buyers = mau * _tri(rng, f.rescuer_share, n) * _tri(rng, f.boost_uptake, n)
    boost_net = buyers * (_tri(rng, f.boost_price_rm, n) - c.fpx_fee_rm)
    df = pd.DataFrame({"donations_net_rm": donations_net, "sponsor_points_rm": sponsor,
                       "boost_pack_net_rm": boost_net})
    df["total_rm"] = df[["donations_net_rm", "sponsor_points_rm", "boost_pack_net_rm"]].sum(axis=1)
    # The sponsor stream exists only if a sponsor signs up: report the case without it too.
    df["total_without_sponsor_rm"] = df["donations_net_rm"] + df["boost_pack_net_rm"]
    return df


def unit_economics_report(mau_levels=(1_000, 10_000, 100_000, 1_000_000)) -> dict:
    c, f = CostAssumptions(), FundAssumptions()
    sims = simulate_funds_per_1k(f=f, c=c)
    q = sims.quantile([0.05, 0.5, 0.95]).round(2)
    costs = [monthly_cost_rm(m, c) for m in mau_levels]
    worst_cost_per_1k = max(x["infra_rm_per_1k_mau"] for x in costs)
    return {
        "funds_per_1k_mau_rm": {col: {"p5": q.loc[0.05, col], "p50": q.loc[0.5, col],
                                      "p95": q.loc[0.95, col]} for col in sims.columns},
        "infra_cost_by_scale": costs,
        "worst_infra_rm_per_1k_mau": round(worst_cost_per_1k, 4),
        "p5_funds_to_cost_ratio": (round(float(q.loc[0.05, "total_rm"]) / worst_cost_per_1k, 1)
                                   if worst_cost_per_1k > 0 else None),
        "payment_fee_share_of_gift_p50": round(c.fpx_fee_rm / f.gift_rm[1], 3),
        "assumptions": {"costs": asdict(c), "funds": asdict(f),
                        "points_rm_per_point": POINTS_POLICY.rm_per_point},
    }
