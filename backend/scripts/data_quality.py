import json
from collections import Counter, defaultdict
from pathlib import Path

from app.ingest_regional import FILES
from app.regional import REGIONAL_DIR

ROOT = Path(__file__).resolve().parents[2]
STATUSES = ("verified", "estimated", "community_reported", "unverified", "unavailable")

def main():
    datasets = {k: json.loads((REGIONAL_DIR / v).read_text(encoding="utf-8")) for k, v in FILES.items()}
    report_path = REGIONAL_DIR / "regional_import_report.json"
    import_report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    lines = ["# Regional EV data quality", "", "Generated from repository datasets. Test fixtures are excluded.", ""]
    counts = {}
    city_totals = defaultdict(int)
    states = ("Madhya Pradesh", "Maharashtra")
    for name, rows in datasets.items():
        rows = [r for r in rows if r.get("source_name") != "test_fixture"]
        counts[name] = len(rows)
        lines += [f"## {name}", "", f"Records: **{len(rows)}**", "", "| State | Count | Verified | Unverified | Estimated | Community reported | Unavailable |", "|---|---:|---:|---:|---:|---:|---:|"]
        for state in states:
            subset = [r for r in rows if r.get("state") == state or state in (r.get("state_presence") or r.get("state_available") or [])]
            statuses = Counter(r.get("verification_status", "unverified") for r in subset)
            lines.append(f"| {state} | {len(subset)} | {statuses['verified']} | {statuses['unverified']} | {statuses['estimated']} | {statuses['community_reported']} | {statuses['unavailable']} |")
            for city, n in Counter(r.get("city") for r in subset if r.get("city")).items():
                city_totals[(state, city)] += n
        statuses = Counter(r.get("verification_status", "unverified") for r in rows)
        lines += ["", "Verification status totals: " + ", ".join(f"{s} {statuses[s]}" for s in STATUSES), ""]
        if name == "charging_stations":
            missing_connectors = sum(not r.get("connector_types") for r in rows)
            missing_power = sum(r.get("power_kw") is None for r in rows)
            missing_coordinates = sum(r.get("latitude") is None or r.get("longitude") is None for r in rows)
            lines += [f"Missing connector data: {missing_connectors}; missing power: {missing_power}; missing coordinates: {missing_coordinates}", ""]
    lines += ["## City coverage", "", "| State | City | Records |", "|---|---|---:|"]
    for (state, city), n in sorted(city_totals.items()): lines.append(f"| {state} | {city} | {n} |")
    lines += ["", "## Shortfalls", ""]
    targets = (("ev_specs", 10, "verified models"), ("ev_dealers", 20, "dealers"), ("charging_stations", 30, "stations"))
    for dataset, minimum, label in targets:
        verified = sum(1 for r in datasets[dataset] if r.get("verification_status") == "verified" and r.get("source_name") != "test_fixture")
        community = sum(1 for r in datasets[dataset] if r.get("verification_status") == "community_reported" and r.get("source_name") != "test_fixture")
        deficit = max(0, minimum - verified)
        extra = f" Community-reported records: {community} (not counted as verified)." if community else ""
        lines.append(f"- {label}: {verified} verified; shortfall {deficit} against minimum {minimum} (do not pad).{extra}")
    for state in states:
        cities = {c for (s, c) in city_totals if s == state}
        lines.append(f"- {state}: {len(cities)} cities represented; shortfall {max(0, 5-len(cities))} against 5.")
        if not any(r.get("state") == state for r in datasets["ev_government_sources"]): lines.append(f"- {state}: no government source directory record yet.")
        ranked = sorted(((n, city) for (s, city), n in city_totals.items() if s == state), reverse=True)[:3]
        lines.append(f"- Strongest coverage in {state}: " + (", ".join(f"{city} ({n})" for n, city in ranked) if ranked else "none yet"))
    lines.append(f"- Rejected by scope: {len(import_report.get('rejected', []))}; duplicate records: {import_report.get('duplicates', 0)}.")
    text = "\n".join(lines) + "\n"
    out = ROOT / "DATA_QUALITY.md"
    out.write_text(text, encoding="utf-8")
    print(text)

if __name__ == "__main__": main()
