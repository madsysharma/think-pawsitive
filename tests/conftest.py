import sys
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore", category=UserWarning)


@pytest.fixture(scope="session")
def listing_model():
    from pawsitive.listing_model import ListingModel

    return ListingModel.load()


@pytest.fixture(scope="session")
def app_cfg():
    from pawsitive.app_config import load_app_config

    return load_app_config()


@pytest.fixture(scope="session")
def fraud_model():
    from pawsitive.fraud_model import FraudModel

    return FraudModel.load()


@pytest.fixture(scope="session")
def synthetic_listings():
    from pawsitive.data import add_rescuer_listings, make_synthetic_listings

    return add_rescuer_listings(make_synthetic_listings(800, seed=7))


@pytest.fixture
def adult_dog():
    return {"Type": 1, "Name": "puppy", "Age": 30, "Breed1": 307, "Breed2": 0, "Gender": 2,
            "Color1": 1, "Color2": 7, "Color3": 0, "MaturitySize": 2, "FurLength": 1,
            "Vaccinated": 1, "Dewormed": 1, "Sterilized": 2, "Health": 1, "Quantity": 1,
            "Fee": 150, "State": 41326, "VideoAmt": 0, "PhotoAmt": 1, "RescuerListings": 1,
            "Description": "FOUND THIS DOG NEAR MY HOUSE. VERY GOOD. PLEASE ADOPT"}
