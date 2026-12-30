"""
Command line interface: ``geosync check|update|restore|backfill --config FILE``, and
``geosync info|extract|serve FILE`` and ``geosync stop``, which need no configuration.

Results go to stdout, logs and errors to stderr. Exit codes: 0 on success, 1 if at
least one extract failed, 2 if the arguments or the configuration are invalid.
"""

import argparse
import json
from datetime import date
from pathlib import Path

from .config import Config, ConfigError
from .extract import extract
from .history import HistoryError, backfill, restore
from .log import Logger, configure_logging
from .serve import serve, stop_overpass
from .state import PBF, BBox, Polygon
from .sync import Result, check, update

log = Logger(__name__)

COMMANDS = {"check": check, "update": update}


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", type=Path, required=True, help="YAML file")
    parser = argparse.ArgumentParser(description="Keep Geofabrik extracts up to date.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", parents=[common], help="tell what update would do")
    commands.add_parser("update", parents=[common], help="bring the files up to date")
    one = argparse.ArgumentParser(add_help=False, parents=[common])
    one.add_argument(
        "--extract",
        help="e.g. europe/italy/sud; optional if the configuration has only one",
    )
    rec = commands.add_parser(
        "restore",
        parents=[one],
        help="rebuild a past version from the history",
    )
    at = rec.add_mutually_exclusive_group(required=True)
    at.add_argument("--sequence", type=int, help="a diff sequence number")
    at.add_argument(
        "--date",
        type=date.fromisoformat,
        help="YYYY-MM-DD: the last version published that day",
    )
    fill = commands.add_parser(
        "backfill",
        parents=[one],
        help="download the history of past days from Geofabrik",
    )
    fill.add_argument(
        "--from",
        dest="start",
        type=date.fromisoformat,
        required=True,
        help="YYYY-MM-DD: the first day to restore",
    )
    fill.add_argument(
        "--to",
        dest="end",
        type=date.fromisoformat,
        help="YYYY-MM-DD: the last day to restore; default: today",
    )
    inf = commands.add_parser("info", help="show the version of an OSM file")
    inf.add_argument("source", type=Path, help="e.g. data/sud-latest.osm.pbf")
    cut = commands.add_parser("extract", help="cut an area out of an OSM file")
    cut.add_argument("source", type=Path, help="e.g. data/sud-latest.osm.pbf")
    area = cut.add_mutually_exclusive_group(required=True)
    area.add_argument("--bbox", type=_bbox, help="min_lon,min_lat,max_lon,max_lat")
    area.add_argument(
        "--polygon",
        type=_polygon,
        help="GeoJSON file with a Polygon (one ring, no holes)",
    )
    cut.add_argument(
        "--output",
        type=Path,
        help=(
            "its extension sets the format; "
            "default: {name}_{bbox}.osm.pbf, or {name}_polygon.osm.pbf"
        ),
    )
    srv = commands.add_parser("serve", help="serve an OSM file with Overpass")
    srv.add_argument(
        "source", type=Path, help="e.g. data/sud-rec-4065-20261220.osm.pbf"
    )
    srv.add_argument("--bbox", type=_bbox, help="serve only this area")
    srv.add_argument("--port", type=int, default=12345, help="default: 12345")
    commands.add_parser("stop", help="stop Overpass, whoever started it")
    args = parser.parse_args()

    configure_logging()
    if args.command == "info":
        return _info(args.source)
    if args.command == "serve":
        try:
            serve(args.source, args.bbox, args.port)
        except Exception as e:  # e.g. Docker not running: reported, not raised
            log.error("%s: failed (%s)", args.source, e)
            return 1
        print(
            f"{args.source}: Overpass on http://localhost:{args.port}/api/interpreter"
        )
        return 0
    if args.command == "stop":
        try:
            stopped = stop_overpass()
        except RuntimeError as e:
            log.error("failed (%s)", e)
            return 1
        print("Overpass stopped" if stopped else "Overpass was not running")
        return 0
    if args.command == "extract":
        try:
            path = extract(args.source, args.bbox or args.polygon, args.output)
        except (OSError, RuntimeError) as e:
            log.error("%s: failed (%s)", args.source, e)
            return 1
        print(f"{args.source}: extracted to {path}")
        return 0

    try:
        config = Config.load_config(args.config)
    except (ConfigError, OSError) as e:
        parser.error(str(e))

    if args.command in ("restore", "backfill"):
        chosen = args.extract
        if chosen is None:
            if len(config.extracts) != 1:
                commands.choices[args.command].error(
                    f"--extract is required: {', '.join(config.extracts)}"
                )
            [chosen] = config.extracts
        try:  # requests errors are OSErrors
            if args.command == "backfill":
                path = backfill(config, chosen, args.start, args.end)
                print(f"{chosen}: history from {args.start} saved, base {path}")
                return 0
            path = restore(
                config,
                chosen,
                args.sequence if args.sequence is not None else args.date,
            )
        except (HistoryError, OSError, RuntimeError) as e:
            log.error("%s: failed (%s)", chosen, e)
            return 1
        print(f"{chosen}: restored to {path}")
        return 0

    results = COMMANDS[args.command](config)
    for result in results:
        print(_describe(result))
    return 1 if any(result.error for result in results) else 0


def _describe(result: Result) -> str:
    if result.action is None:
        return f"{result.extract}: failed ({result.error})"
    position = result.position.sequence if result.position else "none"
    return f"{result.extract}: {result.action.value} (local sequence: {position})"


def _info(source: Path) -> int:
    """The sequence and time in the header of ``source``."""
    try:
        if not source.is_file():
            raise FileNotFoundError("no such file")
        position = PBF(source).replication_state()
    except (OSError, RuntimeError) as e:  # RuntimeError: not an OSM file
        log.error("%s: failed (%s)", source, e)
        return 1
    if position is None:
        log.error("%s: no replication position in its header", source)
        return 1
    stamp = f"{position.timestamp:%Y-%m-%dT%H:%M:%SZ}"
    print(f"{source}: sequence {position.sequence}, {stamp}")
    return 0


def _bbox(text: str) -> BBox:
    """``--bbox min_lon,min_lat,max_lon,max_lat``."""
    try:
        values = [float(value) for value in text.split(",")]
        if len(values) != 4:
            raise ValueError(f"expected 4 numbers separated by commas, got {text!r}")
        return BBox(*values)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from e


def _polygon(text: str) -> Polygon:
    """``--polygon FILE``: a GeoJSON ``Polygon``, or a ``Feature`` holding one."""
    try:
        return Polygon.from_geojson(json.loads(Path(text).read_text()))
    except (OSError, ValueError) as e:  # JSONDecodeError is a ValueError
        raise argparse.ArgumentTypeError(f"{text}: {e}") from e
