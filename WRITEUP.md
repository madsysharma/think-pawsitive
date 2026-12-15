# Pawsitive: every minute you spend with shelter pets becomes money for their care

**Live demo:** https://YOUR_GITHUB_USER.github.io/pawsitive/ · **Notebook:** https://www.kaggle.com/code/YOUR_KAGGLE_USER/pawsitive-end-to-end · **Code:** https://github.com/YOUR_GITHUB_USER/pawsitive · **Video (≤3 min):** https://youtu.be/YOUR_VIDEO_ID

## The problem

A plain donate button rarely moves people, and many AI tools cost more to run than they raise. Pawsitive ties every model to a ringgit: it helps pets get adopted sooner, which cuts care costs; it shows donors exactly what they are paying for; and it lets anyone turn spare minutes into sponsor money without letting bots take it. All inference runs in the visitor's browser on a static site, so it costs RM0 to host until about 200,000 monthly users.

## What it does

**1. Listing Doctor (for rescuers).** A rescuer enters a listing. In under a second, in their own browser, Pawsitive predicts how long the pet is likely to wait. It ranks free fixes by predicted effect (photos, a video, a fact-based description, a real name, no ALL CAPS), each costed in care-days and ringgit saved. It also turns missing vet care and the expected stay into **sponsorable goals** priced at SPCA Selangor's published low-cost rates (spay/neuter RM120–180, vaccination RM50). A pay-what-you-can **Boost Pack** (RM5–20) unlocks a drafted description and a share card made from the rescuer's own photo; the money goes to a community vet fund.

**2. Sponsor Match (for donors).** Donors tap Sponsor or Skip on a few pets. A tiny online model learns their taste in the browser, then ranks pets by *how much they'll like them × how much the pet needs funding*. Donating opens the shelter's own payment link.

**3. Paw Points (for everyone).** Sharing a pet card, voting in listing duels (crowd labels for a future appeal model) and writing intro lines for under-served pets all earn points. A sponsor, such as a pet-food brand's CSR budget, pays shelters RM0.02 per *verified* point. A layered abuse filter decides what counts as verified, and a **Fraud Lab** lets judges attack it live.

## Data science and validation

**Model A: adoption speed, trained on real data.** LightGBM on PetFinder.my's 14,993 listings from 5,595 rescuers predicts the five `AdoptionSpeed` classes. Every metric uses **5-fold cross-validation grouped by rescuer**: the model is always scored on rescuers it never saw, early stopping uses only training folds, and QWK thresholds are fitted on other folds.

| Variant (GroupKFold by rescuer) | QWK | Long-stay AUC | Log loss |
|---|---|---|---|
| **Shipped:** listing fields + rescuer volume | **0.373** | **0.762** | **1.356** |
| Without rescuer volume | 0.358 | 0.746 | 1.371 |
| + 1,500 description words (TF-IDF) | 0.336 | 0.764 | 1.355 |
| Leaky random split (same features) | 0.441 | 0.815 | 1.288 |

Two findings shaped the product:

- **Rescuer identity leaks.** A random split overstates QWK by 0.07, and description *words* add nothing on new rescuers: the top-weighted words included "and", "to" and "for", which identify writing style rather than pets. We ship description *statistics* (length, capitalisation) instead, which keeps the browser model at 0.95 MB. A rescuer's listing volume is a legitimate input and the strongest single feature: 44% of first-time rescuers' pets wait over 100 days, against 13% for rescuers with 50+ listings.
- **Medical status is confounded.** Sterilised pets wait longer in the raw data, and still do within age bands. That reflects *which* pets get sterilised, not the surgery. So the Doctor never gives medical "advice"; vet care becomes a funded welfare goal instead.

The long-stay probability is well calibrated (expected calibration error 0.018), so "72% risk" means what it says. On 2,000 real listings, 86% have at least one free fix. Applying all of them cuts predicted long-stay risk by 4.0 points on average, about 3,800 care-days per 1,000 listings (≈ RM33,000). These are model what-ifs, so they are associations; the rollout includes an A/B test before we claim causal impact.

