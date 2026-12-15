"""Demo catalogue for the live site.

The public demo must not republish real listings (they can contain rescuers' personal
details, and the competition forbids scraping PetFinder.my). So the demo pets are SYNTHETIC:
structured attributes are sampled from the real distribution, while names, descriptions and
shelters are invented and every shelter is labelled "(demo)". Each pet is then run through
the real Listing Doctor so its risk, need score and funding goals are genuine model outputs.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .advice import diagnose, fact_sentences
from .config import RANDOM_SEED
from .data import STATE_NAMES, load_breed_names, load_color_names

DEMO_SHELTERS = [
    ("s1", "Paws Haven (demo)", "Selangor"),
    ("s2", "Kampung Kitties (demo)", "Kuala Lumpur"),
    ("s3", "Second Chance Rescue (demo)", "Pulau Pinang"),
    ("s4", "Furever Friends Johor (demo)", "Johor"),
    ("s5", "Ipoh Strays Project (demo)", "Perak"),
]
NAMES = ["Mochi", "Kopi", "Bubbles", "Oreo", "Milo", "Nasi", "Tiger", "Snowy", "Coco", "Lucky",
         "Boba", "Pandan", "Ginger", "Luna", "Biscuit", "Rambo", "Kaya", "Teh", "Peanut", "Shadow",
         "Durian", "Sugar", "Bruno", "Cendol", "Mango", "Pepper", "Momo", "Ondeh", "Simba", "Bella",
         "Roti", "Latte", "Pixel", "Sambal", "Daisy", "Comet", "Toffee", "Mimi", "Rocky", "Tofu"]
TRAITS = ["playful", "gentle", "curious", "cuddly", "calm", "energetic", "shy at first",
          "affectionate", "clever", "friendly with other pets", "great with kids", "a little cheeky"]


def build_demo_catalog(df_real: pd.DataFrame, predict_proba, app_cfg: dict, n: int = 40,
                       seed: int = RANDOM_SEED) -> list[dict]:
    rng = np.random.default_rng(seed)
    breeds, colors = load_breed_names(), load_color_names()
    cols = ["Type", "Age", "Breed1", "Breed2", "Gender", "Color1", "Color2", "Color3",
            "MaturitySize", "FurLength", "Vaccinated", "Dewormed", "Sterilized", "Health",
            "Quantity", "Fee", "PhotoAmt", "VideoAmt", "RescuerListings"]
    # Over-sample long-stay pets a little so the demo shows a mix of need levels.
    weights = np.where(df_real["AdoptionSpeed"] == 4, 1.6, 1.0)
    sample = df_real.sample(n=n, weights=weights, random_state=seed)[cols]
    pets = []
    for i, row in enumerate(sample.to_dict(orient="records")):
        shelter = DEMO_SHELTERS[i % len(DEMO_SHELTERS)]
        row = {k: float(v) for k, v in row.items()}
        row["Quantity"] = 1.0  # one pet per card keeps the demo simple
        row["Name"] = NAMES[i % len(NAMES)]
        row["State"] = float({v: k for k, v in STATE_NAMES.items()}[shelter[2]])
        kind = "cat" if row["Type"] == 2 else "dog"
        t1, t2 = rng.choice(TRAITS, 2, replace=False)
        article = "an" if t1[0] in "aeiou" else "a"
        intro = f"{row['Name']} is {article} {t1} and {t2} {kind}."
        if rng.random() < 0.5:
            intro += f" Rescued by {shelter[1].replace(' (demo)', '')} volunteers."
        row["Description"] = (intro + " " + fact_sentences(row)).strip()
        report = diagnose(row, predict_proba, app_cfg)
        pets.append({
            "id": f"demo{i:03d}",
            **{k: row[k] for k in ["Name", "Type", "Age", "Gender", "MaturitySize", "FurLength",
                                   "Vaccinated", "Dewormed", "Sterilized", "Health", "Fee",
                                   "PhotoAmt", "VideoAmt", "Description", "Breed1", "Color1"]},
            "breed": breeds.get(int(row["Breed1"]), "Mixed Breed"),
            "color": colors.get(int(row["Color1"]), ""),
            "shelter_id": shelter[0], "shelter": shelter[1], "state": shelter[2],
            "p_long_stay": report["p_long_stay"],
            "expected_days": report["expected_days"],
            "risk_tier": report["risk_tier"],
            "need_score": report["need_score"],
            "funding_goals": report["funding_goals"],
            "raised_rm": float(round(rng.uniform(0, 0.6) * report["funding_total_rm"])),
            "goal_rm": report["funding_total_rm"],
        })
    return pets
