# Extracting an area

`geosync extract` cuts an area out of an OSM file. It needs no configuration: any file will do, such as an extract kept up to date by geosync, a version rebuilt by `geosync restore`, or a file downloaded elsewhere.

```bash
geosync extract data/sud-latest.osm.pbf --bbox 16.85,41.11,16.88,41.13
geosync extract data/sud-latest.osm.pbf --bbox 16.85,41.11,16.88,41.13 --output bari.osm.pbf
geosync extract data/sud-latest.osm.pbf --polygon bari.geojson
```

- `--bbox` is `min_lon,min_lat,max_lon,max_lat` in degrees (west, south, east, north).
- `--polygon` is a GeoJSON file with a `Polygon`, or a `Feature` holding one. It is an alternative to `--bbox`: give one of them. See below for the format.
- `--output` is optional, and its extension sets the format: `.osm.pbf`, `.osm.bz2` or `.osm`. By default the file goes next to the source, named after the box (`sud-latest_16.85_41.11_16.88_41.13.osm.pbf`) or, for a polygon, `sud-latest_polygon.osm.pbf`. An existing file is replaced.

From Python:

```python
from geosync import Polygon, extract

path = extract("data/sud-latest.osm.pbf", [16.85, 41.11, 16.88, 41.13])

# or with a polygon, e.g. read from a GeoJSON file
import json

with open("bari.geojson") as file:
    polygon = Polygon.from_geojson(json.load(file))
path = extract("data/sud-latest.osm.pbf", polygon)

# or built from points: (lon, lat), the last equal to the first
triangle = Polygon(((16.85, 41.11), (16.88, 41.11), (16.86, 41.13), (16.85, 41.11)))
```

## Polygon files

The file is plain GeoJSON, with longitude first:

```json
{
  "type": "Polygon",
  "coordinates": [
    [[16.85, 41.11], [16.88, 41.11], [16.86, 41.13], [16.85, 41.11]]
  ]
}
```

A `Feature` with this as its `geometry` works too, so a file saved from [geojson.io](https://geojson.io) can be used as it is. There must be one ring only, with at least 4 points, the last equal to the first. Holes are rejected, and a polygon crossing the antimeridian is not supported. An invalid polygon raises a `ValueError` in Python and a usage error on the command line.

## What is kept

Ways crossing the border stay whole, with all their nodes, even those outside the area. Relations are kept if they have a selected member, but members outside the area are not added. This is the `complete_ways` strategy of osmium.

The replication header is not kept: the diffs published for the whole region do not apply to an area, so the result cannot be updated with them.

## osmium-tool

If [osmium-tool](https://osmcode.org/osmium-tool/) is installed (the `osmium` command: `brew install osmium-tool`, `apt install osmium-tool`), it does the selection; otherwise geosync does it in Python. On `europe/italy/sud` (427 MB) with a box around central Bari, osmium-tool took 3 seconds and the Python selection about 2.5 minutes. osmium-tool uses more memory, about 1.9 GB on that file, against 120 MB.

The two give the same nodes and ways. osmium-tool also keeps the relations that contain selected relations, so it may keep a few more relations.

The same applies to the BZ2 that Overpass imports, when `overpass.bbox` is set.
