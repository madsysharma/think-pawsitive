.PHONY: install data train test serve api docker notebook

install:            ## Python deps for training, notebook and tests
	pip install -r requirements-dev.txt
	npm install --prefix tests/js

data:               ## Download the PetFinder.my data with the Kaggle CLI
	bash scripts/get_data.sh

train:              ## Retrain every model and rebuild web/ data (about 5 min on 2 CPU cores)
	python scripts/train_all.py

test:
	python -m pytest -q

serve:              ## Static site only (all AI runs in the browser)
	python -m http.server -d web 8000

api:                ## Site + optional API (ledger, settlement, server-side scoring)
	uvicorn pawsitive.api:app --reload --port 8000

notebook:           ## Re-execute the end-to-end notebook in place
	jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=1800 notebooks/pawsitive_end_to_end.ipynb

docker:
	docker build -t pawsitive . && docker run -p 7860:7860 -e pawsitive_ADMIN_TOKEN=change-me pawsitive