**Model C: abuse filter.** No labelled abuse data exists, so we simulated 670,903 events from three honest families (including brand-new accounts and families sharing a device) and three attacker families. One attacker family, human-like "point farmers" who recycle captions, was **held out of training**. The layers are a daily cap, LightGBM for known patterns and an IsolationForest for anything unusual. Flagged points go to human review, never silently confiscated, and confirmed cases retrain the model.

- Known bots and click farms caught: **100%**. Honest user-days held: **0.29%**.
- Unseen attack: **39%** caught by the anomaly layer alone (the supervised model caught 0%), **94%** after one review cycle.
- Share of sponsor money reaching fraud: **50% with no filter → 14% filtered → 1.7% after one review cycle**.

**Model D: Sponsor Match.** With simulated donors whose tastes are hidden from the model, donors like 50% of the pets shown during their first 12 swipes, against 39% for random or neediest-first ordering. The top-5 carries 17% more need-weighted value than neediest-first.

**Engineering rigour.** The browser re-implements feature engineering in JavaScript. A parity test runs the real ONNX models under onnxruntime-web in Node and checks features (to 1e-6), Listing Doctor reports and fraud scores against Python. The ONNX graphs match LightGBM to 4×10⁻⁷. The repository has 26 tests, CI, and an executed end-to-end notebook that reproduces every number here.

## Who pays, and how money reaches recipients

Pawsitive **never holds donors' money**.

- **Donors** pay through each shelter's own payment link (FPX via toyyibPay at RM1 a transaction), so the shelter receives the gift minus RM1.
- **Sponsors** pay shelters directly against a monthly settlement statement. That statement covers only verified points, attributes each point to the pet and shelter it was earned on, and scales payouts down if verified points exceed the sponsor's committed pool. Sponsors get audited reach, and shelters get unrestricted funds.
- **Rescuers'** Boost Pack payments go to a community vet fund run by PetFinder.my and granted to shelters.
- **Privacy:** no raw IP addresses are stored, only a salted hash of the network prefix. Listing photos never leave the rescuer's device.

## Operating cost and margin (per 1,000 monthly active users)

| | Cost per month |
|---|---|
| Static site + models (Cloudflare Pages / GitHub Pages) | RM0 |
| Inference (runs on users' devices) | RM0 |
| Event API (Workers free tier: 100k requests/day; ~12 requests/user/month) | RM0 until ~200k users; RM23.52/month for 1M users (RM0.024 per 1k) |
| Payment fees | RM1 per FPX gift, paid out of the gift |

Expected money reaching shelters per 1,000 users per month comes from a Monte Carlo over wide assumption ranges (1.5% donor rate, RM25 average gift, 25% earning points):

| | Pessimistic (p5) | Typical (p50) | Optimistic (p95) |
|---|---|---|---|
| All streams | RM888 | RM1,614 | RM2,729 |
| Without any sponsor | RM337 | RM777 | RM1,704 |

Even the pessimistic case without a sponsor exceeds infrastructure cost by four orders of magnitude. The real cost is volunteer review time: roughly 10–60 minutes a month per 1,000 users, depending on how much attackers try (see docs/BUSINESS_MODEL.md). These ranges are assumptions, not measurements, and every one is printed in the notebook to challenge.

## Why it should work for PetFinder.my

- **No integration risk:** it runs as a standalone site today and as an add-on later. It never touches the live PetFinder.my site, and the demo uses synthetic pets.
- **Easy to test:** everything works on fresh inputs. Judges can paste any listing into the Doctor, upload their own event CSV to the Fraud Lab, or call the optional API (`/api/listing/diagnose`, `/api/fraud/score`).
- **Honest about limits:** abuse and donor behaviour are simulated until real logs exist, and Doctor effects are associations until A/B-tested. The code retrains on production data unchanged.

Built with LightGBM, scikit-learn, ONNX Runtime Web, FastAPI and plain JavaScript. Open source under Apache-2.0.
