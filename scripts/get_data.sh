#!/usr/bin/env bash
# Downloads PetFinder.my listing data into data/ with the Kaggle CLI.
# Needs ~/.kaggle/kaggle.json (Kaggle > Settings > Create New Token) and accepted competition rules.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data
COMP="${PAWSITIVE_COMPETITION:-petfinder-ai-fur-good}"
if kaggle competitions download -c "$COMP" -p data/; then
  echo "Downloaded starter data for $COMP"
else
  echo "Falling back to the original PetFinder.my Adoption Prediction data"
  kaggle competitions download -c petfinder-adoption-prediction -f train/train.csv -p data/
fi
for z in data/*.zip; do [ -e "$z" ] && unzip -o -q "$z" -d data/ && rm "$z"; done
python - <<'PY'
from pawsitive.data import find_listing_table
p = find_listing_table()
print("Listing table found:", p if p else "NONE - check the starter files and set PAWSITIVE_DATA")
PY
