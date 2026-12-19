# Regional EV data sources

Scope: Madhya Pradesh and Maharashtra only. Data snapshot date: 19 December 2026.
Datasets live in `backend/app/data/regional/`. City bounding boxes are in `city_bboxes.json`.
Shell network access was unavailable during collection, so records were gathered by manual web research (official pages and public directory pages). No scraper was run against any site and no raw page cache is bundled.

| Dataset | Records | Verification split | Main sources |
|---|---:|---|---|
| `ev_manufacturers.json` | 15 | 15 verified | Official manufacturer websites |
| `ev_specs.json` | 26 | 24 verified, 2 estimated | Official specification pages and brochures |
| `ev_dealers.json` | 60 | 60 verified | Ola Electric official showroom locator |
| `charging_stations.json` | 65 | 65 community-reported | evnomadz.com city pages (54), chargebuddy.in city pages (11) |
| `ev_government_sources.json` | 8 | 8 verified | Central and state government PDFs and portals |

## Sources, access and limits

| Source | Used for | Access | Licence and limits |
|---|---|---|---|
| Ola Electric showroom locator (`olaelectric.com/showroom/electric-scooters-in-{city}`) | Dealer name, address, PIN, latitude, longitude, sales/service category, public phone 08068964050 | Manual reading of official city pages | Ola website terms; listing can change; locations are not field-verified |
| Manufacturer pages: Tata.ev, Mahindra Electric SUV, MG Motor India (including Windsor EV brochure), BYD India, Ather (spec sheets), TVS Motor, Ola Electric brochure, Hero VIDA, Ampere, River, Kinetic Green, Altigreen, Montra Electric, Euler Motors | Manufacturer identity and vehicle specifications | Manual reading of official pages | Official material; only values printed by the source are stored. Missing values are `null` |
| Mint comparison article | Bajaj Chetak C3501/C3502 battery and certified range | Manual reading of public article | Secondary source; record marked `estimated` |
| evnomadz.com city charging pages | Station name, operator, address, coordinates, connector, power | Manual reading of public directory pages | Directory terms were not reviewed. Pages state they compile Open Charge Map (CC BY 4.0), OpenStreetMap (ODbL) and BEE/chargebuddy data. Records are `community_reported`, not operator-verified |
| chargebuddy.in city charging pages (Sagar, Rewa, Satna, Chhatrapati Sambhajinagar) | Station name, operator, address, coordinates, connector, power | Manual reading of public directory pages | Directory terms were not reviewed. Records are `community_reported` |
| Madhya Pradesh EV Policy 2025 (invest.mp.gov.in) | State policy source | Manual reading of official PDF | Government publication; status kept as-of publication date |
| Ministry of Heavy Industries Lok Sabha and Rajya Sabha answer PDFs (heavyindustries.gov.in, sansad.in) | MP EV deployment under PM E-DRIVE; Maharashtra FAME-II charging stations | Manual reading of official PDFs | Government publication; values are as-of the answer date |
| Maharashtra EV Policy 2025 and 2021 GRs, MSEDCL EVCS portal, Maharashtra EV registration PDFs (transport.maharashtra.gov.in, midc.maharashtra.gov.in, evincentive.mahadiscom.in) | State policy, charging programme and registration statistics | Manual reading of official PDFs and portal | Government publication; policy status is not a confirmation that a subsidy is active today |

## Field and verification rules applied

- Common fields on every record: unique `id`, `source_url`, `source_name`, `state`, `verification_status`, `last_updated`, `retrieved_at` (UTC ISO timestamp).
- `verified`: official page or document checked during this pass, with `verified_by` and `verified_on`. Used for manufacturers, 24 specs, Ola dealers and government sources.
- `estimated`: source exists but is secondary or incomplete. Used for Bajaj Chetak (secondary article) and Euler HiLoad EV (battery capacity from secondary reporting; official page used for other values).
- `community_reported`: station directory listings. These are not operator-confirmed. `source` is `manual` (human-curated), `availability` is `unknown`, `availability_as_of` and `last_verified_at` are `null`, and `data_confidence` is `low`.
- Unknown values are `null` (for example energy consumption, many charging powers, connector counts, PIN codes for two Amravati stores where the locator gave no valid PIN). No numeric value was guessed.
- Station connector names were normalised to the backend vocabulary. Ather Grid entries use `other` because the connector is proprietary. `charging_type` is `dc` for DC/LEV DC listings and `ac` for AC listings.
- Availability is never inferred from a map listing. All 65 stations are `unknown` until a dated operator or user verification exists.
- No records from Gujarat, Rajasthan or other states are included.

## Import and refresh

From `backend/`:

```bash
python -m app.ingest_regional --from-files   # validate and upsert regional records
python scripts/data_quality.py               # from repo root with PYTHONPATH=backend
```

The backend also runs the same idempotent local import on startup, so a fresh database gets the regional catalog, dealers, stations and government sources without network access. On a fresh non-production database the legacy 24 `seed` stations remain for the demo optimizer; all 65 regional stations have `source=manual`.

## Known gaps

- No real-time charger availability source was found, so availability cannot be shown as available.
- Station connector and power values come from directory listings and were not checked with each operator.
- Dealer coverage is Ola Electric only because it was the only brand with an official locator giving exact coordinates for all 16 cities. Other brands' locators gave addresses without coordinates; those were not imported to avoid guessed positions.
- City-level `city_available` lists for models are empty, so state coverage is complete but city-by-city model counts are not asserted.
- Government records state publication facts. Check the current policy or portal before promising a subsidy.
