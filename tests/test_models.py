"""Feature pipeline, adoption-speed model, Listing Doctor and matching."""

import numpy as np
import onnxruntime as ort

from pawsitive.advice import diagnose, fact_sentences, sentence_case
from pawsitive.config import WEB_MODELS_DIR
from pawsitive.features import TAB_FEATURES, FeatureSpec, clean_listing, tokenize
from pawsitive.listing_model import ThresholdRounder, cross_validate, qwk
from pawsitive.matching import OnlineMatcher, pet_vector


def test_tokenize_is_ascii_lowercase():
    assert tokenize("Hello, WORLD! a 12 Ünï") == ["hello", "world", "12"]


def test_clean_listing_clamps_and_defaults():
    out = clean_listing({"Type": 9, "Age": -4, "Quantity": 0, "Fee": "abc", "Vaccinated": 7})
    assert out["Type"] == 1.0 and out["Age"] == 0 and out["Quantity"] == 1
    assert out["Fee"] == 0 and out["Vaccinated"] == 3.0 and out["Description"] == ""


def test_feature_spec_roundtrip(tmp_path, synthetic_listings):
    spec = FeatureSpec.fit(synthetic_listings, max_vocab=50, min_rescuers=2)
    X = spec.transform(synthetic_listings.head(20))
    assert X.shape == (20, len(TAB_FEATURES) + len(spec.vocab))
    spec.save(tmp_path / "spec.json")
    again = FeatureSpec.load(tmp_path / "spec.json")
    np.testing.assert_allclose(again.transform(synthetic_listings.head(20)), X)


def test_shipped_model_probabilities(listing_model, adult_dog):
    p = listing_model.predict_proba([adult_dog, {**adult_dog, "PhotoAmt": 8}])
    assert p.shape == (2, 5)
    np.testing.assert_allclose(p.sum(1), 1.0, atol=1e-6)


def test_onnx_matches_lightgbm(listing_model, synthetic_listings):
    X = listing_model.spec.transform(synthetic_listings.head(300))
    sess = ort.InferenceSession(str(WEB_MODELS_DIR / "listing_model.onnx"))
    p_onnx = sess.run(None, {"features": X})[1]
    np.testing.assert_allclose(p_onnx, listing_model.booster.predict(X), atol=1e-5)


def test_cross_validation_runs_on_synthetic(synthetic_listings):
    res = cross_validate(synthetic_listings, n_splits=3, max_vocab=0, verbose=False)
    assert res.oof.shape == (len(synthetic_listings), 5)
    assert 0 < res.summary["long_stay_auc"] <= 1
    assert res.summary["multi_logloss"] < res.summary["prior_logloss"]  # learns the planted signal


def test_threshold_rounder_improves_qwk():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 5, 2000)
    scores = y * 0.6 + rng.normal(0, 0.7, 2000)  # compressed scale
    base = qwk(y, ThresholdRounder().predict(scores))
    tuned = qwk(y, ThresholdRounder().fit(scores, y).predict(scores))
    assert tuned >= base


def test_doctor_report_structure(listing_model, app_cfg, adult_dog):
    r = diagnose(adult_dog, listing_model.predict_proba, app_cfg)
    assert set(r) >= {"p_long_stay", "expected_days", "suggestions", "funding_goals", "need_score"}
    assert 0 <= r["need_score"] <= 100
    ids = {s["id"] for s in r["suggestions"]}
    assert ids <= {"photos", "video", "description", "name", "sentence_case", "fee"}
    for s in r["suggestions"]:  # every suggestion shown must actually lower risk or wait time
        assert s["delta_p_long_stay_pts"] <= -0.5 or s["delta_expected_days"] <= -0.5
    goal_ids = {g["id"] for g in r["funding_goals"]}
    assert "sterilization" in goal_ids and "vaccination" not in goal_ids


def test_fact_sentences_never_invent_care():
    listing = {"Type": 1, "Age": 5, "Quantity": 1, "Vaccinated": 2, "Dewormed": 3,
               "Sterilized": 2, "Health": 2, "Description": ""}
    text = fact_sentences(listing).lower()
    for claim in ("vaccinated", "dewormed", "spayed", "healthy"):
        assert claim not in text


def test_sentence_case():
    assert sentence_case("FOUND THIS DOG. VERY GOOD! adopt") == "Found this dog. Very good! Adopt"


def test_matcher_learns_preference():
    cats = [{"id": f"c{i}", "Type": 2, "Age": 3, "risk_tier": "low"} for i in range(5)]
    dogs = [{"id": f"d{i}", "Type": 1, "Age": 40, "risk_tier": "low"} for i in range(5)]
    m = OnlineMatcher()
    for _ in range(6):
        m.update(pet_vector(cats[0]), True)
        m.update(pet_vector(dogs[0]), False)
    assert m.p_like(pet_vector(cats[1])) > m.p_like(pet_vector(dogs[1]))
