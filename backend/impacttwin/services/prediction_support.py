"""Expose candidate evaluation separately from a live laboratory forecast."""

import json
from pathlib import Path

from ..config import settings


def lab_prediction_support(nodes):
    reasons = ["No calibrated transfer from GNNet simulator outcomes to FRR lab measurements."]
    if not 25 <= nodes <= 50:
        reasons.insert(0, f"This lab has {nodes} routers. The GNNet training domain contains 25–50 nodes.")
    evidence_path = Path(settings.gnnet_development_evidence)
    evaluation = None
    try:
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        evidence = {}
    if (isinstance(evidence, dict) and evidence.get("split") == "official_validation"
            and evidence.get("lab_transfer_validated") is False and isinstance(evidence.get("targets"), dict)):
        evaluation = evidence["targets"]
    return {"status": "abstained", "reasons": reasons, "simulator_development": evaluation,
            "lab_prediction": None, "lab_interval": None}
