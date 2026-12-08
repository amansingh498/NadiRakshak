from typing import Any, Optional

from app.services.health_score import STANDARDS


def classify_prs_priority(max_bod_mgl: Optional[float]) -> dict[str, Any]:
    """
    Classify a river location or stretch according to CPCB Polluted River Stretches (PRS)
    priority criteria based on maximum observed BOD (mg/L).
    """
    prs_cfg = STANDARDS.get("prs_classification", {})
    threshold = float(prs_cfg.get("polluted_bod_gt_mgl", 3.0))
    source = prs_cfg.get(
        "source",
        "CPCB Polluted River Stretches for Restoration of Water Quality (September 2025)",
    )

    if max_bod_mgl is None:
        return {
            "is_polluted": None,
            "priority_class": None,
            "label": "Unparsed / Missing BOD",
            "max_bod_mgl": None,
            "source": source,
        }

    if max_bod_mgl <= threshold:
        return {
            "is_polluted": False,
            "priority_class": None,
            "label": "Not Polluted (BOD <= 3.0 mg/L)",
            "max_bod_mgl": max_bod_mgl,
            "source": source,
        }

    if max_bod_mgl > 30.0:
        priority = "I"
    elif max_bod_mgl > 20.0:
        priority = "II"
    elif max_bod_mgl > 10.0:
        priority = "III"
    elif max_bod_mgl > 6.0:
        priority = "IV"
    else:
        priority = "V"

    return {
        "is_polluted": True,
        "priority_class": priority,
        "label": f"Priority Class {priority}",
        "max_bod_mgl": max_bod_mgl,
        "source": source,
    }
