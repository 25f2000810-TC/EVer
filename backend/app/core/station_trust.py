"""Transparent confidence scoring for listed charging infrastructure."""
from datetime import datetime, timezone


WEIGHTS = {
    "verification_recency": 0.30,
    "positive_confirmation_ratio": 0.25,
    "report_agreement": 0.20,
    "official_data_confidence": 0.15,
    "evidence_quality": 0.10,
}


def _utc(value):
    if value is None: return datetime.min.replace(tzinfo=timezone.utc)
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _recency_score(verified_at, now, cfg):
    if not verified_at:
        return 0.0
    if verified_at.tzinfo is None:
        verified_at = verified_at.replace(tzinfo=timezone.utc)
    days = max(0.0, (now - verified_at).total_seconds() / 86400)
    recent_days = float(cfg.get("recent_days", 3))
    aging_days = float(cfg.get("aging_days", 7))
    very_recent_hours = float(cfg.get("very_recent_hours", 24))
    if days <= very_recent_hours / 24: return 1.0
    if days <= recent_days: return 0.75
    if days <= aging_days: return 0.4
    return max(0.0, 0.4 * (1 - (days - aging_days) / max(1.0, 30 - aging_days)))


def station_trust(station, reports=(), verifications=(), cfg=None, now=None):
    cfg = cfg or {}
    now = now or datetime.now(timezone.utc)
    weights = {**WEIGHTS, **(cfg.get("station_trust", {}).get("weights") or {})}
    total_weight = sum(max(0.0, float(v)) for v in weights.values()) or 1.0
    reviewed = [r for r in reports if r.review_status in ("confirmed", "rejected")]
    confirmed = [r for r in reviewed if r.review_status == "confirmed"]
    positive_reporters = {r.reporter_id for r in confirmed if r.reported_status == "working" and r.reporter_id is not None}
    negative_rows = [r for r in confirmed if r.reported_status in ("out_of_service", "non_existent", "temporarily_closed", "permanently_closed", "connector_unavailable")]
    negative_reporters = {r.reporter_id for r in negative_rows if r.reporter_id is not None}
    positives = len(positive_reporters)
    negatives = len(negative_reporters)
    latest_check = max(verifications, key=lambda item: _utc(item.verified_at), default=None)
    if latest_check and latest_check.verification_result == "operational": positives += 1
    elif latest_check and latest_check.verification_result in ("out_of_service", "non_existent", "temporarily_closed", "permanently_closed"): negatives += 1
    ratio = positives / (positives + negatives) if positives + negatives else 0.0
    agreement = max(positives, negatives) / (positives + negatives) if positives + negatives else 0.0
    source = (station.source or "").casefold()
    source_score = 0.8 if source in ("ocm", "osm", "govt_dataset") else 0.0
    checks = sorted(verifications, key=lambda item: _utc(item.verified_at), reverse=True)
    latest = checks[0] if checks else None
    verified_at = latest.verified_at if latest else (station.last_verified_at if source != "seed" else None)
    trust_cfg = cfg.get("station_trust", {})
    recency = _recency_score(verified_at, now, trust_cfg)
    official = source_score if source != "seed" else 0.0
    evidence_values = [1.0 if r.evidence_url else 0.0 for r in confirmed]
    if latest_check: evidence_values.append(float(latest_check.confidence))
    evidence = sum(evidence_values) / len(evidence_values) if evidence_values else 0.0
    factors = {
        "verification_recency": recency,
        "positive_confirmation_ratio": ratio,
        "report_agreement": agreement,
        "official_data_confidence": official,
        "evidence_quality": evidence,
    }
    score = round(100 * sum(max(0.0, float(weights.get(k, 0))) * value for k, value in factors.items()) / total_weight, 1)
    age_days = None
    if verified_at:
        at = verified_at if verified_at.tzinfo else verified_at.replace(tzinfo=timezone.utc)
        age_days = max(0.0, (now - at).total_seconds() / 86400)

    verified_result = latest.verification_result if latest else None
    nonexistent_reporters = {r.reporter_id for r in negative_rows if r.reported_status == "non_existent" and r.reporter_id is not None}
    closure_reporters = {r.reporter_id for r in negative_rows if r.reported_status in ("out_of_service", "temporarily_closed", "permanently_closed") and r.reporter_id is not None}
    if verified_result == "non_existent" or len(nonexistent_reporters) >= 2: status = "REPORTED_NON_EXISTENT"
    elif verified_result == "permanently_closed": status = "REPORTED_OUT_OF_SERVICE"
    elif verified_result == "out_of_service" or len(closure_reporters) >= 2: status = "REPORTED_OUT_OF_SERVICE"
    elif verified_result == "temporarily_closed": status = "TEMPORARILY_CLOSED"
    elif verified_result == "operational" and age_days is not None and age_days <= float(cfg.get("station_trust", {}).get("requires_reverification_days", 7)) and (not latest.expiry_at or _utc(latest.expiry_at) >= now):
        status = "VERIFIED_OPERATIONAL"
    else:
        status = "UNVERIFIED"
    freshness = "unknown" if age_days is None else "very_recent" if age_days <= 1 else "recent" if age_days <= 3 else "aging" if age_days <= 7 else "stale"
    return {
        "trust_score": score,
        "trust_band": "high" if score >= 80 else "moderate" if score >= 60 else "low" if score >= 40 else "very_low",
        "verification_status": status,
        "last_verified_at": verified_at,
        "verification_freshness": freshness,
        "report_count": len(reports),
        "recent_report_count": sum(1 for r in reports if (now - (r.created_at if r.created_at.tzinfo else r.created_at.replace(tzinfo=timezone.utc))).days <= 30),
        "positive_confirmations": positives,
        "negative_reports": negatives,
        "score_factors": factors,
        "is_operational_guarantee": False,
    }
