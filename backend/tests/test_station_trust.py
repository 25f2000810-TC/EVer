from datetime import datetime, timezone
from types import SimpleNamespace

from app.core.station_trust import station_trust


def row(**values):
    defaults = dict(source="govt_dataset", last_verified_at=None)
    defaults.update(values)
    return SimpleNamespace(**defaults)


def report(status, reporter, review="confirmed", evidence=None):
    return SimpleNamespace(
        reported_status=status, reporter_id=reporter, review_status=review,
        evidence_url=evidence, created_at=datetime.now(timezone.utc),
    )


def verification(result="operational", confidence=0.9, days_ago=0, expiry=None):
    from datetime import timedelta
    return SimpleNamespace(
        verification_result=result,
        verified_at=datetime.now(timezone.utc) - timedelta(days=days_ago),
        expiry_at=expiry, confidence=confidence,
    )


def test_directory_listing_without_verification_is_explicitly_unverified():
    result = station_trust(row(), cfg={}, now=datetime.now(timezone.utc))
    assert result["verification_status"] == "UNVERIFIED"
    assert result["verification_freshness"] == "unknown"
    assert result["is_operational_guarantee"] is False


def test_fresh_operational_verification_raises_trust_and_status():
    unverified = station_trust(row(), now=datetime.now(timezone.utc))
    checked = station_trust(row(), verifications=[verification()], now=datetime.now(timezone.utc))
    assert checked["verification_status"] == "VERIFIED_OPERATIONAL"
    assert checked["trust_score"] > unverified["trust_score"]
    assert checked["last_verified_at"] is not None


def test_expired_or_stale_verification_does_not_remain_verified():
    result = station_trust(row(), verifications=[verification(days_ago=10)], now=datetime.now(timezone.utc))
    assert result["verification_status"] == "UNVERIFIED"
    assert result["verification_freshness"] == "stale"


def test_two_independent_confirmed_nonexistent_reports_flag_listing():
    result = station_trust(row(), reports=[report("non_existent", 11), report("non_existent", 22)])
    assert result["verification_status"] == "REPORTED_NON_EXISTENT"
    assert result["negative_reports"] == 2


def test_pending_reports_do_not_change_status_or_score():
    baseline = station_trust(row())
    pending = station_trust(row(), reports=[report("out_of_service", 11, review="pending")])
    assert pending["verification_status"] == baseline["verification_status"]
    assert pending["trust_score"] == baseline["trust_score"]
    assert pending["report_count"] == 1
