import json
from pathlib import Path

import pytest

from pipeline.ingest import ingest

FIXTURE_JSON = Path(__file__).resolve().parents[1] / "fixtures" / "upstream-run-00" / "metadata.json"


def _pcap(tmp_path: Path) -> Path:
    p = tmp_path / "capture.pcap"
    p.write_bytes(b"\x00\x01")
    return p


def test_ingest_json_columns(tmp_path: Path):
    result = ingest(_pcap(tmp_path), FIXTURE_JSON)

    assert result.metadata_format == "json"
    assert len(result.metadata) >= 1
    assert "_ts_parsed" in result.metadata.columns
    assert result.metadata["event_kind"].isin(["attack", "benign"]).all()


def test_ingest_rejects_csv_metadata(tmp_path: Path):
    """El contrato oficial es PCAP + JSON: un CSV de metadatos se rechaza."""
    csv_path = tmp_path / "events.csv"
    csv_path.write_text("absolute_timestamp,event_kind\n", encoding="utf-8")

    with pytest.raises(ValueError, match="no se acepta CSV"):
        ingest(_pcap(tmp_path), csv_path)


def test_ingest_missing_pcap_raises():
    with pytest.raises(FileNotFoundError):
        ingest("/nonexistent.pcap", FIXTURE_JSON)
