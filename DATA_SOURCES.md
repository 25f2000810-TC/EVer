# Regional EV data sources

Scope is Madhya Pradesh and Maharashtra only. No regional production records are bundled. Fetch scripts preserve raw responses and require a reviewed source entry before network access. Human CSV entry must cite an official page.

| Source | Access method | Licence / attribution | Limits |
|---|---|---|---|
| Open Charge Map | `/v3/poi/` API, city bounding boxes, `OCM_API_KEY`, `X-API-Key`, named `INGEST_USER_AGENT` | Provider licence is record-specific and must be reviewed; attribution is retained with each record | At least one second between requests, retry with back-off, one cached query per bbox; no operator-site scraping |
| OpenStreetMap | Overpass API by city bounding box; raw JSON cache | ODbL-1.0; `© OpenStreetMap contributors` | Timeout 60 seconds, one second throttle, cache raw response; no scraping |
| Vehicle specs | Human-entered CSV from official manufacturer product pages | Source URL retained; no automated fetching | Verified only with `verified_by` and `verified_on`; certified data remains distinct from actual results |
| Dealers | Human-entered CSV from authorised dealer locators | Source URL retained | No automated scraping; dealer locator pages must be checked manually |
| Government policy and registration sources | Human-entered CSV from official state transport, MSEDCL, BEE, VAHAN or data.gov.in pages | Publisher URL and publication date retained | Government sites are not scraped; policy status is stored as-of the publication date unless the source explicitly gives a current status |

Before fetching, review source terms and fill `terms_url` and `robots_checked_on` in `backend/app/data/SOURCES.yaml`. The current source register is intentionally provisional and the fetch scripts will stop while it contains an unreviewed `terms_url: null`.

## Online run sequence (from `backend/` in PowerShell)

First fill the reviewed city bounds in `app/data/regional/city_bboxes.json` and source terms above. Then:

```powershell
$env:OCM_API_KEY = "<your Open Charge Map key>"
$env:INGEST_USER_AGENT = "<your named ingest client and contact>"
$env:REGIONAL_TERMS_REVIEWED = "1"
python -m scripts.fetch_ocm --state both
python -m scripts.fetch_overpass --state both
python -m scripts.fetch_vahan_note
python -m app.ingest_regional --dry-run
python -m app.ingest_regional --from-files
python -m scripts.data_quality
python -m scripts.export_openapi
```

The human-entry files are `app/data/regional/inbox/specs.csv`, `dealers.csv`, `government_sources.csv`, and `manufacturers.csv`. Leave unavailable facts blank and cite the official source URL. The fetchers cache by source, date, city, and query digest, and skip previously cached identical queries.
