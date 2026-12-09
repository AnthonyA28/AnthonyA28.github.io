# Epoch Atlas historical boundary data

The original snapshot files in this directory are vendored from André Ourednik's
[Historical Basemaps](https://github.com/aourednik/historical-basemaps) project.

- Source revision: `62d8f1a03a71f2d3ff17f2d166f7553f256bce68`
- Source directory: `geojson/`
- Snapshot count: 53
- Date range: 123,000 BCE–2010 CE
- License: GNU General Public License v3.0; see `LICENSE`

The JSON was minified for static-site delivery. Coordinates, feature properties,
and snapshot filenames were not intentionally modified.

## Modern world maps

- `geojson/cliopatria-*.geojson` derives from Ed Chalstrey and James Bennett's
  [Cliopatria v0.2.2](https://doi.org/10.5281/zenodo.24518977), Seshat Global
  History Databank, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  Epoch Atlas filters to polity records from 1900–2024, splits them by decade,
  retains their inclusive year ranges, and simplifies and rounds the geometry.
  The original Historical Basemaps snapshots take precedence for years they cover.
- `geojson/natural-earth-modern.geojson` derives from the public-domain
  [Natural Earth v5.1.2](https://github.com/nvkelso/natural-earth-vector/releases/tag/v5.1.2)
  1:50m Admin 0 Countries layer. Geometry was simplified and the attribute list
  reduced. This is a versioned modern reference using the
  [Natural Earth boundary policy](https://www.naturalearthdata.com/about/disputed-boundaries-policy/).
  It has no live territorial-control feed.

## Conflict maps

`conflicts.json` records the date, background map year, and references for each
regional map. Control, political outlines, and agreements can be toggled
individually. The background year and the overlay date may have different
precision. The atlas uses the overlay's date only for the overlay.

- The Poland views derive from OpenHistoricalMap contributors (extracted
  December 8, 2026). The original relation IDs are recorded on each feature.
  Epoch Atlas assembled and simplified the member ways, intersected them with
  the prewar Polish outline and computed approximate differences for the
  postwar changes. The 1945 comparison also uses Historical Basemaps.
  [OpenHistoricalMap reuse terms](https://wiki.openstreetmap.org/wiki/OpenHistoricalMap/Reuse#Legal_considerations).
- Post-WWI Polish areas are approximate intersections of the 1923 Cliopatria
  outline with the 1914 Historical Basemaps imperial polygons. That comparison
  uses both sources under their respective licenses.
- Selected front lines are approximate traces from U.S. Military Academy
  campaign charts, fitted to labeled towns. The Korean and Vietnamese
  demarcation overlays are schematic. Source maps and treaty records are
  credited on each view. The archive scans are available from their publishers.
- The 1905 Sakhalin overlay uses Natural Earth's coastline clipped at the
  50th parallel specified in the Treaty of Portsmouth.

### Rebuild the local geometry

Run `python build-modern.py <staging-directory>` from this directory with
Shapely 2.1 and NumPy installed. The staging directory needs these files:

- `cliopatria.geojson`, extracted from the
  [v0.2.2 data ZIP](https://raw.githubusercontent.com/Seshat-Global-History-Databank/cliopatria/v0.2.2/cliopatria.geojson.zip).
- `natural-earth.json`, the
  [v5.1.2 Admin 0 Countries GeoJSON](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_50m_admin_0_countries.geojson).
- `poland-ohm.json` and `poland-neighbors-ohm.json`, obtained from
  [OpenHistoricalMap Overpass](https://overpass-api.openhistoricalmap.org/api/interpreter)
  with these queries. Use the `data` query parameter.

```text
[out:json][timeout:20];relation(id:2741574,2704709,2704716,2693083,2691478,2851157,2848241);out geom;
[out:json][timeout:20];relation(id:2693084,2848250);out geom;
```
