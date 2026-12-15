"""Run the whole pipeline in order (about 5 minutes on 2 CPU cores).

Usage:  python scripts/train_all.py [--quick]
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = ["train_listing_model.py", "train_fraud_model.py", "evaluate_product.py", "build_web_data.py"]

if __name__ == "__main__":
    extra = sys.argv[1:]
    for step in STEPS:
        print(f"\n=== {step} ===", flush=True)
        args = [sys.executable, str(HERE / step)] + (extra if step == "train_listing_model.py" else [])
        subprocess.run(args, check=True)
    print("\nAll done. Serve the site with:  python -m http.server -d web 8000")
