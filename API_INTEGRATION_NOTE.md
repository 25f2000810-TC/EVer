# Regional API integration

The frontend reads `capabilities.regional_data` from `GET /api/health` and uses these public regional endpoints. No response shape changed; data is now populated from `backend/app/data/regional/*.json`.

Current regional dataset totals: 15 manufacturers, 26 vehicle specifications (24 verified, 2 estimated), 60 verified dealers, 65 community-reported charging stations and 8 verified government sources across 8 cities in each state. The backend imports these files on every startup with validation and deduplication; the same import can be run with `cd backend && python -m app.ingest_regional --from-files`.

## Endpoints and frontend use

- **Vehicle discovery**
  - `GET /api/catalog/vehicles?manufacturer=&category=&segment=&state_available=&verified=&min_range_km=&min_battery_kwh=&sort=range|battery|manufacturer`
  - `GET /api/manufacturers?state=`
  - Each spec returns battery capacity (kWh), certified range (km), consumption (kWh/km, `null` where not published), charging method, connector, charging power (kW, `null` where unknown), payload (kg), source URL and verification status.
  - `VehicleFormModal` loads this catalog, lets the user pick a real model and pre-fills known specifications, while the user still enters actual SoC and SoH.
  - `EcosystemPage` vehicle tab uses the catalog and manufacturer list for search, comparison and filters.
- **Dealer discovery**
  - `GET /api/dealers?state=&city=&manufacturer=&category=&q=&lat=&lon=&radius_km=&page=&page_size=` and `GET /api/dealers/{id}`.
  - Returns Ola Electric sales/service locations with address, city, state, PIN, coordinates, phone and source. `EcosystemPage` dealer tab lists them, filters by city/state/category and shows the selected dealer on the Leaflet map. Proximity search needs a user-entered location, not automatic geolocation.
- **Charging discovery**
  - `GET /api/stations?state=&city=&operator=&charging_type=ac|dc|swap=&min_power_kw=&connector=&connectors_min=&access=&compatible_with_vehicle_id=&lat=&lon=&radius_km=&limit=`
  - `GET /api/stations/nearby`, `GET /api/stations/{id}`.
  - `EcosystemPage` charging tab and `stationService` use this for the Leaflet map, connector/power/operator filters and marker details. Each station returns connector types, power, address, operator, source URL and last verification date.
  - Availability is `unknown` for every regional station because no real-time source exists. The UI must show "Unknown" and must not treat a map presence as availability.
  - Compatibility (`compatible_with_vehicle_id`) returns `true`, `false`, or `null` when either side lacks a usable connector (for example proprietary two-wheeler plugs or `other`). `null` means uncertain, not compatible.
- **Route optimization**
  - The optimizer and planner read stations from the existing Station table via `/api/stations`. The 65 regional stations (verified coordinates, connector and power fields) are available to it with `source=manual` and `verification_status=community_reported`. Legacy 24 demo `seed` stations remain in non-production databases for the demo flow; the fictional catalog seeds were removed and replaced by the 26 real models.
  - Stations with unknown connector or power stay excluded unless the user or optimizer tolerates unknown values; uncertainty must be stated in recommendations.
- **Policy and government data**
  - `GET /api/gov-sources?state=&topic=policy|registration_stats|incentive|charging_programme|other` returns title, publisher, official URL, publication date, policy status and summary. `policy_status` is `as_of_publication_date`; treat it as historical context, not proof that an incentive is active.
- **Coverage**
  - `GET /api/regional/coverage` returns state and city counts split into verified and unverified. Models count at state level; city model counts remain 0 because city-level model availability was not asserted. Stations are shown as unverified because they are `community_reported`.

## Data-quality note

`DATA_QUALITY.md` reports 24 verified models, 60 verified dealers and 0 verified charging stations; the station verified shortfall is 30, while 65 community-reported stations are available for discovery and route planning. This shortfall is intentional and is not padded.
