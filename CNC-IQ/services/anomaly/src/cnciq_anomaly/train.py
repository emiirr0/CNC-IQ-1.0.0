from __future__ import annotations

import argparse
import random

from .detector import AnomalyDetector
from .training_data import baseline_rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Train the baseline anomaly model from simulator data")
    parser.add_argument("--output", default="models/iforest.joblib")
    parser.add_argument("--samples", type=int, default=1000)
    args = parser.parse_args()
    if args.samples < 20:
        parser.error("--samples must be at least 20")
    random.seed(51)
    detector = AnomalyDetector.train(baseline_rows(args.samples))
    detector.save(args.output)
    print(f"Saved {detector.model_version} baseline from {args.samples} simulator samples to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
