# Architecture

Pawsitive is designed so that the expensive part of an AI product, inference, costs nothing. Every model runs in the visitor's browser, the website is a folder of static files, and the only server component is a small, optional event ledger.

## Components

```
                         ┌──────────────────── static site (web/) ────────────────────┐
 Rescuer ──listing──▶    │ Listing Doctor   features.js ─▶ listing_model.onnx (0.95 MB)│
                         │                  doctor.js: what-ifs + funding goals       │
 Donor  ──swipes──▶      │ Sponsor Match    match.js: online logistic regression      │
                         │                  (weights live only in this browser)       │
 Anyone ──actions──▶     │ Paw Points       points.js ─▶ fraud_gbm.onnx + fraud_iso.onnx│
                         │                  (demo scoring; production scores server-side)│
                         └───────────────┬────────────────────────────────────────────┘
                                         │ batched engagement events (optional API)
                                         ▼
                         ┌──────── pawsitive.api (FastAPI) / Cloudflare Worker ───────┐
                         │ /api/events ─▶ SQLite/D1 ledger (IP stored only as a salted │
                         │                hash of the network prefix)                  │
                         │ nightly /api/settle ─▶ user-day features ─▶ fraud model     │
                         │   ─▶ verified points ─▶ sponsor pool ─▶ RM per shelter       │
                         │ /api/review-queue (withheld user-days for human review)    │
                         └────────────────────────────────────────────────────────────┘
```

- **Training happens offline.** It runs in `scripts/` or the Kaggle notebook and produces ONNX graphs plus small JSON files: the feature spec, the cut-offs and the costs.
- **The browser loads the models once.** The download is about 2 MB of models plus a 3.6 MB gzipped WebAssembly runtime, and the browser caches both. After that, every prediction is local and free.
- **One logic, two languages.** Feature engineering, the Listing Doctor, fraud features and settlement exist in Python (for training, the API and the notebook) and in JavaScript (for the browser). `tests/test_parity.py` runs the JavaScript under Node with the same ONNX models and checks both give the same answers.

## Why client-side inference

- **Cost:** static hosting is free on Cloudflare Pages, GitHub Pages and Hugging Face static Spaces. Inference costs nothing because visitors' devices do it.
- **Privacy:** rescuers' photos and drafts never leave their device. Donor preference weights exist only in their browser.
- **Resilience:** the demo stays up through the judging period with no server to fall asleep or run out of credits.

## Why there is still a server for points

Points turn into money, so they cannot be trusted to the client. In production, the browser only *reports* events. The server stores them, computes per-user-day features across all users (device and network sharing are only visible server-side), scores them with the same fraud model and settles payouts. The browser's Fraud Lab runs the identical pipeline locally so judges can see it work without an account.

## Data flow of a settlement (`pawsitive/ledger.py`)

1. Events for a day are aggregated into one feature row per user-day (21 features: volume, timing regularity, dwell time, night activity, pet concentration, accounts per device and network, account age, duplicated captions).
2. The fraud model gives `score = max(p_gbm, p_anomaly)`. User-days at or above 0.5 are withheld and queued for review.
3. Verified points are capped at 150 per user per day and valued at RM0.02 each. If the total exceeds the sponsor's pool, all payouts scale down pro rata.
4. Each user's money is attributed to shelters in proportion to the points they earned on each shelter's pets. The output is a statement of RM owed per shelter, which the sponsor pays directly.

## Files that define behaviour

- `pawsitive/config.py`: every assumption (care costs, points policy) in one place.
- `web/models/app_config.json`: the same numbers exported for the browser, plus risk cut-offs and QWK thresholds learned from out-of-fold predictions.
- `web/models/feature_spec.json`: breed frequencies and (empty, by design) vocabulary.
- `web/models/fraud_meta.json`: feature order and the anomaly-score calibration.
