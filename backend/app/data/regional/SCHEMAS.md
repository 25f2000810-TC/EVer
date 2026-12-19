# Regional dataset schemas

All files are UTF-8 JSON arrays. Empty arrays are valid. Real entries require an attributable source; `test_fixture` entries are tests only and the importer always skips them.

Every record has `id`, `source_url`, `source_name`, `state` (`Madhya Pradesh` or `Maharashtra`), `verification_status` (`verified`, `estimated`, `community_reported`, `unverified`, `unavailable`), `last_updated` (ISO 8601 with UTC offset), and `retrieved_at` (ISO 8601 with UTC offset). Records with coordinates must have numeric `latitude` and `longitude`; regional scope additionally checks the city bounding box before import.

- `ev_manufacturers.json`: common fields plus `name`, `segments` (array), nullable `website`, `state_presence` (array of allowed state names).
- `ev_specs.json`: common fields plus `manufacturer`, `model`, nullable `variant`, `category`, nullable `subtype`, `battery_capacity_kwh`, nullable `certified_range_km`, `consumption_kwh_per_km`, `consumption_basis`, `charging_method`, `connector_type`, `charging_power_kw`, `payload_capacity_kg`, `state_available`, `city_available`, and `licence` / `attribution` where required. Unknown specs are JSON null. `verified` is true only when `verified_by` and `verified_on` were supplied.
- `ev_dealers.json`: common fields plus `name`, `manufacturer`, `address`, `city`, `pin_code`, nullable coordinates/phone/website, `category` (`sales`, `service`, `both`), `verified_by`, `verified_on`.
- `charging_stations.json`: common fields plus `name`, coordinates, `city`, `operator`, `address`, `charging_type` (`ac`, `dc`, `swap`), `connector_types`, `connector_count`, `power_kw`, `operating_hours`, `access`, `availability` (defaults to `unknown`), `sources`, `licence`, `attribution`. Unknown connector, power, hours, and availability fields stay null/unknown.
- `ev_government_sources.json`: common fields plus `topic`, `title`, `publisher`, `url`, `published_on`, `policy_status` (use `as_of_publication_date` unless an official source explicitly says otherwise), and a paraphrased `summary_note` of at most 300 characters.

`city_bboxes.json` is configuration, not a dataset. Fill each city with `[south, west, north, east]` from an authoritative boundary source before fetching. No coordinates are guessed in this repository.
