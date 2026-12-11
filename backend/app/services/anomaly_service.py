"""Statistical baseline anomaly detection for predictive intelligence."""

import math
from typing import Any
from sqlalchemy.orm import Session

from app.models.infrastructure import TelemetryMetric
from app.models.operations import Incident


def analyze_metric_anomalies(
    db: Session, org_id: str, project_id: str
) -> dict[str, Any]:
    """Analyze historical metrics using z-score statistical baselines."""
    metrics = (
        db.query(TelemetryMetric)
        .filter(
            TelemetryMetric.org_id == org_id,
            TelemetryMetric.project_id == project_id,
        )
        .order_by(TelemetryMetric.timestamp.asc())
        .all()
    )

    if not metrics:
        return {
            "status": "insufficient_data",
            "message": "No historical metrics available for statistical baseline analysis.",
            "anomalies": [],
            "data_points_analyzed": 0,
        }

    open_incidents = (
        db.query(Incident)
        .filter(
            Incident.org_id == org_id,
            Incident.project_id == project_id,
            Incident.status.in_(["OPEN", "INVESTIGATING", "IDENTIFIED", "REMEDIATION_PENDING"]),
        )
        .all()
    )
    incident_services = {
        svc for inc in open_incidents for svc in (inc.affected_services_json or [])
    }

    grouped: dict[tuple[str, str], list[TelemetryMetric]] = {}
    for m in metrics:
        grouped.setdefault((m.service_name, m.metric_name), []).append(m)

    anomalies = []
    for (service, metric_name), series in grouped.items():
        if len(series) < 5:
            continue
        values = [p.value for p in series]
        baseline_vals = values[:-1]
        latest = series[-1]
        mean = sum(baseline_vals) / len(baseline_vals)
        variance = sum((x - mean) ** 2 for x in baseline_vals) / max(len(baseline_vals), 1)
        std = math.sqrt(variance)

        z_score = (latest.value - mean) / std if std > 1e-6 else 0.0
        pct_change = ((latest.value - mean) / mean * 100.0) if abs(mean) > 1e-6 else 0.0

        if abs(z_score) >= 2.0 or (pct_change >= 45.0 and latest.value > mean):
            if service in incident_services:
                classification = "CONFIRMED_INCIDENT"
            elif abs(z_score) >= 3.0:
                classification = "OBSERVED_ANOMALY"
            elif len(series) >= 12:
                classification = "MODEL_PREDICTION"
            else:
                classification = "POTENTIAL_RISK"

            anomalies.append(
                {
                    "service_name": service,
                    "metric_name": metric_name,
                    "classification": classification,
                    "current_value": round(latest.value, 2),
                    "baseline_mean": round(mean, 2),
                    "baseline_std": round(std, 2),
                    "z_score": round(z_score, 2),
                    "pct_deviation": round(pct_change, 1),
                    "unit": latest.unit,
                    "sample_count": len(series),
                    "is_demo": latest.is_demo,
                    "timestamp": latest.timestamp.isoformat(),
                }
            )

    anomalies.sort(key=lambda a: abs(a["z_score"]), reverse=True)
    return {
        "status": "analyzed",
        "data_points_analyzed": len(metrics),
        "anomalies": anomalies,
    }
