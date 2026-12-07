from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest


FEATURE_NAMES = ("spindle_load_pct", "vibration_mm_s", "spindle_rpm", "coolant_temp_c")
MODEL_VERSION = "cnc-iforest-v1"


def feature_vector(sample) -> dict[str, float]:
    return {
        "spindle_load_pct": float(sample.spindle_load_pct),
        "vibration_mm_s": float(sample.vibration_mm_s),
        "spindle_rpm": float(sample.spindle_rpm),
        "coolant_temp_c": float(sample.coolant_temp_c),
    }


@dataclass(frozen=True, slots=True)
class AnomalyResult:
    is_anomaly: bool
    score: float
    model_version: str
    features: dict[str, float]


class AnomalyDetector:
    def __init__(self, model: IsolationForest, model_version: str = MODEL_VERSION):
        self.model = model
        self.model_version = model_version

    @classmethod
    def train(cls, rows: Iterable[dict[str, float]], contamination: float = 0.03) -> "AnomalyDetector":
        values = [[float(row[name]) for name in FEATURE_NAMES] for row in rows]
        if len(values) < 20:
            raise ValueError("At least 20 baseline samples are required")
        model = IsolationForest(
            n_estimators=150,
            contamination=contamination,
            random_state=42,
            n_jobs=1,
        )
        model.fit(np.asarray(values, dtype=float))
        return cls(model)

    def score(self, sample) -> AnomalyResult:
        features = feature_vector(sample)
        row = np.asarray([[features[name] for name in FEATURE_NAMES]], dtype=float)
        prediction = int(self.model.predict(row)[0])
        score = float(-self.model.score_samples(row)[0])
        return AnomalyResult(prediction == -1, score, self.model_version, features)

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"version": self.model_version, "model": self.model}, target)

    @classmethod
    def load(cls, path: str | Path) -> "AnomalyDetector":
        payload = joblib.load(path)
        return cls(payload["model"], payload["version"])
