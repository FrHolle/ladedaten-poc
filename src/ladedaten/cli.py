"""Command line: ladedaten fetch | stats | nearby

Examples:
  ladedaten fetch --lat 48.7758 --lon 9.1829 --radius-km 30   # Stuttgart region (fast)
  ladedaten fetch --all                                       # all of Germany (~20 min)
  ladedaten stats
  ladedaten nearby --lat 48.7758 --lon 9.1829 --radius-km 5 --dc
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from . import mobidata
from .dedup import mark_duplicates
from .model import mark_stale
from .stats import nearby, report

DATA_DIR = Path("data")
RAW_DIR = DATA_DIR / "raw"


def _save(name: str, items: list[dict]) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"{name}.json"
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    print(f"  {name}: {len(items):,} Einträge → {path}")


def _load(name: str) -> list[dict]:
    path = RAW_DIR / f"{name}.json"
    if not path.exists():
        sys.exit(f"{path} fehlt – zuerst `ladedaten fetch` ausführen.")
    return json.loads(path.read_text(encoding="utf-8"))


def _load_model():
    sources = {s.uid: s for s in map(mobidata.parse_source, _load("sources"))}
    index = mobidata.build_evse_tariff_index(_load("tariffs"), _load("tariff_associations"))
    locations = [mobidata.parse_location(raw, index) for raw in _load("locations")]
    fetched_at = datetime.fromtimestamp((RAW_DIR / "locations.json").stat().st_mtime, UTC)
    stale = mark_stale(locations, sources, now=fetched_at)
    dupes = mark_duplicates(locations)
    print(f"Hinweis: {dupes:,} Register-Einträge als Duplikat eines Betreiber-Eintrags erkannt")
    if stale:
        print(f"Hinweis: {stale:,} Live-Status aus Quellen ohne aktuelle Lieferung → STALE\n")
    return locations, sources


def cmd_fetch(args: argparse.Namespace) -> None:
    params: dict = {}
    if not args.all:
        if args.lat is None or args.lon is None:
            sys.exit("Entweder --all oder --lat/--lon (mit --radius-km) angeben.")
        params = {"lat": args.lat, "lon": args.lon, "radius": int(args.radius_km * 1000)}
    print("Lade von MobiData BW (OCPDB) …")
    _save("sources", mobidata.fetch_sources())
    _save("tariffs", mobidata.fetch_tariffs())
    _save("tariff_associations", mobidata.fetch_tariff_associations())
    _save("locations", mobidata.fetch_locations(params, max_items=args.max))


def cmd_stats(_: argparse.Namespace) -> None:
    locations, sources = _load_model()
    text = report(locations, sources)
    (DATA_DIR / "report.md").write_text(text, encoding="utf-8")
    print(text)
    print(f"(gespeichert in {DATA_DIR / 'report.md'})")


def cmd_nearby(args: argparse.Namespace) -> None:
    locations, sources = _load_model()
    hits = nearby(
        locations, args.lat, args.lon, args.radius_km, args.min_kw, args.dc, args.mit_duplikaten
    )
    for dist, loc in hits[: args.limit]:
        evses = loc.evses
        free = sum(e.status == "AVAILABLE" for e in evses)
        live = any(e.has_live_status for e in evses)
        kw = max((e.max_kw or 0) for e in evses)
        prices = sorted(
            {e.tariff.energy_per_kwh for e in evses if e.tariff and e.tariff.energy_per_kwh}
        )
        price = f"{prices[0]:.2f} €/kWh" if prices else "Preis ?"
        status = f"{free}/{len(evses)} frei" if live else f"{len(evses)} LP, Status ?"
        src = sources.get(loc.source_uid)
        print(
            f"{dist:5.1f} km | {kw:5.0f} kW | {status:<14} | {price:<13} | "
            f"{(loc.operator or '?')[:28]:<28} | {loc.address or ''}, {loc.city or ''} "
            f"[{src.name if src else loc.source_uid}]"
        )
    print(f"\n{len(hits)} Standorte im Umkreis von {args.radius_km} km.")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(
        prog="ladedaten", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="Rohdaten herunterladen")
    f.add_argument("--all", action="store_true", help="ganz Deutschland")
    f.add_argument("--lat", type=float)
    f.add_argument("--lon", type=float)
    f.add_argument("--radius-km", type=float, default=30)
    f.add_argument("--max", type=int, help="höchstens N Standorte (zum Testen)")
    f.set_defaults(func=cmd_fetch)

    s = sub.add_parser("stats", help="Kennzahlen aus den Rohdaten")
    s.set_defaults(func=cmd_stats)

    n = sub.add_parser("nearby", help="Ladepunkte in der Nähe anzeigen")
    n.add_argument("--lat", type=float, required=True)
    n.add_argument("--lon", type=float, required=True)
    n.add_argument("--radius-km", type=float, default=5)
    n.add_argument("--min-kw", type=float, default=0)
    n.add_argument("--dc", action="store_true", help="nur Schnelllader (DC)")
    n.add_argument("--limit", type=int, default=25)
    n.add_argument("--mit-duplikaten", action="store_true", help="Register-Duplikate zeigen")
    n.set_defaults(func=cmd_nearby)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
