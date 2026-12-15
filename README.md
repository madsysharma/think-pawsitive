# Think Pawsitive

**AI that turns pet-lover attention into steady funding for shelters and rescuers.**
Submission for the Kaggle competition [PetFinder.my - AI Fur Good](https://www.kaggle.com/competitions/petfinder-ai-fur-good).

- **Live demo:** https://YOUR_GITHUB_USER.github.io/pawsitive/ (static site; all AI runs in your browser)
- **Kaggle Writeup:** [`WRITEUP.md`](WRITEUP.md) (1,298 words)
- **End-to-end notebook:** [`notebooks/pawsitive_end_to_end.ipynb`](notebooks/pawsitive_end_to_end.ipynb) (executed, with outputs)
- **Judges' guide (testing on fresh inputs):** [`docs/JUDGES_GUIDE.md`](docs/JUDGES_GUIDE.md)

| | For | What the AI does | How it becomes money |
|---|---|---|---|
| **Listing Doctor** | rescuers | Predicts how long a pet will wait (LightGBM on 14,993 real listings), ranks free fixes by predicted effect, prices vet care and stay costs as sponsorable goals | Shorter stays cut care costs; goals give donors something concrete to fund; a pay-what-you-can Boost Pack funds a community vet fund |
| **Sponsor Match** | donors | Online recommender that learns a donor's taste from a few swipes and ranks pets by *liking × need* | Donations go straight to the shelter's own payment link |
| **Paw Points** | everyone | Layered abuse filter (rules + LightGBM + IsolationForest) scores every user-day before points count | A sponsor pays shelters per *verified* point |

**Headline results** (details in the notebook and [`docs/MODEL_CARD.md`](docs/MODEL_CARD.md)):

- **Adoption-speed model, validated on rescuers it never saw:** QWK 0.373, long-stay AUC 0.762, calibration error 0.018. A random split would have overstated QWK by 0.07.
- **Abuse filter:** catches 100% of known attacks while holding 0.29% of honest user-days. An attack never seen in training: 39% caught, then 94% after one review cycle. Share of sponsor money reaching fraud: 50% → 1.7%.
- **Cost:** RM0 a month for hosting and inference up to about 200,000 monthly users. Expected funds are RM337–2,729 per 1,000 users a month (5th–95th percentile, with and without a sponsor).

## Quick start

```bash
# 1. Just look at it: the site is static (models are already trained and in web/models/)
python -m http.server -d web 8000         # open http://localhost:8000

# 2. Optional API (server-side Listing Doctor, fraud scoring, ledger + settlement)
pip install -r requirements.txt
PAWSITIVE_ADMIN_TOKEN=change-me uvicorn pawsitive.api:app --port 8000

# 3. Reproduce everything (about 5 minutes on 2 CPU cores)
pip install -r requirements-dev.txt && npm install --prefix tests/js
bash scripts/get_data.sh                  # Kaggle CLI; or set PAWSITIVE_DATA=/path/to/train.csv
python scripts/train_all.py               # trains, evaluates, exports ONNX, rebuilds web/data
python -m pytest -q                       # 26 tests, including Python <-> JavaScript parity
```

Opening `web/index.html` straight from disk will not work: browsers block loading the models over `file://`. Serve the folder as above.

## Repository map

```
pawsitive/              Python package (training, evaluation, API)
  features.py           feature engineering shared with the browser (mirrored in web/js/features.js)
  listing_model.py      Model A: LightGBM adoption speed, rescuer-grouped CV, ONNX export
  advice.py             Listing Doctor: presentation what-ifs + funding goals (mirrored in web/js/doctor.js)
  engagement.py         engagement simulator + per-user-day features (mirrored in web/js/points.js)
  fraud_model.py        Model C: layered abuse filter, held-out-attack evaluation, review loop
  matching.py           Model D: online donor-pet matcher + simulation (mirrored in web/js/match.js)
  economics.py          unit economics: cost per 1k users vs Monte Carlo funds
  ledger.py             SQLite points ledger and daily settlement (sponsor pool, shelter attribution)
  api.py                FastAPI app (also serves the site)
  catalog.py            synthetic demo pets scored by the real model
web/                    the static website (deploy this folder anywhere)
  js/                   app + pages; models run with onnxruntime-web (vendored in web/vendor/ort)
  models/               ONNX models + feature spec + shared config
  data/                 demo pets, metrics, breeds, sample events CSV
scripts/                train_all.py and the individual pipeline steps; get_data.sh
notebooks/              pawsitive_end_to_end.ipynb (Kaggle notebook, executed)
models/                 trained artefacts + metrics JSON
tests/                  pytest suite; tests/js runs the browser code under Node for parity checks
docs/                   architecture, model card, business model, deployment, judges' guide, video script
media/                  cover image and screenshots for the Kaggle media gallery
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md): components, data flow, why everything runs client-side
- [Model card](docs/MODEL_CARD.md): data, validation, metrics, limitations, fairness and safety
- [Business model](docs/BUSINESS_MODEL.md): who pays, money flow, unit economics, sources
- [Data](docs/DATA.md): sources, licensing, what is real and what is synthetic
- [Deployment](docs/DEPLOYMENT.md): GitHub Pages / Cloudflare Pages / container API
- [Judges' guide](docs/JUDGES_GUIDE.md): 5-minute tour and testing on fresh inputs
- [Video script](docs/VIDEO_SCRIPT.md): ≤ 3-minute demo storyboard
- [Submission checklist](docs/SUBMISSION_CHECKLIST.md): every step to submit on Kaggle

## License

Apache-2.0 (see `LICENSE`). onnxruntime-web is MIT-licensed (see `web/vendor/ort/LICENSE`).
Pawsitive is an independent entry and is not affiliated with or endorsed by PetFinder.my.
