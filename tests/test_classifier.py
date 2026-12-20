"""Unit tests for classifier.py (feature building, batch prediction, disagreement)."""

import os
import sys
from types import SimpleNamespace

import pandas as pd

# Allow importing project modules from the repo root regardless of how pytest is run.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from classifier import (
    DEFAULT_FLAG,
    DEFAULT_PROTOCOL,
    DEFAULT_SERVICE,
    MODEL_FEATURE_COLUMNS,
    build_feature_row,
    classify_csv_rows,
    load_model,
    models_disagree,
    predict_batch,
    predict_one,
)
from expert_system import DEMO_LOGS


def test_build_feature_row_has_41_columns_and_defaults():
    """build_feature_row must return all 41 NSL-KDD columns with expected defaults."""
    row = build_feature_row(DEMO_LOGS["DoS flood"])

    assert list(row.keys()) == MODEL_FEATURE_COLUMNS
    assert len(row) == 41
    # Check the 3 fixed text defaults used by the model.
    assert row["protocol_type"] == DEFAULT_PROTOCOL
    assert row["service"] == DEFAULT_SERVICE
    assert row["flag"] == DEFAULT_FLAG
    # Check values copied from the DoS flood demo log.
    assert row["count"] == 250
    assert row["srv_count"] == 250
    assert row["serror_rate"] == 0.9
    # Unsupplied numeric NSL-KDD features must default to 0.
    assert row["land"] == 0
    assert row["dst_host_count"] == 0


def test_models_disagree_both_directions():
    """models_disagree must catch disagreement in both directions and ignore agreement."""
    # Rules say Normal, ML model predicts an attack.
    assert models_disagree("Normal", "DoS") is True
    assert models_disagree("Normal", "Probe") is True

    # Rules say attack, ML model predicts Normal.
    assert models_disagree("DoS — Denial of Service flood", "Normal") is True
    assert models_disagree("R2L — Brute Force login attack", "Normal") is True

    # Rules and ML model predict different attack types.
    assert models_disagree("R2L — Brute Force login attack", "Probe") is True

    # Rules and ML model agree (case-insensitive).
    assert models_disagree("Normal", "Normal") is False
    assert models_disagree("DoS — Denial of Service flood", "DoS") is False
    assert models_disagree("Probe — Port / service scanning", "Probe") is False
    assert models_disagree("U2R — Privilege Escalation", "U2R") is False

    # Rules-only mode (no model prediction) is not a disagreement.
    assert models_disagree("Normal", None) is False


def test_predict_batch_runs_in_one_model_call():
    """predict_batch must call model.predict_proba exactly ONCE for all rows."""
    csv_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_logs.csv")
    df = pd.read_csv(csv_path)

    # Track how many times predict_proba is called and how many rows it receives.
    call_row_counts = []

    def fake_predict_proba(features_df):
        call_row_counts.append(len(features_df))
        # Confirm the DataFrame sent to the model has all 41 columns in order.
        assert list(features_df.columns) == MODEL_FEATURE_COLUMNS
        return [[0.15, 0.85] for _ in range(len(features_df))]

    fake_model = SimpleNamespace(
        classes_=["Normal", "DoS"],
        predict_proba=fake_predict_proba,
    )

    results = predict_batch(fake_model, df)

    assert call_row_counts == [len(df)]
    assert len(results) == len(df)
    assert results[0] == ("DoS", 0.85)


def test_predict_batch_matches_predict_one_on_real_model():
    """When model.pkl is present, batch predictions must match single predictions."""
    repo_root = os.path.dirname(os.path.dirname(__file__))
    model_path = os.path.join(repo_root, "model.pkl")
    model = load_model(model_path)
    if model is None:
        return

    df = pd.read_csv(os.path.join(repo_root, "sample_logs.csv"))
    batch_results = predict_batch(model, df)

    assert len(batch_results) == len(df)
    for index, (_, row) in enumerate(df.iterrows()):
        single_result = predict_one(model, row.to_dict())
        label, confidence = batch_results[index]
        assert label == single_result[0]
        assert abs(confidence - single_result[1]) < 1e-9
        assert label in list(model.classes_)
        assert 0.0 <= confidence <= 1.0


