from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .config import SNAPSHOTS_DIR
from .schemas import AnalysisResponse, PipelineStep


def _snapshot_path(sample_id: str) -> Path:
    safe_id = "".join(c for c in sample_id if c.isalnum() or c in {"_", "-"}).lower()
    return SNAPSHOTS_DIR / f"{safe_id}.json"


def list_snapshots() -> list[dict]:
    items: list[dict] = []
    if not SNAPSHOTS_DIR.exists():
        return items
    for p in sorted(SNAPSHOTS_DIR.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            items.append(
                {
                    "sample_id": p.stem,
                    "company_name": data.get("company_name"),
                    "ticker": data.get("ticker"),
                    "market": data.get("market"),
                    "snapshot_saved_at": data.get("snapshot_saved_at") or data.get("generated_at"),
                }
            )
        except Exception:
            continue
    return items


def save_snapshot(analysis: AnalysisResponse, sample_id: Optional[str] = None) -> Path:
    target_id = sample_id or analysis.sample_id or analysis.ticker.lower().replace(".", "_")
    path = _snapshot_path(target_id)
    now_iso = datetime.now(timezone.utc).isoformat()
    payload = analysis.model_dump()
    payload["snapshot_saved_at"] = now_iso
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def load_snapshot(sample_id: str, reason: str = "Live API unavailable") -> Optional[AnalysisResponse]:
    path = _snapshot_path(sample_id)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        analysis = AnalysisResponse.model_validate(data)
        analysis.is_fallback_snapshot = True
        analysis.snapshot_saved_at = data.get("snapshot_saved_at") or data.get("generated_at")
        analysis.pipeline_trace.append(
            PipelineStep(
                step="Offline Fallback Snapshot",
                tool="Verified Local Snapshot",
                model="cached-snapshot",
                latency_ms=1,
                status="fallback",
                detail=f"Served saved verified snapshot ({reason}). Re-run online when connectivity/quota returns.",
            )
        )
        return analysis
    except Exception:
        return None
