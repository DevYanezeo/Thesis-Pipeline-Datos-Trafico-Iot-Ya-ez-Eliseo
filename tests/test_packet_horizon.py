"""Horizonte de primeros N paquetes: ninguna columna puede ver más allá de N."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from pipeline.dataset_spec import resolve_feature_columns
from pipeline.early_packets import apply_full_flow_metadata
from pipeline.horizon import horizon_violations


def test_full_flow_mode():
    flows = pd.DataFrame({"bidirectional_packets": [5, 100, 3]})
    out = apply_full_flow_metadata(flows)
    assert (out["extraction_mode"] == "full_flow").all()
    assert out["packet_horizon_n"].isna().all()
    assert out["used_packet_count"].tolist() == [5, 100, 3]


def test_full_flow_counts_are_not_features():
    flows = pd.DataFrame({
        "bidirectional_packets": [4], "original_flow_packet_count": [806], "used_packet_count": [4],
    })
    assert resolve_feature_columns(flows)[0] == ["bidirectional_packets"]


def test_violations_detect_full_flow_values():
    flows = pd.DataFrame({
        "packet_horizon_n": [4], "bidirectional_packets": [4],
        "src2dst_packets": [170], "bidirectional_ack_packets": [340],
    })
    assert horizon_violations(flows) == ["src2dst_packets", "bidirectional_ack_packets"]
    assert horizon_violations(flows.assign(packet_horizon_n=None)) == []


def test_horizon_statistics_come_only_from_first_packets(tmp_path: Path):
    """PCAP sintético: los paquetes 4 en adelante son grandes y no deben aparecer."""
    pytest.importorskip("nfstream")
    scapy = pytest.importorskip("scapy.all")
    from pipeline.extract import extract_flows

    packets = []
    for i, size in enumerate([10, 20, 30, 900, 900, 900]):
        src, dst, sport, dport = "10.0.0.1", "10.0.0.2", 5000, 6000
        if i % 2:
            src, dst, sport, dport = dst, src, dport, sport
        packet = scapy.Ether() / scapy.IP(src=src, dst=dst) / scapy.UDP(sport=sport, dport=dport)
        packet = packet / scapy.Raw(b"x" * (size + 18))
        packet.time = 1_700_000_000 + i * 0.1 + (5 if i >= 3 else 0)
        packets.append(packet)
    pcap = tmp_path / "six.pcap"
    scapy.wrpcap(str(pcap), packets)

    full = extract_flows(pcap).iloc[0]
    early = extract_flows(pcap, 3).iloc[0]

    assert (full.bidirectional_packets, early.bidirectional_packets) == (6, 3)
    assert early.src2dst_packets + early.dst2src_packets == 3
    assert early.bidirectional_max_ps < full.bidirectional_max_ps
    assert early.bidirectional_duration_ms < 1000 < full.bidirectional_duration_ms
    assert early.bidirectional_bytes == sum(len(p) for p in packets[:3])
    assert early.original_flow_packet_count == 6
