# History

With `history.enabled: true`, `update` keeps past versions of every extract restorable, and `geosync restore` rebuilds one of them.

```yaml
history:
  enabled: true
  keep_days: 30
```

## How it works

OSM diffs only go forward: a diff holds the new state of what changed, not the old one, so it cannot be undone. A past version is therefore rebuilt from an older copy, a **base**, by applying the diffs that followed it. A base and its diffs form a **chain**.

Next to `{zone}-latest.osm.pbf`, `data_dir` holds:

| File | What it is |
|---|---|
| `{zone}-base-{seq}.osm.pbf` | A base: the extract at sequence `seq`. |
| `{zone}-diffs/` | Every diff applied, with its state, laid out as on Geofabrik: `000/004/063.osc.gz`, `000/004/063.state.txt`. |
| `{zone}-rec-{seq}-{YYYYMMDD}.osm.pbf` | A version rebuilt by `geosync restore`. It is never deleted. |

A base is a hard link to the latest PBF, so it takes no extra space until the next update replaces the latest file; from then on, it keeps the old content. On a file system without hard links, it is a copy.

## Chains and `keep_days`

With `keep_days: 30`:

- **Day 0.** The first full download becomes the first base.
- **Days 1 to 29.** Diffs are applied to the latest PBF and kept.
- **Day 30.** The latest PBF, before that day's diffs, becomes a new base, and a new chain starts. The previous chain stays.
- **Day 60.** Another base; the oldest chain, its base and its diffs, is deleted.

So the last 30 days are always restorable, and at most the last 59. On disk there are at most two bases, the latest PBF and about 60 days of diffs; for `europe/italy/sud`, a day of diffs is about 0.5 MB. No PBF is rewritten for the history: a new base is only a hard link.

Days are counted from the data, not from the runs: the timestamp of the latest PBF against that of the newest base. If `update` does not run for a while, the first run that finds the base `keep_days` old starts the new chain.

A full download, the first time or as a recovery, also starts a new chain, since the new file does not follow from the previous one through diffs. Without `keep_days`, chains are never deleted, and a new one starts only with a full download.

If history is enabled on an extract that is already there, its current PBF becomes the first base, before any diff is applied, so the diffs of that same run can be restored too.

## Restoring

```bash
geosync restore --config config.yaml --extract europe/italy/sud --date 2026-11-01
geosync restore --config config.yaml --extract europe/italy/sud --sequence 4065
```

- `--date YYYY-MM-DD` restores the last version published by the end of that day, in UTC.
- `--sequence N` restores the version at sequence `N`.
- `--extract` can be left out when the configuration has a single extract.

The newest base at or before that version is copied, and its diffs are applied up to it; the result is `{zone}-rec-{seq}-{YYYYMMDD}.osm.pbf`, named after the day of the version rebuilt, in UTC: with `--date 2026-12-31` and diffs on disk until December 26, it is `sud-rec-4071-20261226.osm.pbf`. Restoring uses only the files on disk, never the network, and leaves the latest PBF and the bases as they are. It fails, with exit code `1`, if there is no base that old or a diff is missing.

From Python:

```python
from datetime import date

from geosync import Config, restore

config = Config.load_config("config.yaml")
path = restore(config, "europe/italy/sud", date(2026, 11, 1))
```

To query a restored version with Overpass, serve it: `geosync serve data/sud-rec-4065-20261220.osm.pbf` (see {doc}`overpass`).

## Backfilling past days

`geosync backfill` downloads the history of days before the history was enabled, so that `restore` can rebuild them:

```bash
geosync backfill --config config.yaml --extract europe/italy/sud --from 2026-11-15 --to 2026-12-01
```

- `--from YYYY-MM-DD` is the first day to restore; `--to` the last, by default today.
- `--extract` can be left out when the configuration has a single extract.

Geofabrik keeps, next to `{zone}-latest.osm.pbf`, a PBF of some past days: the first of January of each year, the first of the last three months, and the last seven days. It keeps the diffs for about four months. `backfill` takes the newest of those PBFs from `--from` or before as a base, `{zone}-base-{seq}.osm.pbf`, and saves the diffs after it until `--to` in `{zone}-diffs/`, as `update` does. In the example, the base is the PBF of November 1st, and the diffs follow it to December 1st.

Everything is checked before the base is downloaded, from the first bytes of the PBF and the states of the diffs: if Geofabrik no longer has the diffs that follow the base, `backfill` fails, with exit code `1`, downloads nothing, and gives the earliest `--from` that works: *Geofabrik no longer has diff 3712: the earliest start is 2026-10-01*. A base already on disk is not downloaded again.

The base is a download, not a hard link: for `europe/italy/sud` it takes about 425 MB. It is a base like the others, so with `keep_days` it is deleted when two newer chains exist.

From Python:

```python
from geosync import backfill

base = backfill(config, "europe/italy/sud", date(2026, 11, 15), date(2026, 12, 1))
```
