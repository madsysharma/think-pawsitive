"""The browser (web/js) and Python must compute the same features, reports and fraud scores.

Needs Node.js and ``npm install --prefix tests/js`` (onnxruntime-web). Skipped otherwise.
"""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pawsitive.advice import diagnose
from pawsitive.data import make_synthetic_listings, add_rescuer_listings
from pawsitive.engagement import FEATURES, simulate_events, user_day_features

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "tests" / "js"

pytestmark = pytest.mark.skipif(
    shutil.which("node") is None or not (JS / "node_modules" / "onnxruntime-web").exists(),
    reason="node or tests/js/node_modules missing (run: npm install --prefix tests/js)")


def _listings():
    df = add_rescuer_listings(make_synthetic_listings(120, seed=11))
    df["Name"] = df["Name"].fillna("")
    rows = df.drop(columns=["AdoptionSpeed", "PetID", "RescuerID"]).to_dict(orient="records")
    # awkward real-world inputs: unicode, caps, emoji, missing fields, out-of-range values
    rows += [
        {"Type": 2, "Name": "Kopi 🐱", "Age": 2, "Description": "SUPER MANJA kitten!! 很可爱 contact me"},
        {"Type": 1, "Name": "", "Age": 300, "Quantity": 3, "Fee": 999, "Description": "  "},
        {"Type": 1, "Name": "No Name", "Age": 7, "Vaccinated": 9, "PhotoAmt": 40, "VideoAmt": 2,
         "Description": "Sweet girl. Spayed and dewormed, 7 months old. WhatsApp 01x-xxxxxxx"},
        {"Type": 2, "Age": 0, "Breed1": 266, "Breed2": 265, "Color2": 7, "Color3": 6},
    ]
    return [{k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in r.items()} for r in rows]


@pytest.fixture(scope="module")
def js_out(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("parity")
    ev, _ = simulate_events(n_users=150, n_days=1, seed=5)
    events = ev.astype({"pet_id": str}).to_dict(orient="records")
    payload = {"listings": _listings(), "n_diagnose": 25, "events": events}
    # Explicit UTF-8: on Windows the default text encoding is cp1252, which cannot read the
    # emoji and Chinese characters that Node writes into out.json.
    (tmp / "in.json").write_text(json.dumps(payload), encoding="utf-8")
    subprocess.run(["node", str(JS / "parity.mjs"), str(tmp / "in.json"), str(tmp / "out.json")],
                   check=True, cwd=ROOT, timeout=300)
    return payload, json.loads((tmp / "out.json").read_text(encoding="utf-8"))


def test_feature_vectors_match(listing_model, js_out):
    payload, out = js_out
    py = listing_model.spec.transform(payload["listings"])
    np.testing.assert_allclose(np.asarray(out["features"], dtype=np.float32), py, rtol=1e-6, atol=1e-6)


def test_listing_doctor_matches(listing_model, app_cfg, js_out):
    payload, out = js_out
    for listing, js in zip(payload["listings"][: payload["n_diagnose"]], out["reports"]):
        py = diagnose(listing, listing_model.predict_proba, app_cfg)
        assert py["risk_tier"] == js["risk_tier"] and py["predicted_class"] == js["predicted_class"]
        assert abs(py["p_long_stay"] - js["p_long_stay"]) < 2e-4
        assert abs(py["expected_days"] - js["expected_days"]) < 0.11
        assert [s["id"] for s in py["suggestions"]] == [s["id"] for s in js["suggestions"]]
        assert [g["id"] for g in py["funding_goals"]] == [g["id"] for g in js["funding_goals"]]
        assert abs(py["need_score"] - js["need_score"]) < 0.11
        if py["combined"]:
            assert py["combined"]["description"] == js["combined"]["description"]


def test_fraud_features_and_scores_match(fraud_model, js_out):
    payload, out = js_out
    py = user_day_features(pd.DataFrame(payload["events"]))
    js = pd.DataFrame(out["fraud_rows"])
    py["user_id"] = py["user_id"].astype(str)
    merged = py.merge(js, on=["user_id", "day"], suffixes=("_py", "_js"))
    assert len(merged) == len(py) == len(js)
    for f in FEATURES:
        np.testing.assert_allclose(merged[f + "_js"], merged[f + "_py"], rtol=1e-6, atol=1e-6, err_msg=f)
    js_scores = pd.DataFrame(out["fraud_scores"]).assign(user_id=js["user_id"], day=js["day"])
    py_scores = fraud_model.score(py).assign(user_id=py["user_id"], day=py["day"])
    m = py_scores.merge(js_scores, on=["user_id", "day"], suffixes=("_py", "_js"))
    assert len(m) == len(py)
    np.testing.assert_allclose(m["score_js"], m["score_py"], atol=1e-4)
