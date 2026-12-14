"""Pruebas del validador anti-fuga (pipeline/validate_ml.py)."""
from __future__ import annotations

import pytest

from tests.ml_fixtures import make_flows

pytest.importorskip("sklearn")

from pipeline.preprocess import preprocess_dataset  # noqa: E402
from pipeline.validate_ml import validate_processed  # noqa: E402


def _clean_result():
    df = make_flows(seed=8)
    return preprocess_dataset(
        df, test_size=0.2, split_by="episode", stratify=True, seed=42, classes="three-class"
    )


def test_clean_dataset_passes():
    result = _clean_result()
    report = validate_processed(result.train_processed, result.test_processed, result.feature_manifest)
    assert report["passed"] is True
    assert report["n_failed"] == 0


def test_extra_test_column_detected():
    result = _clean_result()
    test_df = result.test_processed.copy()
    test_df["columna_fantasma"] = 1.0

    report = validate_processed(result.train_processed, test_df, result.feature_manifest)
    assert report["passed"] is False
    failed = {c["name"] for c in report["checks"] if not c["passed"]}
    assert "no_extra_test_columns" in failed


def test_identifier_feature_detected():
    result = _clean_result()
    train_df = result.train_processed.copy()
    test_df = result.test_processed.copy()
    train_df["src_ip"] = "10.0.0.1"
    test_df["src_ip"] = "10.0.0.2"

    report = validate_processed(train_df, test_df, result.feature_manifest)
    assert report["passed"] is False
    failed = {c["name"] for c in report["checks"] if not c["passed"]}
    assert "no_identifier_features" in failed


def test_group_overlap_detected():
    result = _clean_result()
    manifest = dict(result.feature_manifest)
    manifest["split"] = dict(manifest["split"])
    manifest["split"]["group_overlap"] = 3  # fuga inyectada

    report = validate_processed(result.train_processed, result.test_processed, manifest)
    failed = {c["name"] for c in report["checks"] if not c["passed"]}
    assert "no_group_overlap" in failed
    assert report["passed"] is False


def test_absolute_time_columns_never_become_features():
    """Regresion: src2dst_first_seen_ms & co. daban fuga temporal (MCC=1.0 falso)."""
    import pandas as pd

    from pipeline.dataset_spec import is_absolute_time_col, resolve_feature_columns

    df = make_flows(seed=8).copy()
    for col in (
        "src2dst_first_seen_ms", "src2dst_last_seen_ms",
        "dst2src_first_seen_ms", "dst2src_last_seen_ms",
    ):
        df[col] = pd.Series(range(len(df)), dtype="float64") + 1.7e12

    numerical, _ = resolve_feature_columns(df)

    assert not [c for c in numerical if is_absolute_time_col(c)]
    assert "bidirectional_first_seen_ms" not in numerical
    assert is_absolute_time_col("num__src2dst_first_seen_ms")
    assert not is_absolute_time_col("num__src2dst_duration_ms")


def test_validator_flags_absolute_time_feature():
    """El validador debe fallar si un timestamp absoluto llega a las features."""
    result = _clean_result()
    train = result.train_processed.copy()
    test = result.test_processed.copy()
    train["num__src2dst_first_seen_ms"] = 1.7e12
    test["num__src2dst_first_seen_ms"] = 1.7e12

    report = validate_processed(train, test, result.feature_manifest)

    assert report["passed"] is False
    failed = {c["name"] for c in report["checks"] if not c["passed"]}
    assert "no_absolute_time_features" in failed


def test_clean_pipeline_output_has_no_absolute_time_features():
    result = _clean_result()
    report = validate_processed(result.train_processed, result.test_processed, result.feature_manifest)
    check = next(c for c in report["checks"] if c["name"] == "no_absolute_time_features")
    assert check["passed"] is True
