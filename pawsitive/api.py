"""Pawsitive API (FastAPI). Optional: the website works fully without it (demo mode).

Run:  uvicorn pawsitive.api:app --port 8000      then open http://localhost:8000

Endpoints
  GET  /api/health                  liveness + model versions
  GET  /api/config                  shared cut-offs, costs and points policy
  POST /api/listing/diagnose        Listing Doctor on a fresh listing (same result as in-browser)
  POST /api/fraud/score             score a batch of engagement events (judges can post their own)
  POST /api/events                  record engagement events into the ledger
  POST /api/settle                  run the daily settlement (needs X-Admin-Token)
  GET  /api/payouts                 RM owed per shelter so far
  GET  /api/review-queue            withheld user-days awaiting review (needs X-Admin-Token)
"""

from __future__ import annotations

import os
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .advice import diagnose
from .app_config import load_app_config
from .config import MODELS_DIR, WEB_DIR
from .engagement import FEATURES, user_day_features
from .fraud_model import FraudModel
from .ledger import Ledger
from .listing_model import ListingModel

app = FastAPI(title="Pawsitive API", version=__version__)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"],
                   allow_headers=["*"])

ADMIN_TOKEN = os.environ.get("PAWSITIVE_ADMIN_TOKEN", "")
LEDGER = Ledger(os.environ.get("PAWSITIVE_DB", ":memory:"))


@lru_cache(maxsize=1)
def listing_model() -> ListingModel:
    return ListingModel.load(MODELS_DIR)


@lru_cache(maxsize=1)
def fraud_model() -> FraudModel:
    return FraudModel.load(MODELS_DIR)


@lru_cache(maxsize=1)
def app_cfg() -> dict:
    return load_app_config(MODELS_DIR)


class Listing(BaseModel):
    Type: int = Field(1, description="1 = dog, 2 = cat")
    Name: str = ""
    Age: float = Field(3, description="months")
    Breed1: int = 307
    Breed2: int = 0
    Gender: int = 1
    Color1: int = 1
    Color2: int = 0
    Color3: int = 0
    MaturitySize: int = 2
    FurLength: int = 1
    Vaccinated: int = 3
    Dewormed: int = 3
    Sterilized: int = 3
    Health: int = 1
    Quantity: int = 1
    Fee: float = 0
    State: int = 41326
    VideoAmt: int = 0
    PhotoAmt: int = 0
    Description: str = ""
    RescuerListings: int = Field(1, description="how many pets this rescuer has listed")


class Event(BaseModel):
    user_id: str
    action: str
    ts: float | None = None
    pet_id: str = ""
    shelter_id: str = ""
    dwell_s: float = 0.0
    caption: str = ""
    device_id: str = ""
    ip: str | None = None
    account_age_days: float = 0.0


class EventBatch(BaseModel):
    events: list[Event]


def _require_admin(token: str | None) -> None:
    if not ADMIN_TOKEN or token != ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="admin token required")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "version": __version__,
            "listing_features": listing_model().spec.n_features,
            "fraud_features": len(FEATURES)}


@app.get("/api/config")
def config() -> dict:
    return app_cfg()


@app.post("/api/listing/diagnose")
def diagnose_listing(listing: Listing) -> dict:
    return diagnose(listing.model_dump(), listing_model().predict_proba, app_cfg())


@app.post("/api/fraud/score")
def score_events(batch: EventBatch) -> dict:
    if not batch.events:
        raise HTTPException(400, "no events")
    rows = []
    now = time.time()
    for e in batch.events:
        d = e.model_dump()
        d["ts"] = d["ts"] if d["ts"] is not None else now
        d["ip"] = d["ip"] or "demo"
        d["device_id"] = d["device_id"] or d["user_id"]
        rows.append(d)
    F = user_day_features(pd.DataFrame(rows))
    s = fraud_model().score(F)
    out = pd.concat([F[["user_id", "day", "n_events", "points_raw"]], s], axis=1)
    return {"user_days": out.round(4).to_dict(orient="records"),
            "threshold": fraud_model().threshold}


@app.post("/api/events")
def add_events(batch: EventBatch, request: Request) -> dict:
    ip = request.client.host if request.client else "0.0.0.0"
    n = LEDGER.add_events([e.model_dump(exclude_none=True) for e in batch.events], ip=ip)
    return {"stored": n}


@app.post("/api/settle")
def settle(day: int, sponsor_pool_rm: float, x_admin_token: str | None = Header(None)) -> dict:
    _require_admin(x_admin_token)
    return LEDGER.settle_day(day, fraud_model(), sponsor_pool_rm)


@app.get("/api/payouts")
def payouts() -> list[dict]:
    return LEDGER.payouts().to_dict(orient="records")


@app.get("/api/review-queue")
def review_queue(x_admin_token: str | None = Header(None)) -> list[dict]:
    _require_admin(x_admin_token)
    return LEDGER.review_queue().to_dict(orient="records")


if Path(WEB_DIR).exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
