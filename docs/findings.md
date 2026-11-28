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

→ For tankste! this could mean: the backend imports OCPDB periodically (like the MTS-K import),
  instead of subscribing to dozens of Mobilithek offers individually. Direct Mobilithek
  subscriptions are only needed for operators that OCPDB does not include yet.

## 2. Live status needs a freshness check

- `status_last_updated` per EVSE only says when the status last **changed**.
- Freshness must be judged per **source** (`realtime_data_updated_at` in `/v1/sources`).
- Example: the EnBW feed had not been updated for ~8 h, so at midnight it still showed 400 of 710
  charge points as "CHARGING". The PoC marks such statuses as `STALE` (shown as "unknown") when the
  source is older than 30 minutes.

## 3. Coverage (Stuttgart, 30 km)

| | |
|---|---|
| charge points | 11,790 |
| live status (fresh) | 54.5 % |
| ad-hoc price | 54.1 % |
| DC with price | 58.8 % |

Per source: BNetzA entries (39 % of charge points) have neither status nor price; the AFIR feeds
from chargecloud, Eco-Movement and EnBW have nearly 100 % status and price. Tesla, e-clearing.net,
Albwerk and PBW deliver status but **no price** in OCPDB (open question: missing at the source, or
not mapped yet?).

## 4. Duplicates between sources

The same site can appear twice, e.g. "Cannstatter Str. 46, Stuttgart" from BNetzA (25 kW) and from
Eco-Movement (120 kW, MOON POWER). Without deduplication the app would show both.
Options: OCPDB's `filter_duplicates` (tiles only, check how it works), or our own matching
(EVSE ID → operator + distance → distance + power/connectors).

## 5. Licences

Most sources are CC0 or CC BY 4.0. Six sources have **no licence stated** (Eulektro, Midorion,
PBW, Albwerk, Heilbronn Neckarbogen, OpenData Swiss). They may be displayed via the DL-DE BY 2.0
bundle, but should not be redistributed in an open data dump until clarified. See
[../DATA_SOURCES.md](../DATA_SOURCES.md).

## Open questions

- [ ] Unit of the TIME price component (OCPI says per hour; values such as 0.24 € only make sense
      per minute). Ask MobiData BW.
- [ ] Why do Tesla and e-clearing.net have no tariffs in OCPDB?
- [ ] How does `filter_duplicates` decide what a duplicate is?
- [ ] Terms of use / rate limits of the OCPDB API for an app backend with many users. Ask
      mobidata-bw@nvbw.de.
- [ ] Repeat the statistics for all of Germany.
