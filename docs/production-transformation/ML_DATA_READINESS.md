# ML data readiness — EVer

## Status

**No production-trained model is claimed by this milestone.** The repository inspection did not establish a validated longitudinal training dataset, trusted outcome labels or measured model performance. The first ML milestone is data discovery and shadow-mode contract design, not model deployment.

## Candidate datasets and minimum fields

| Dataset | Useful fields | Required quality |
|---|---|---|
| Trip/route | Trip ID, vehicle ID, start/end time, route geometry/distance, duration | Unique trips, consistent units, valid timestamps |
| Vehicle | Vehicle model/variant, battery capacity, rated consumption, payload capacity | Source and specification version |
| Payload | Payload mass and measurement time | Known units and provenance |
| Telemetry | SoC, pack voltage/current, speed, odometer, temperature | Timestamped samples, device/source identity, missingness |
| Charging | Session start/end, energy delivered, power trace, connector, station | Metered kWh distinguished from estimates |
| Context | Elevation, weather, traffic, auxiliary loads | Time/location alignment and source provenance |
| Station outcome | Attempted arrival, access success, connector success, energy delivered, outage reason | Verified outcome labels, not only community reports |
| Battery health | BMS SoH, capacity tests, temperature history, throughput, service outcomes | Longitudinal records and measurement method |

## Trip energy target definition

Preferred target is measured trip battery energy in kWh, derived from validated pack telemetry or trusted BMS trip summaries. Record whether the target is battery-side or charger-meter-side energy; do not mix them without explicit efficiency conversion.

A candidate feature row should include:
- trip and vehicle identifiers (kept out of model features when they would leak target identity);
- trip time window and vehicle segment;
- distance, elevation gain/loss and route profile;
- payload, speed distribution and stop/idle behavior;
- ambient and battery temperature where available;
- HVAC/auxiliary load indicators where available;
- data-quality and source flags.

## Leakage and validation controls

- Split by time and by vehicle; do not randomly split adjacent telemetry windows from the same trip across train and test.
- Keep a final temporal holdout and report performance by vehicle class, route type, payload band and season.
- Fit preprocessing only on training data.
- Deduplicate trips and detect impossible SoC/energy changes.
- Keep missingness indicators and document imputation.
- Compare to a transparent baseline and current physics estimate.
- Report MAE, RMSE, bias, interval coverage and segment-level error.
- Use prediction intervals; do not turn a point estimate into a false certainty.
- Check out-of-distribution inputs and fall back to the physics estimate.

## Model release gates

1. **Data gate:** source permissions, units, quality and target definition reviewed.
2. **Baseline gate:** baseline trained/evaluated on a leakage-safe split.
3. **Model gate:** ML beats the baseline on pre-agreed holdout metrics and does not regress critical segments.
4. **Calibration gate:** prediction interval coverage is acceptable and measured.
5. **Shadow gate:** model runs without affecting dispatch decisions; predictions and eventual outcomes are logged.
6. **Approval gate:** model owner and operations owner approve deployment, rollback and monitoring.
7. **Monitoring gate:** missingness, drift, error and fallback rates are visible.

If a gate fails, keep the physics baseline authoritative and report the model as experimental or unavailable.

## Synthetic data policy

Synthetic data may be used for pipeline smoke tests, schema validation, load tests and UI development. It must be labelled synthetic and must never be used to claim real-world accuracy, battery health or station reliability.

## Privacy and retention

Before ingestion, document data controller/processor responsibilities, driver/vehicle identifiers, purpose, consent or other applicable legal basis, retention, access controls, deletion/export policy and vendor agreements. Minimize personally identifying telemetry and keep organization boundaries explicit.
