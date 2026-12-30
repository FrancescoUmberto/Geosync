# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `geosync extract --polygon FILE.geojson` cuts the area of a GeoJSON polygon instead of a box. In Python, pass a `Polygon` to `geosync.extract()`.

## [0.5.1] - 2026-12-28

### Fixed

- `geosync serve` (or `geosync.serve`) failed to build the Overpass database when the file was given with a relative path, e.g. `data/sud-latest.osm.pbf`.

## [0.5.0] - 2026-12-28

### Added

- In a terminal, the logs of the command line show the time and the level in color. `NO_COLOR=1` turns the colors off.

### Changed

- The log lines of the command line have a new format, e.g. `2026-12-28 16:14:00,412 [INFO] @ [geosync.sync] -- message`.
- The errors of `info`, `extract`, `serve`, `stop`, `restore` and `backfill` are now logged to standard error instead of printed to standard output. `check` and `update` still print one line per extract, failed or not.

## [0.4.0] - 2026-12-28

### Added

- `geosync backfill --from DAY [--to DAY]` (or `geosync.backfill`) downloads the history of past days from Geofabrik, a dated PBF and the diffs after it, so that `geosync restore` can rebuild any day between them. Geofabrik keeps its diffs for about four months.
- `geosync info FILE` shows the sequence and time of an OSM file, read from its header.

### Changed

- A restored PBF is named after its sequence and its day, `{zone}-rec-{seq}-{YYYYMMDD}.osm.pbf` (e.g. `sud-rec-4065-20261220.osm.pbf`), instead of `{zone}-rec-{seq}.osm.pbf`.

## [0.3.0] - 2026-12-25

### Added

- `geosync extract` (or `geosync.extract`) cuts a bounding box out of any OSM file, with no configuration.
- If osmium-tool is installed, it selects the area for `geosync extract` and for the Overpass BZ2 with `overpass.bbox`: on `europe/italy/sud`, 3 seconds instead of about 2.5 minutes.
- `geosync serve FILE` (or `geosync.serve`) runs Overpass on any OSM file, such as a restored version, optionally on an area; `update` leaves that instance alone while it runs.
- `geosync stop` (or `geosync.stop_overpass`) stops Overpass, whoever started it.

### Changed

- `update` with `overpass.enabled: false` no longer stops an instance started by `geosync serve`.

## [0.2.0] - 2026-12-23

### Added

- History (`history.enabled`): the diffs applied are kept with a base copy of each extract, and `geosync restore` (or `geosync.restore`) rebuilds a past version by sequence or by date. With `history.keep_days`, a new chain starts every `keep_days` days and the chain before the previous one is deleted.
- `geosync restore` uses the only extract of the configuration when `--extract` is left out.

### Changed

- The log lines about applying diffs name the PBF file, e.g. `sud-latest.osm.pbf`, instead of the extract.
- The `history` section of the configuration is now read; `update.replication_dir` is gone from the template, since the diffs are kept in `{zone}-diffs/`.

## [0.1.1] - 2026-12-23

Fixed: documentation links after the repository rename.

## [0.1.0] - 2026-12-23

First release.

### Added

- `geosync check` and `geosync update`, and the same as a Python library (`geosync.check`, `geosync.update`).
- Updates with Geofabrik's replication diffs, applied with pyosmium; full download the first time, or when the local file is corrupted, too far behind or a diff is missing.
- The version of each extract is read from the PBF header: no state file.
- Optional local Overpass API (`pip install 'geosync[overpass]'`), served in Docker from one extract, optionally cut to a bounding box, and rebuilt whenever the extract changes.
- YAML configuration, progress bars for downloads and conversions, typed public API (`py.typed`).

[0.5.1]: https://github.com/FrancescoUmberto/Geosync/releases/tag/v0.5.1
[0.5.0]: https://github.com/FrancescoUmberto/Geosync/releases/tag/v0.5.0
[0.4.0]: https://github.com/FrancescoUmberto/Geosync/releases/tag/v0.4.0
[0.3.0]: https://github.com/FrancescoUmberto/Geosync/releases/tag/v0.3.0
[0.2.0]: https://github.com/FrancescoUmberto/Geosync/releases/tag/v0.2.0
[0.1.1]: https://github.com/FrancescoUmberto/Geosync/releases/tag/v0.1.1
[0.1.0]: https://github.com/FrancescoUmberto/Geosync/releases/tag/v0.1.0
