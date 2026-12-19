# Phase 1 contract decisions

These decisions override conflicting legacy planning text.

- Superseded by the later EVer master prompt: implement bounded OCM/Overpass fetch jobs and validated regional-file imports. Keep them source-terms-gated, asynchronous and attributable; do not scrape manufacturer/operator sites. Manufacturer, dealer and government records remain human-entered CSV/JSON only. `regional_data` reflects the implemented regional endpoints and pipeline.
- Persist `users(id, full_name, email, password_hash, is_demo, onboarding_completed)`, `profiles`, and `user_id` on vehicles, deliveries, and optimization runs. Include contract vehicle fields `display_name`, `subtype`, `data_quality`, `catalog_id`, `source_url`; station fields `data_confidence`, `attribution`, `city`, `state`, `availability_as_of`, and JSON `sources`; add `vehicle_catalog` and `geocode_cache`.
- Public routes are health, register, login, vehicle catalog GET, all station GET routes, and geocode GET. All other routes require bearer auth.
- Admin reset changes only the demo user's records plus seeded stations/catalog. Never delete another user's records.
- Normalize priority normal/high/urgent to solver weights 1/2/3. Category speed keys: scooter/motorcycle → `2W`, cargo_two_wheeler → `cargo2W`, and four_wheeler → `4W`.
- Use only reason codes in `contract/enums.json`; use `VEHICLE_UNAVAILABLE`.
- Single recommendation starts at origin and covers origin-to-destination energy only; say so in explanation/warnings. Fleet routes leave and return to depot and include the return leg in distance, time, and energy.
- OSRM/cache/haversine provide distance only. Compute travel time from category `speed_kmph`.
- Per-vehicle wear delta is `clamp(estimated_route_energy / C_usable, 0.1, 0.9)` from a quick pre-estimate, never a fixed 0.5. Set each delivery drop penalty to at least 10 times the largest plausible route cost in paise.
- Suitability is ranking/explanation only: `S = 0.25B + 0.25P + 0.25E + 0.15T + 0.10C`, components 0–100. B battery margin after reserve; P payload fit with heavy over-sizing penalty; E energy efficiency vs fleet best; T deadline slack; C charging compatibility.
- Contract fixtures validate shape only; do not assert numeric consistency. Fixtures must be captured from actual endpoint responses before they are described as live output.
