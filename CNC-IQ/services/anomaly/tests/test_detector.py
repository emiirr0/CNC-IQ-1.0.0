from cnciq_anomaly.detector import AnomalyDetector, feature_vector
from cnciq_anomaly.training_data import baseline_rows


def test_feature_extraction_and_model_save_load(tmp_path):
    rows = baseline_rows(120)
    detector = AnomalyDetector.train(rows)
    model_path = tmp_path / "baseline.joblib"
    detector.save(model_path)
    loaded = AnomalyDetector.load(model_path)
    result = loaded.score(
        type(
            "Sample",
            (),
            {"spindle_load_pct": 60, "vibration_mm_s": 1.2, "spindle_rpm": 1450, "coolant_temp_c": 22},
        )()
    )
    assert result.model_version == "cnc-iforest-v1"
    assert result.features["spindle_rpm"] == 1450


def test_training_requires_minimum_baseline_size():
    try:
        AnomalyDetector.train(baseline_rows(10))
    except ValueError as exc:
        assert "20 baseline" in str(exc)
    else:
        raise AssertionError("small baselines should be rejected")
