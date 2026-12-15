# Model card

All numbers below are produced by `notebooks/pawsitive_end_to_end.ipynb` and saved in `models/*_metrics.json`.

## Model A: adoption speed (Listing Doctor, need scores)

**Purpose.** Estimate how long a listed pet will wait for adoption, so that rescuers can fix their listing and donors can see which pets need sustained support. It is not used to decide which animals receive care.

**Data.** 14,993 PetFinder.my listings from 5,595 rescuers (the PetFinder.my adoption table, the format of the competition's starter data). The target is `AdoptionSpeed`: 0 = same day, 1 = 1–7 days, 2 = 8–30 days, 3 = 31–90 days, 4 = not adopted after 100 days. The classes are imbalanced: 3% / 21% / 27% / 22% / 28%.

**Features (35).** These are the structured listing fields (type, age, breed and breed frequency, gender, colours, size, fur, vaccination, deworming, sterilisation, health, quantity, fee, state, photo and video counts) and the name (present, length, whether it is a placeholder). Description *statistics* are also included: characters, words, share of non-ASCII characters, share of capitals and exclamation marks. The last feature is the rescuer's number of listings, which PetFinder.my knows and a standalone rescuer enters.

**Algorithm.** LightGBM multiclass with 107 trees per class, 24 leaves and colsample 0.4. It is exported to ONNX (0.95 MB) and runs in the browser.

**Validation.** Five-fold GroupKFold by `RescuerID`, so every score is on unseen rescuers. Early stopping uses a group-held-out slice of each training fold, and QWK thresholds are fitted on the other folds' predictions.

| Variant | QWK | Long-stay AUC | Log loss | Long-stay ECE |
|---|---|---|---|---|
| Shipped | 0.373 | 0.762 | 1.356 | 0.018 |
| Without rescuer volume | 0.358 | 0.746 | 1.371 | 0.017 |
| + 1,500 TF-IDF words | 0.336 | 0.764 | 1.355 | 0.033 |
| + 300 words used by ≥30 rescuers | 0.333 | 0.765 | 1.356 | 0.027 |
| Leaky random KFold (not used) | 0.441 | 0.815 | 1.288 | 0.016 |

Predicting only the class mix gives a log loss of 1.465.

**Design decisions backed by these results.**

- **Bag-of-words text is excluded.** It does not improve performance on new rescuers and worsens calibration. Its top features were mostly function words ("and", "to", "for") that identify rescuers' writing style.
- **Rescuer volume is included.** It is the most useful single feature, and it is legitimately available at prediction time.
- **The Listing Doctor only edits presentation levers.** Sterilised pets wait longer even within age bands (mean `AdoptionSpeed` gap of 0.19 to 0.45 across bands, against 0.54 overall). That pattern reflects *which* pets get sterilised, so medical status is never offered as an adoption lever.

**What-ifs are associations.** A suggestion such as "add 4 photos: −6 points of risk" is the model's prediction for the edited listing. It is not a measured causal effect. Before claiming impact, the rollout plan A/B tests the top three suggestions (photos, video, description facts) on new listings, with a pre-registered primary metric: the share adopted within 30 days.

**Known limitations.**

- The data comes from Malaysia (2019 snapshot). Adoption patterns elsewhere or today may differ, so the model should be retrained on current PetFinder.my data before production use.
- QWK of 0.37 means individual predictions are uncertain. The product therefore shows probabilities and ranges rather than single verdicts.
- Photos are counted, not seen. Photo quality checks in the browser use simple heuristics (brightness, sharpness, resolution) and are not part of the model.

**Fairness and safety.**

- Risk scores raise funding priority for hard-to-place pets (older animals, adults, first-time rescuers' listings). They never lower anyone's access to care.
- Drafted descriptions only restate facts the rescuer entered. They never invent personality or health claims, and a test enforces this.

## Model C: Paw Points abuse filter

**Purpose.** Decide which engagement counts as "verified" before a sponsor pays for it.

**Data.** A simulator (`pawsitive/engagement.py`), because no labelled abuse data exists. It covers 6,000 users over 3 days and 670,903 events. Honest families are casual users, superfans, families sharing one device and brand-new sign-ups (25% of honest users). Attacker families are scripted bots (regular timing, data-centre IPs), click farms (20 accounts on 3 devices hammering 3 pets) and point farmers (human-like timing, recycled captions). Point farmers are **held out of training**.

**Algorithm.** The filter has three layers:

- a hard cap of 150 points per user per day;
- LightGBM (150 trees) on 21 user-day features;
- an IsolationForest (100 trees) whose cut-off is set so that 0.5% of honest training user-days cross it.

The final score is `max(p_gbm, p_anomaly)`, and flagged user-days go to human review.

**Results** (users split 70/30; the test set contains all families):

| Metric | Before review | After one review cycle |
|---|---|---|
| Known attacks caught (bots, farms) | 100% | 100% |
| Unseen attack caught (point farmers) | 39% (the supervised layer alone: 0%) | 94% |
| Honest user-days held for review | 0.29% | 0.29% |
| Share of sponsor money reaching fraud | 14% (50% with no filter) | 1.7% |

**Limitations.**

- The metrics describe the simulator, not the real world. Production must log reviewer decisions and retrain weekly. Precision and recall on reviewed cases are the real metrics.
- A determined attacker who perfectly imitates humans and writes unique captions will evade any behavioural filter. The economic defences are the per-user cap, the sponsor's fixed pool and pro-rata scaling, which bound how much any attack can take.

**Fairness.** An earlier version flagged brand-new honest accounts, because the simulator had only given attackers new accounts. We added new honest sign-ups and retrained. A regression test (`test_filter_flags_bot_and_passes_new_human`) now guards this. Withheld points are reviewed, never silently confiscated.

## Model D: Sponsor Match

**Purpose.** Show each donor pets they are likely to care about, prioritising pets with greater need.

**Algorithm.** Per-donor online logistic regression over 27 one-hot pet attributes (learning rate 0.5, L2 0.01, 15% exploration). The ranking score is `p(like) × (0.6 + 0.4 × need/100)`. Everything stays in the donor's browser.

**Evaluation** (400 simulated donors with hidden preference vectors, 12 swipes each):

| Policy | Liked while swiping | Need-weighted value of top 5 |
|---|---|---|
| Pawsitive | 50% | 27.3 |
| Neediest first | 39% | 23.3 |
| Random | 39% | 19.3 |

**Limitation.** Real donor behaviour may be less separable than the simulation. The plan is to log anonymous like-rates per policy and compare them in the live product.
