#!/usr/bin/env bash
# Downloads PetFinder.my listing data into data/ with the Kaggle CLI (macOS / Linux / Git Bash).
# Windows PowerShell users: run scripts\get_data.ps1 instead.
#
# Before the first run:
#   1. python -m pip install kaggle
#   2. Sign in once:  python -m kaggle auth login
#      (or create a token at https://www.kaggle.com/settings/api and export KAGGLE_API_TOKEN=...)
#   3. Accept the competition rules on the Kaggle website.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data
COMP="${PAWSITIVE_COMPETITION:-petfinder-ai-fur-good}"
if python -m kaggle competitions download "$COMP" -p data/; then
  echo "Downloaded starter data for $COMP"
else
  echo "Falling back to the original PetFinder.my Adoption Prediction data"
  python -m kaggle competitions download petfinder-adoption-prediction -f train/train.csv -p data/
fi
for z in data/*.zip; do [ -e "$z" ] && unzip -o -q "$z" -d data/ && rm "$z"; done
python -c "from pawsitive.data import find_listing_table; p = find_listing_table(); print('Listing table found:', p if p else 'NONE - check the starter files and set PAWSITIVE_DATA')"
