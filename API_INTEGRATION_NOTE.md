# Regional API integration

The frontend reads `capabilities.regional_data` from `GET /api/health` and hides regional discovery when it is false. Regional reads are public and use the shared JSON API client conventions.

- Models: `GET /api/catalog/vehicles?segment=&manufacturer=&state_available=&verified=&min_range_km=&min_battery_kwh=&sort=`. Specs include source URL, retrieval timestamp, conflicts, certified range, consumption basis, and state/city availability. `GET /api/manufacturers` lists manufacturer identities and supported segments.
- Dealers: `GET /api/dealers?state=&city=&manufacturer=&category=&q=&lat=&lon=&radius_km=&page=&page_size=` and `GET /api/dealers/{id}`. A proximity search requires coordinates the user entered and a radius; there is no automatic geolocation.
- Charging: `GET /api/stations?state=&city=&operator=&charging_type=ac|dc|swap&min_power_kw=&connector=&connectors_min=&access=&compatible_with_vehicle_id=`. `connector_compatible` is true, false, or null when either side lacks connector data. Availability stays unknown without a timestamped source value.
- Policy: `GET /api/gov-sources?state=&topic=` returns publication date, status and official URL. Treat `as_of_publication_date` as historical publication context, not a current subsidy promise.
- Coverage: `GET /api/regional/coverage` returns state and city counts for stations, dealers and catalog models, each split into verified and unverified records.
- Planner depots: `GET /api/scenarios` includes `depot_presets`. Jabalpur remains the configured default. Nagpur is included only when its human-reviewed bbox is configured and is calculated from that bbox centre.

The regional files are empty until real online fetches or human CSV entry are supplied. No demo regional records are substituted when those arrays are empty.
