"""Nombres de columnas NFStream (desde el paquete instalado o esquema de referencia)."""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[1]
_REF_PARQUET = _REPO_ROOT / "fixtures/upstream-run-00/output/flows_n5.parquet"


@lru_cache(maxsize=1)
def nfstream_flow_columns() -> tuple[str, ...]:
    """Columnas del objeto Flow de NFStream; sin inventar nombres."""
    try:
        from nfstream.flow import NFlow

        cols = [
            slot
            for slot in NFlow.__slots__
            if slot and not slot.startswith("_") and slot != "udps"
        ]
        if cols:
            return tuple(cols)
    except ImportError:
        logger.debug("nfstream no instalado; se usará parquet de referencia si existe")

    if _REF_PARQUET.is_file():
        try:
            import pandas as pd

            df = pd.read_parquet(_REF_PARQUET)
            # Solo columnas propias de NFStream (excluye derivadas del pipeline en el fixture).
            from pipeline.column_policy import PIPELINE_DERIVED_COLUMNS

            raw = [c for c in df.columns if c not in PIPELINE_DERIVED_COLUMNS]
            if raw:
                return tuple(raw)
        except Exception as exc:
            logger.warning("No se pudo leer esquema de referencia %s: %s", _REF_PARQUET, exc)

    return ()


def nfstream_column_name_set() -> frozenset[str]:
    return frozenset(nfstream_flow_columns())