"""Central configuration and documented assumptions.

Every number that is an assumption (rather than something learned from data) lives here,
so judges and shelters can see it and change it in one place. Values in Malaysian ringgit (RM).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
WEB_DIR = ROOT / "web"
# Where trained artefacts go. Defaults to the repository; the Kaggle notebook points this at
# /kaggle/working because /kaggle/input is read-only.
OUTPUT_ROOT = Path(os.environ.get("PAWSITIVE_OUTPUT_DIR", ROOT))
MODELS_DIR = OUTPUT_ROOT / "models"
WEB_MODELS_DIR = OUTPUT_ROOT / "web" / "models"

RANDOM_SEED = 42

# AdoptionSpeed classes from the PetFinder.my data dictionary:
# 0 = same day, 1 = 1-7 days, 2 = 8-30 days, 3 = 31-90 days, 4 = no adoption after 100 days.
ADOPTION_CLASSES = [0, 1, 2, 3, 4]
ADOPTION_CLASS_LABELS = [
    "Same day",
    "1-7 days",
    "8-30 days",
    "31-90 days",
    "Not adopted after 100 days",
]
# Representative number of days for each class, used to turn class probabilities into an
# expected length of stay. Class 4 is open-ended; 120 days is a conservative ASSUMPTION.
ADOPTION_CLASS_DAYS = [0.0, 4.0, 19.0, 60.0, 120.0]


@dataclass(frozen=True)
class CareCosts:
    """Default care costs (RM). Shelters override these with their own prices.

    Vet prices default to SPCA Selangor's published low-cost clinic rates (spca.org.my, checked
    Dec 2026): spay/neuter RM120 (cat) / RM180 (dog), vaccination RM50, deworming RM5.
    Daily care and the vet-check figure are ASSUMPTIONS with no published source.
    """

    daily_care_dog: float = 6.0  # ASSUMPTION: food, bedding, basic upkeep per dog per day
    daily_care_cat: float = 4.0  # ASSUMPTION
    vaccination_dog: float = 50.0
    vaccination_cat: float = 50.0
    deworming: float = 5.0
    sterilization_dog: float = 180.0
    sterilization_cat: float = 120.0
    vet_check_unhealthy: float = 120.0  # ASSUMPTION: consult + basic meds when Health = injured
    max_sponsored_days: int = 90  # cap on any single "sponsor-a-stay" goal


@dataclass(frozen=True)
class PointsPolicy:
    """Paw Points: engagement that sponsors convert into donations."""

    points_per_action: dict = field(
        default_factory=lambda: {
            "view_pet": 0,
            "share_card": 5,
            "vote_duel": 1,
            "caption_written": 10,
            "referral_signup": 20,
            "donation": 0,  # donations are money, not points
        }
    )
    rm_per_point: float = 0.02  # sponsor pays RM0.02 per verified point (RM1 per 50 points)
    daily_point_cap_per_user: int = 150  # simple rule-based cap on top of the ML filter
    fraud_threshold: float = 0.5  # ensemble score above which a user-day's points are withheld


CARE_COSTS = CareCosts()
POINTS_POLICY = PointsPolicy()
