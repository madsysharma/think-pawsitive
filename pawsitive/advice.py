"""Listing Doctor: turn a prediction into (1) presentation fixes and (2) fundable care goals.

Two deliberate design choices:

* Suggestions only touch PRESENTATION levers the rescuer controls at no cost: photos, a video,
  a fuller fact-based description, a real name, sentence case, and the fee. Medical status is
  never suggested as a way to speed adoption, because in the observational data it is heavily
  confounded: sterilised pets look slower to adopt, partly because they are older and partly,
  most likely, because of which pets get sterilised. Each
  suggestion is scored by re-running the model on the edited listing: it is a model-based
  "what-if", an association, not a causal promise, and the UI says so.
* Vet care that a pet still needs becomes a FUNDING GOAL (welfare need), priced with the
  shelter's own costs, never a "boost" pitch.

The browser implements the same logic in ``web/js/doctor.js``; ``tests/test_parity.py`` checks
both agree.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Callable, Mapping

import numpy as np

from .config import ADOPTION_CLASS_DAYS, ADOPTION_CLASS_LABELS, CARE_COSTS, CareCosts
from .features import GENERIC_NAME_RE, clean_listing

EXAMPLE_NAME = "Mochi"
MIN_IMPROVEMENT = 0.005  # 0.5 percentage points of long-stay risk


@dataclass
class Suggestion:
    id: str
    title: str
    detail: str
    new_p_long_stay: float
    delta_p_long_stay_pts: float
    delta_expected_days: float
    care_cost_saved_rm: float
    tradeoff: bool = False


@dataclass
class FundingGoal:
    id: str
    title: str
    amount_rm: float
    why: str


def daily_cost(listing: Mapping, costs: CareCosts = CARE_COSTS) -> float:
    per_pet = costs.daily_care_cat if float(listing.get("Type", 1)) == 2 else costs.daily_care_dog
    return per_pet * max(1.0, float(listing.get("Quantity", 1)))


def sentence_case(text: str) -> str:
    lowered = text.lower()
    return re.sub(r"(^\s*|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), lowered)


def upper_ratio(text: str) -> float:
    letters = sum(1 for c in text if ("a" <= c <= "z") or ("A" <= c <= "Z"))
    uppers = sum(1 for c in text if "A" <= c <= "Z")
    return uppers / letters if letters else 0.0


def fact_sentences(listing: Mapping) -> str:
    """Sentences built ONLY from facts the rescuer entered in the form, skipping facts the
    description already mentions. Never invents personality or history."""
    desc = str(listing.get("Description", "")).lower()
    is_cat = float(listing.get("Type", 1)) == 2
    qty = int(listing.get("Quantity", 1))
    kind = ("kittens" if is_cat else "puppies") if qty > 1 else ("cat" if is_cat else "dog")
    age = int(listing.get("Age", 0))
    parts = []
    if not re.search(r"\b(month|months|year|years|week|weeks|old)\b", desc):
        if age < 12:
            parts.append(f"{age} month{'s' if age != 1 else ''} old {kind}.")
        else:
            years = age // 12
            parts.append(f"About {years} year{'s' if years != 1 else ''} old.")
    if float(listing.get("Vaccinated", 3)) == 1 and "vaccin" not in desc:
        parts.append("Vaccinated.")
    if float(listing.get("Dewormed", 3)) == 1 and "deworm" not in desc:
        parts.append("Dewormed.")
    if float(listing.get("Sterilized", 3)) == 1 and not re.search(r"spay|neuter|steril", desc):
        parts.append("Already spayed/neutered.")
    if float(listing.get("Health", 1)) == 1 and "healthy" not in desc:
        parts.append("Healthy and ready for a new home.")
    if not re.search(r"contact|call|whatsapp|message|pm\b|email", desc):
        parts.append("Serious adopters, please message me to arrange a visit.")
    return " ".join(parts)


# Each lever: (id, applies(listing) -> bool, edit(listing) -> listing, title, detail, tradeoff)
def _levers() -> list[tuple[str, Callable, Callable, Callable, str, bool]]:
    def photos_applies(x):
        return float(x["PhotoAmt"]) < 5

    def photos_edit(x):
        return {**x, "PhotoAmt": 5.0}

    def photos_title(x):
        n = int(5 - float(x["PhotoAmt"]))
        return f"Add {n} more photo{'s' if n != 1 else ''} (aim for 5)"

    def video_applies(x):
        return float(x["VideoAmt"]) == 0

    def desc_applies(x):
        return len(str(x["Description"]).split()) < 60 and bool(fact_sentences(x))

    def desc_edit(x):
        original = str(x["Description"]).rstrip()
        if original and original[-1] not in ".!?":
            original += "."
        return {**x, "Description": (original + " " + fact_sentences(x)).strip()}

    def name_applies(x):
        name = str(x["Name"]).strip()
        return (not name) or bool(GENERIC_NAME_RE.search(name.lower()))

    def caps_applies(x):
        return upper_ratio(str(x["Description"])) > 0.3

    def fee_applies(x):
        return float(x["Fee"]) > 0

    return [
        ("photos", photos_applies, photos_edit, photos_title,
         "Clear, well-lit photos from different angles: face, full body, playing.", False),
        ("video", video_applies, lambda x: {**x, "VideoAmt": 1.0},
         lambda x: "Add a short video", "15-30 seconds of the pet moving or playing.", False),
        ("description", desc_applies, desc_edit,
         lambda x: "Add the key facts to the description",
         "We drafted sentences from the details you entered. Add 2-3 lines about personality "
         "in your own words too.", False),
        ("name", name_applies, lambda x: {**x, "Name": EXAMPLE_NAME},
         lambda x: "Give the pet a real name",
         f'A name such as "{EXAMPLE_NAME}" instead of a placeholder like "Puppy" or "No name".',
         False),
        ("sentence_case", caps_applies,
         lambda x: {**x, "Description": sentence_case(str(x["Description"]))},
         lambda x: "Avoid ALL CAPS in the description", "Write in normal sentence case.", False),
        ("fee", fee_applies, lambda x: {**x, "Fee": 0.0},
         lambda x: "See the effect of waiving the adoption fee",
         "A trade-off, not a must: fees fund care. Some rescuers instead ask adopters to "
         "cover vaccination directly.", True),
    ]


def risk_tier(p_long: float, cuts: Mapping) -> str:
    if p_long >= cuts["high"]:
        return "high"
    if p_long >= cuts["medium"]:
        return "medium"
    return "low"


def percentile_rank(value: float, quantiles: list[float]) -> float:
    """quantiles: 101 values (0th..100th percentile) of p_long_stay on out-of-fold data."""
    return float(np.interp(value, quantiles, np.linspace(0, 100, len(quantiles))))


def funding_goals(listing: Mapping, exp_days: float, costs: CareCosts = CARE_COSTS) -> list[FundingGoal]:
    qty = max(1.0, float(listing.get("Quantity", 1)))
    is_cat = float(listing.get("Type", 1)) == 2
    age = float(listing.get("Age", 0))
    goals: list[FundingGoal] = []
    status = {1: "done", 2: "not done", 3: "unknown"}
    if float(listing.get("Vaccinated", 3)) != 1:
        goals.append(FundingGoal("vaccination", "Vaccination",
                                 (costs.vaccination_cat if is_cat else costs.vaccination_dog) * qty,
                                 f"Vaccination is {status[int(listing.get('Vaccinated', 3))]}."))
    if float(listing.get("Dewormed", 3)) != 1:
        goals.append(FundingGoal("deworming", "Deworming", costs.deworming * qty,
                                 f"Deworming is {status[int(listing.get('Dewormed', 3))]}."))
    if float(listing.get("Sterilized", 3)) != 1:
        title = "Spay/neuter" if age >= 6 else "Spay/neuter fund (when old enough)"
        goals.append(FundingGoal("sterilization", title,
                                 (costs.sterilization_cat if is_cat else costs.sterilization_dog) * qty,
                                 "Prevents unwanted litters; most shelters require it."))
    if float(listing.get("Health", 1)) > 1:
        goals.append(FundingGoal("vet_check", "Vet visit and treatment",
                                 costs.vet_check_unhealthy * qty, "Listed with an injury."))
    days = int(round(min(exp_days, costs.max_sponsored_days)))
    if days >= 1:
        goals.append(FundingGoal("stay", f"Sponsor {days} days of care",
                                 round(days * daily_cost(listing, costs), 2),
                                 f"The model expects about {days} days until adoption "
                                 f"(RM{daily_cost(listing, costs):.0f}/day)."))
    return goals


def need_score(p_long_pct: float, goals: list[FundingGoal]) -> float:
    """0-100. 60% from relative long-stay risk, 40% from unfunded vet care (capped at RM400)."""
    vet = sum(g.amount_rm for g in goals if g.id != "stay")
    return round(0.6 * p_long_pct + 40.0 * min(1.0, vet / 400.0), 1)


def diagnose(listing_raw: Mapping, predict_proba: Callable, app_cfg: Mapping,
             costs: CareCosts = CARE_COSTS) -> dict:
    """Full Listing Doctor report. ``predict_proba(list_of_listings) -> (n, 5) array``."""
    base = clean_listing(listing_raw)
    levers = [(lid, edit, title, detail, trade) for lid, applies, edit, title, detail, trade
              in _levers() if applies(base)]
    edited = [edit(base) for _, edit, _, _, _ in levers]
    presentation = [e for (lid, *_), e in zip(levers, edited) if lid != "fee"]
    combined = dict(base)
    for lid, edit, *_ in levers:
        if lid != "fee":
            combined = edit(combined)
    batch = [base] + edited + ([combined] if presentation else [])
    probs = np.asarray(predict_proba(batch), dtype=float)
    days_vec = np.asarray(ADOPTION_CLASS_DAYS)
    p0 = probs[0]
    p_long0, days0 = float(p0[4]), float(p0 @ days_vec)
    per_day = daily_cost(base, costs)

    suggestions = []
    for i, (lid, _edit, title, detail, trade) in enumerate(levers, start=1):
        p_long1 = float(probs[i][4])
        days1 = float(probs[i] @ days_vec)
        d_long, d_days = p_long1 - p_long0, days1 - days0
        if d_long > -MIN_IMPROVEMENT and d_days > -0.5:
            continue
        suggestions.append(Suggestion(lid, title(base), detail, round(p_long1, 4),
                                      round(100 * d_long, 1), round(d_days, 1),
                                      round(max(0.0, -d_days) * per_day, 2), trade))
    suggestions.sort(key=lambda s: (s.tradeoff, s.delta_expected_days))

    combined_out = None
    if presentation:
        pc = probs[-1]
        combined_out = {
            "p_long_stay": round(float(pc[4]), 4),
            "expected_days": round(float(pc @ days_vec), 1),
            "delta_p_long_stay_pts": round(100 * (float(pc[4]) - p_long0), 1),
            "care_cost_saved_rm": round(max(0.0, days0 - float(pc @ days_vec)) * per_day, 2),
            "description": combined["Description"],
        }

    goals = funding_goals(base, days0, costs)
    pct = percentile_rank(p_long0, app_cfg["p_long_quantiles"])
    cls = int(np.digitize(float(p0 @ np.arange(5)), app_cfg["qwk_thresholds"]))
    return {
        "probabilities": [round(float(v), 4) for v in p0],
        "p_long_stay": round(p_long0, 4),
        "p_long_stay_percentile": round(pct, 1),
        "expected_days": round(days0, 1),
        "predicted_class": cls,
        "predicted_label": ADOPTION_CLASS_LABELS[cls],
        "risk_tier": risk_tier(p_long0, app_cfg["risk_cuts"]),
        "suggestions": [asdict(s) for s in suggestions],
        "combined": combined_out,
        "funding_goals": [asdict(g) for g in goals],
        "funding_total_rm": round(sum(g.amount_rm for g in goals), 2),
        "need_score": need_score(pct, goals),
        "disclaimer": "Estimates from a model trained on historical PetFinder.my listings. "
                      "Suggestions show associations in past data, not guarantees.",
    }