def test_missing_model_falls_back_cleanly():
    """Missing model file must return None and keep predictions safe in rules-only mode."""
    assert load_model("this_model_file_does_not_exist.pkl") is None
    assert predict_one(None, DEMO_LOGS["Normal office user"]) == (None, None)

    csv_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_logs.csv")
    df = pd.read_csv(csv_path)
    assert predict_batch(None, df) == [(None, None)] * len(df)


def test_classify_csv_rows_sample_logs_and_columns():
    """classify_csv_rows must classify all 4 sample_logs.csv rows and flag disagreements."""
    repo_root = os.path.dirname(os.path.dirname(__file__))
    df = pd.read_csv(os.path.join(repo_root, "sample_logs.csv"))
    model = load_model(os.path.join(repo_root, "model.pkl"))

    results_df = classify_csv_rows(df, model)

    expected_columns = [
        "name",
        "incident",
        "severity",
        "model_label",
        "confidence",
        "disagreement",
        "why",
        "recommended_action",
    ]
    assert list(results_df.columns) == expected_columns
    assert len(results_df) == 4
    assert results_df.loc[0, "incident"] == "Normal"
    assert results_df.loc[0, "severity"] == "Low"
    assert results_df.loc[1, "incident"].startswith("R2L")
    assert results_df.loc[1, "severity"] == "High"
    assert results_df.loc[2, "incident"].startswith("DoS")
    assert results_df.loc[2, "severity"] == "Critical"
    assert results_df.loc[3, "incident"].startswith("Probe")
    assert results_df.loc[3, "severity"] == "Medium"


def test_classify_csv_rows_rules_only_mode():
    """classify_csv_rows must work cleanly when model is None."""
    repo_root = os.path.dirname(os.path.dirname(__file__))
    df = pd.read_csv(os.path.join(repo_root, "sample_logs.csv"))

    results_df = classify_csv_rows(df, None)

    assert len(results_df) == 4
    assert list(results_df["model_label"]) == ["Rules only"] * 4
    assert list(results_df["confidence"]) == ["N/A"] * 4
    assert list(results_df["disagreement"]) == ["N/A"] * 4


def test_classify_csv_rows_flags_disagreement_in_one_batch_call():
    """classify_csv_rows must call model.predict_proba once and flag both disagreement directions."""
    repo_root = os.path.dirname(os.path.dirname(__file__))
    df = pd.read_csv(os.path.join(repo_root, "sample_logs.csv"))
    calls = []

    def fake_predict_proba(features_df):
        calls.append(len(features_df))
        # Row 0 (Normal rule) -> model says DoS (disagree)
        # Row 1 (R2L rule) -> model says R2L (agree)
        # Row 2 (DoS rule) -> model says Normal (disagree)
        # Row 3 (Probe rule) -> model says Probe (agree)
        return [
            [0.90, 0.10, 0.00, 0.00],
            [0.00, 0.05, 0.05, 0.90],
            [0.05, 0.95, 0.00, 0.00],
            [0.00, 0.10, 0.90, 0.00],
        ]

    fake_model = SimpleNamespace(
        classes_=["DoS", "Normal", "Probe", "R2L"],
        predict_proba=fake_predict_proba,
    )

    results_df = classify_csv_rows(df, fake_model)

    assert calls == [4]
    assert results_df.loc[0, "disagreement"] == "Yes — rule decides"
    assert results_df.loc[1, "disagreement"] == "No"
    assert results_df.loc[2, "disagreement"] == "Yes — rule decides"
    assert results_df.loc[3, "disagreement"] == "No"


def test_corrupt_and_invalid_model_files_return_none(tmp_path):
    """A corrupt file or a pickle without predict_proba/classes_ must return None."""
    import joblib

    corrupt_path = tmp_path / "corrupt.pkl"
    corrupt_path.write_text("not a real pickle file", encoding="utf-8")
    assert load_model(str(corrupt_path)) is None

    wrong_obj_path = tmp_path / "wrong_object.pkl"
    joblib.dump({"not": "a model"}, str(wrong_obj_path))
    assert load_model(str(wrong_obj_path)) is None
