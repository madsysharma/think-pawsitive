# Data: what is real, what is synthetic, and where it comes from

| Data | Real or synthetic | Used for | In this repository? |
|---|---|---|---|
| PetFinder.my listing table (14,993 listings, `AdoptionSpeed` target) | **Real** | training and validating Model A | **No.** Download it (see below) |
| `data/breed_labels.csv`, `data/color_labels.csv` | Real lookup tables (breed and colour names) | form drop-downs, display names, breed frequency feature | Yes (small label files) |
| Engagement events (670,903 events, 6 user families) | **Synthetic**, from `pawsitive/engagement.py` | training and evaluating the abuse filter | Generated on the fly (seeded) |
| Donor preferences | **Synthetic**, from `pawsitive/matching.py` | evaluating Sponsor Match | Generated on the fly (seeded) |
| Demo pets on the website (`web/data/demo_pets.json`) | **Synthetic** names, descriptions and shelters; attributes sampled from the real distribution; risk and goals are real model outputs | the live demo | Yes |
| `data/sample/sample_events.csv` (also `web/data/sample_events.csv`) | Synthetic event log (humans, a bot, a click farm, point farmers) | judges' "fresh input" test for the Fraud Lab | Yes |
| Vet prices | Real published prices (SPCA Selangor) | funding goals | In `pawsitive/config.py` |
| Daily care cost, economic ranges | **Assumptions** | funding goals, unit economics | In `pawsitive/config.py` and `pawsitive/economics.py` |

## Getting the listing data

**On Kaggle.** Attach the competition's starter dataset to the notebook. The loader automatically finds any `train.csv` under `/kaggle/input` that has an `AdoptionSpeed` column. If the starter files use different names, set `PAWSITIVE_DATA` to the right path.

**Locally.** Install the Kaggle CLI, sign in once, and accept the competition rules on the Kaggle website. Signing in opens a browser window; if you prefer a token, create one at kaggle.com/settings/api and put it in the `KAGGLE_API_TOKEN` variable instead.

```bash
# macOS / Linux
python -m pip install kaggle
python -m kaggle auth login
bash scripts/get_data.sh
```

```powershell
# Windows PowerShell
python -m pip install kaggle
python -m kaggle auth login
.\scripts\get_data.ps1
```

If PowerShell refuses to run the script because "running scripts is disabled", run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in the same window and try again.

Both scripts try the AI Fur Good starter data first. If that fails, they fall back to `train/train.csv` from the original PetFinder.my Adoption Prediction competition (you must have accepted that competition's rules on Kaggle). They extract any zip files into `data/`.

**Using a copy you already have.** Point `PAWSITIVE_DATA` at any copy of the table:

```bash
# macOS / Linux
export PAWSITIVE_DATA=/path/to/train.csv
```

```powershell
# Windows PowerShell (lasts until you close the window)
$env:PAWSITIVE_DATA = "C:\path\to\train.csv"
```

**Offline / CI.** With no data present, the loader uses a clearly labelled synthetic table so that the tests run. Metrics on it are meaningless, and the notebook refuses to continue on synthetic data.

## Why the raw listings are not redistributed

- The listing table belongs to PetFinder.my and is distributed through Kaggle under its competition rules.
- Real descriptions can contain rescuers' personal details.
- The competition forbids scraping or querying the live PetFinder.my site, and Think Pawsitive does neither.

So the repository ships only trained models and aggregate statistics: breed frequencies and score quantiles. The public demo shows synthetic pets.

## Check the starter data when it is released

The models were built on the PetFinder.my adoption table schema. If the AI Fur Good starter data adds fields (for example photo files or newer listings), the following points apply:

- Retrain with `python scripts/train_all.py`. Nothing in the pipeline depends on the 2019 snapshot specifically.
- If the starter data uses different column names, map them to the names in `pawsitive/features.py::LISTING_FIELDS`.
- If photos are provided, a small image model could replace the photo-count proxy. It would be an add-on to Model A, kept small enough for the browser.
