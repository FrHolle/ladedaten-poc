# Findings

Status: 2026-11-29, Stuttgart region (30 km). To be repeated for all of Germany (`fetch --all`).

## 1. One API is enough to start: MobiData BW OCPDB

- Public, no registration, covers **all of Germany** (≈112k locations), not only Baden-Württemberg.
- Already merges the BNetzA register with AFIR feeds from the Mobilithek: Tesla, EnBW, Eco-Movement
  (incl. e.g. Shell Recharge, MOON POWER), chargecloud (incl. Stadtwerke Stuttgart),
  e-clearing.net, Wirelane, SMATRICS and others.
- Formats: OCPI 2.2 / 3.0, DATEX II 3.5 / 3.7, **vector tiles** (`/tiles/{z}/{x}/{y}.mvt`, with
  `filter_duplicates`), radius and bounding-box queries.
- Prices: `/ocpi/3.0/tariffs` + `/ocpi/3.0/tariff-associations` (audience `AD_HOC_PAYMENT`) link
  tariffs to EVSEs. Prices are delivered **net plus VAT**; we convert to gross.
- OCPDB itself is open source (AGPL-3.0): https://github.com/binary-butterfly/ocpdb

→ For tankste! this could mean: the backend imports OCPDB periodically (like the MTS-K import),
  instead of subscribing to dozens of Mobilithek offers individually.

## 2. Live status needs a freshness check

- `status_last_updated` per EVSE only says when the status last **changed**.
- Freshness must be judged per **source** (`realtime_data_updated_at` in `/v1/sources`).
- Example: the EnBW feed had not been updated for ~8 h, so at midnight it still showed 400 of 710
  charge points as "CHARGING". The PoC marks such statuses as `STALE` (shown as "unknown") when the
  source is older than 30 minutes. → `model.mark_stale`, tested.

## 3. Coverage (Stuttgart, 30 km, duplicates removed)

| | |
|---|---|
| locations shown | 3,122 (174 register duplicates hidden) |
| charge points | 11,406 |
| live status (fresh) | 56.3 % |
| ad-hoc price | 56.0 % |
| DC with price | 59.2 % |

Per source: BNetzA entries have neither status nor price; the AFIR feeds from chargecloud,
Eco-Movement and EnBW have nearly 100 % status and price. Tesla, e-clearing.net, Albwerk and PBW
deliver status but **no price** in OCPDB (see 5).

## 4. Duplicates between sources (solved in the PoC)

The register has no EVSE IDs, so a site can appear twice (register + operator feed).
OCPDB already matches them (`docs/matching.md`), but the result (`dynamic_location_id`) is only used
for the vector tiles and **not exposed in the REST API**.

The PoC re-implements that matching (`src/ladedaten/dedup.py`) with three changes found necessary
on real data:

1. normalized addresses ("Str." = "Straße") and operator names ("ENBW" = "EnBW mobility+ AG und Co.KG")
2. threshold 0.45 instead of 0.25: below that, different streets of the same operator were confused
3. never hide a register site behind a feed with less than half as many charge points

Result for Stuttgart: 174 of 1,546 register entries hidden. Every rule has a test with a real
example pair (`tests/test_dedup.py`).

Not covered yet: duplicates **within** the register (e.g. "Marktstraße 1-3, Stuttgart" appears three
times) and between two operator feeds.

## 5. Missing prices: OCPDB ignores prices in live feeds

AFIR (Art. 20(2)(c)) puts the **ad-hoc price into the dynamic data**. OCPDB parses the DATEX II
field `energyRateUpdate` from live feeds, but never stores it. Prices are only taken from static
feeds. That is very likely why Tesla and others have no prices in OCPDB.
Fix belongs upstream in OCPDB (issue to be opened). Alternative: subscribe to the Tesla feed on the
Mobilithek directly (needs an account).

## 6. Units

The OCPI `TIME` price from DATEX II sources is **per minute**: OCPDB copies `pricePerMinute`
unchanged, although OCPI defines TIME per hour. AFIR Art. 5(4) also requires blocking fees "as
price per minute". The PoC keeps it as `time_price_raw` and does not calculate with it yet.

## 7. OpenStreetMap as a supplement

One-off check, Stuttgart 30 km: 1,727 OSM charging stations, 239 without an OCPDB location within
100 m; minus private (38) and bicycle-only (45) → ~150 additional, mostly semi-public sites
(+5 %). Some look outdated. More useful for enrichment (exact position, access) than for coverage.

## 8. Licences

Most sources are CC0 or CC BY 4.0. Six sources have **no licence stated** (Eulektro, Midorion,
PBW, Albwerk, Heilbronn Neckarbogen, OpenData Swiss). They may be displayed via the DL-DE BY 2.0
bundle, but should not be redistributed in an open data dump until clarified. See
[../DATA_SOURCES.md](../DATA_SOURCES.md).

## Open questions

- [ ] OCPDB: store prices from live feeds (`energyRateUpdate`)
- [ ] OCPDB: convert TIME price to per hour in OCPI output, or document the deviation
- [ ] OCPDB: expose `dynamic_location_id` in the REST API
- [ ] MobiData BW: terms of use and rate limits for an app backend (mobidata-bw@nvbw.de)
- [ ] Repeat the statistics for all of Germany
