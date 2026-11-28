# Data sources and licences

This repository contains **code only**. Data is downloaded at runtime into `data/` (git-ignored).
Anyone redistributing the data must keep the attributions below.

## MobiData BW – Open ChargePoint DataBase (OCPDB)

- Publisher: NVBW / MobiData BW, https://mobidata-bw.de/dataset/e-ladesaulen
- API: https://api.mobidata-bw.de/ocpdb/documentation/public.html (no registration)
- Licence of the bundle: **Datenlizenz Deutschland – Namensnennung – Version 2.0**
  (https://www.govdata.de/dl-de/by-2-0)
- Coverage: all of Germany (≈112,000 locations as of 2026-11-29), plus some Swiss data

The OCPDB bundles several original sources, each with its **own licence**
(field `attribution_license` in `/v1/sources`, shown in `ladedaten stats`):

| Source (uid) | Original publisher | Licence |
|---|---|---|
| `bnetza_api` | Bundesnetzagentur, Ladesäulenregister | CC BY 4.0, attribution "Bundesnetzagentur.de" |
| `datex2_tesla` | Tesla Germany GmbH via Mobilithek | CC0 |
| `datex2_enbw` | EnBW AG via Mobilithek | CC BY 4.0 |
| `datex2_ecomovement` | Eco-Movement via Mobilithek | CC BY 4.0, contributor "Eco-Movement" |
| `datex2_chargecloud`, `datex2_e_clearing_net`, `datex2_wirelane`, `datex2_smatrics`, `datex2_inergia`, `datex2_taubert` | via Mobilithek | CC0 |
| `datex2_eulektro`, `datex2_midorion`, `eaaze_pbw`, `ochp_albwerk`, `heilbronn_neckarbogen`, `opendata_swiss` | various | **not stated** – do not redistribute until clarified |

Snapshot of 2026-11-29. Always read the current list from `/v1/sources`.
