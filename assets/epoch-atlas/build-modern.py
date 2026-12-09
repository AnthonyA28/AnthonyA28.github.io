"""Build local atlas data from the pinned source files listed in SOURCE.md."""

import argparse
import json
from pathlib import Path

import numpy as np
from shapely import make_valid, set_precision, union_all
from shapely.geometry import LineString, MultiPolygon, box, mapping, shape
from shapely.ops import polygonize


ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_collection(filename, features):
    path = ROOT / "geojson" / filename
    # One record per line keeps generated changes reviewable.
    rows = [json.dumps(feature, ensure_ascii=False, separators=(",", ":")) for feature in features]
    path.write_text('{"type":"FeatureCollection","features":[\n' + ",\n".join(rows) + "\n]}\n", encoding="utf-8")


def polygons(geometry):
    if geometry.geom_type == "Polygon" and not geometry.is_empty:
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from polygons(part)


def polygonal(geometry):
    parts = list(polygons(make_valid(geometry)))
    return union_all(parts) if parts else MultiPolygon()


def feature(geometry, properties, tolerance):
    simplified = geometry.simplify(tolerance, preserve_topology=True)
    simplified = set_precision(simplified, 0.0001, mode="valid_output")
    return {"type": "Feature", "geometry": mapping(simplified), "properties": properties}


def build_world(stage):
    source = read(stage / "cliopatria.geojson")
    periods = []
    for item in source["features"]:
        props = item["properties"]
        start = max(props["FromYear"], 1900)
        end = min(props["ToYear"], 2024)
        if props["Type"] != "POLITY" or start > end:
            continue
        geometry = polygonal(shape(item["geometry"]))
        properties = {"NAME": props["Name"], "startYear": start, "endYear": end}
        periods.append(feature(geometry, properties, 0.035))
    for decade in range(1900, 2030, 10):
        entries = [item for item in periods if item["properties"]["startYear"] <= decade + 9
                   and item["properties"]["endYear"] >= decade]
        assert entries
        write_collection(f"cliopatria-{decade}.geojson", entries)

    source = read(stage / "natural-earth.json")
    modern = []
    for item in source["features"]:
        props = item["properties"]
        sovereign = props["SOVEREIGNT"]
        properties = {"NAME": props["ADMIN"], "SUBJECTO": sovereign}
        modern.append(feature(polygonal(shape(item["geometry"])), properties, 0.015))
    write_collection("natural-earth-modern.geojson", modern)

    # The treaty adopted the 50th parallel with later surveyed adjustments.
    # Cut the connected Sakhalin landmass at that latitude for a schematic view.
    russia = next(shape(item["geometry"]) for item in source["features"]
                  if item["properties"]["ADMIN"] == "Russia")
    island = next(part for part in polygons(russia)
                  if part.covers(box(142.70, 46.92, 142.75, 46.98).centroid))
    south_sakhalin = island.intersection(box(140, 45, 145, 50))
    write_collection("sakhalin-1905.geojson", [
        feature(south_sakhalin, {"name": "Southern Sakhalin ceded to Japan",
                                "layer": "transfer"}, 0.01),
    ])


def relation_polygon(relation):
    # Merge connected member ways before filling rings. Remove inner rings explicitly.
    def filled(role):
        ways = [LineString([(p["lon"], p["lat"]) for p in member["geometry"]])
                for member in relation["members"]
                if member["type"] == "way" and member["role"] == role]
        return union_all(list(polygonize(ways)))

    return polygonal(filled("outer").difference(filled("inner")))


def build_poland(stage):
    relations = {}
    for filename in ("poland-ohm.json", "poland-neighbors-ohm.json"):
        for relation in read(stage / filename)["elements"]:
            if relation["id"] in (2691478, 2693083, 2693084, 2704709, 2704716, 2741574, 2848241, 2848250, 2851157):
                relations[relation["id"]] = relation_polygon(relation)
    prewar = relations[2741574]

    def overlay(geometry, name, group, relation_ids=(), tone=None):
        geometry = polygonal(geometry)
        assert not geometry.is_empty, name
        properties = {"name": name, "layer": group, "relations": relation_ids}
        if tone:
            properties["tone"] = tone
        return feature(geometry, properties, 0.009)

    write_collection("poland-prewar.geojson", [
        overlay(prewar, "Second Polish Republic", "border", [2741574]),
        overlay(relations[2691478], "Free City of Danzig", "border", [2691478]),
    ])

    # Some source polygons share portions of a boundary or overlap. Use the
    # smaller named administrations first and isolate the 1939 additions.
    general_government = prewar.intersection(relations[2693083])
    lithuania = prewar.intersection(relations[2848250])
    soviet = prewar.intersection(relations[2848241].difference(relations[2851157]))
    soviet = soviet.difference(union_all([lithuania, general_government]))
    german = prewar.intersection(relations[2704716].difference(relations[2704709]))
    german = german.difference(union_all([general_government, soviet, lithuania]))
    occupation = [
        overlay(prewar, "Prewar Polish boundary", "border", [2741574]),
        overlay(german, "Annexed by Nazi Germany", "control", [2741574, 2704709, 2704716], "red"),
        overlay(general_government, "General Government", "control", [2741574, 2693083], "orange"),
        overlay(soviet, "Soviet annexation", "control", [2741574, 2848241, 2851157], "violet"),
        overlay(lithuania, "Vilnius region transferred to Lithuania", "transfer", [2741574, 2848250]),
    ]
    write_collection("poland-1939-occupation.geojson", occupation)
    write_collection("poland-1941-occupation.geojson", [
        overlay(prewar, "Prewar Polish boundary", "border", [2741574]),
        overlay(prewar.intersection(relations[2693084]), "Expanded General Government", "control", [2741574, 2693084], "orange"),
    ])

    path = ROOT / "geojson" / "world_1945.geojson"
    postwar = union_all([polygonal(shape(item["geometry"])) for item in read(path)["features"]
                        if item["properties"]["NAME"] == "Poland"])
    # Intersect with the respective neighboring state to suppress coastline
    # differences between the two sources in the transfer layer.
    western = postwar.difference(prewar).intersection(union_all([relations[2704709], relations[2691478]]))
    eastern = prewar.difference(postwar).intersection(union_all([relations[2848241], relations[2848250]]))
    write_collection("poland-1945-transfers.geojson", [
        overlay(prewar, "Prewar Polish boundary", "border", [2741574]),
        overlay(western, "Western and northern territories placed under Polish administration", "transfer", [2741574, 2704709, 2691478]),
        overlay(eastern, "Eastern territories incorporated into the Soviet Union", "transfer", [2741574, 2848241, 2848250], "violet"),
    ])

    interwar = union_all([shape(item["geometry"]) for item in read(ROOT / "geojson" / "cliopatria-1920.geojson")["features"]
                          if item["properties"]["NAME"] == "Second Polish Republic"
                          and item["properties"]["startYear"] <= 1923 <= item["properties"]["endYear"]])
    empires = read(ROOT / "geojson" / "world_1914.geojson")
    reconstructions = []
    for empire, tone in (("German Empire", "orange"), ("Austro-Hungarian Empire", "violet"), ("Russian Empire", "blue")):
        former = union_all([polygonal(shape(item["geometry"])) for item in empires["features"]
                            if item["properties"].get("NAME") == empire])
        if not former.is_empty:
            reconstructions.append(overlay(interwar.intersection(former), f"Former territory of the {empire}", "transfer", tone=tone))
    assert len(reconstructions) == 3
    write_collection("poland-after-ww1.geojson", reconstructions)


def trace(name, layer, tone, points, anchors=()):
    if anchors:
        # Fit a small-area affine transform from labeled cities on the source scan.
        pixels, places = zip(*anchors)
        transform, *_ = np.linalg.lstsq([(*xy, 1) for xy in pixels], places, rcond=None)
        points = np.array([(*xy, 1) for xy in points]) @ transform
    return feature(LineString(points), {"name": name, "layer": layer, "tone": tone}, 0.008)


def build_lines():
    # Pixel coordinates refer to West Point chart 23 resized to 1200 px wide.
    western = [
        ((314, 476), (2.352, 48.857)),  # Paris
        ((393, 159), (3.057, 50.630)),  # Lille
        ((554, 134), (4.352, 50.847)),  # Brussels
        ((713, 352), (6.131, 49.612)),  # Luxembourg
        ((628, 420), (5.384, 49.159)),  # Verdun
        ((518, 402), (4.032, 49.258)),  # Reims
    ]
    write_collection("western-front-1918.geojson", [
        trace("Front line at the armistice", "control", "red",
              [(488, 63), (484, 92), (489, 104), (484, 125), (491, 149), (494, 181),
               (509, 195), (525, 231), (535, 254), (540, 278), (558, 287), (575, 290),
               (586, 315), (593, 330), (611, 340), (621, 365), (646, 371), (681, 385),
               (699, 396), (712, 393)], western),
    ])
    # West Point chart 41, panel A, resized to 1250 px wide.
    eastern = [
        ((51, 479), (21.012, 52.230)),  # Warsaw
        ((169, 271), (30.335, 59.934)),  # Petrograd
        ((279, 376), (37.618, 55.756)),  # Moscow
        ((199, 460), (31.014, 52.434)),  # Gomel
        ((378, 562), (39.702, 47.235)),  # Rostov
        ((151, 659), (26.103, 44.427)),  # Bucharest
    ]
    write_collection("brest-litovsk-1918.geojson", [
        trace("December 1917 armistice line (selected segment)", "control", "red",
              [(91, 344), (101, 361), (124, 386), (137, 405), (133, 440), (137, 480),
               (128, 507), (132, 534), (139, 560), (142, 580), (141, 608), (155, 622),
               (188, 637), (203, 646), (219, 637)], eastern),
        trace("Eastern limit of Central Powers occupation (West Point reconstruction)", "transfer", "green",
              [(149, 331), (149, 362), (154, 403), (165, 436), (176, 464), (191, 483),
               (214, 494), (246, 501), (290, 509), (336, 517), (375, 527), (384, 534),
               (383, 542), (389, 551), (378, 562)], eastern),
    ])
    # West Point WWII European chart 55 resized to 1100 px wide.
    normandy = [
        ((289, 128), (-1.623, 49.639)),  # Cherbourg
        ((444, 351), (-1.091, 49.116)),  # Saint-Lô
        ((639, 323), (-0.370, 49.183)),  # Caen
        ((501, 282), (-0.702, 49.276)),  # Bayeux
        ((493, 471), (-1.194, 48.839)),  # Villedieu
        ((759, 229), (0.230, 49.422)),   # Honfleur
    ]
    write_collection("normandy-1944.geojson", [
        trace("Allied beachhead inland limit (approximate)", "control", "red",
              [(359, 246), (375, 253), (389, 262), (402, 267), (412, 270),
               (430, 270), (439, 283), (448, 290), (447, 305), (458, 311),
               (465, 325), (478, 329), (489, 354), (515, 360), (520, 345),
               (532, 333), (548, 328), (562, 334), (581, 320), (598, 310),
               (625, 300), (639, 302), (658, 313), (673, 307), (686, 285),
               (702, 263)], normandy),
    ])
    # West Point Korean War chart 15 resized to 1100 px wide.
    korea = [
        ((372, 439), (125.75, 39.03)),  # Pyongyang
        ((580, 436), (127.44, 39.15)),  # Wonsan
        ((546, 648), (126.98, 37.57)),  # Seoul
        ((241, 292), (124.39, 40.12)),  # Antung
        ((598, 339), (127.63, 39.83)),  # Hungnam
        ((820, 64), (129.78, 41.78)),  # Chongjin
    ]
    write_collection("korea-1950-front.geojson", [
        trace("UN line in the northeast, 5 December (selected segment)", "control", "red",
              [(561, 279), (593, 278), (610, 255), (624, 218), (638, 189), (652, 169),
               (675, 166), (702, 171), (738, 184), (763, 193), (783, 202)], korea),
    ])
    division = trace("Prewar division at the 38th parallel", "border", "blue", [(125.04, 38), (128.58, 38)])
    write_collection("korea-1950-division.geojson", [division])
    write_collection("korea-1953-armistice.geojson", [
        division,
        trace("Military Demarcation Line (schematic)", "transfer", "green",
              [(126.65, 37.80), (126.76, 37.97), (126.89, 37.97), (127.08, 38.25),
               (127.25, 38.30), (127.45, 38.32), (127.70, 38.34), (127.98, 38.32),
               (128.14, 38.46), (128.34, 38.56), (128.37, 38.61)]),
    ])
    write_collection("vietnam-1954-demarcation.geojson", [
        trace("Provisional military demarcation line (schematic)", "transfer", "green",
              [(106.65, 17.0), (106.79, 17.0), (106.91, 17.02), (107.02, 17.04),
               (107.10, 17.02), (107.18, 17.00), (107.25, 17.01), (107.33, 17.02)]),
    ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path, help="directory containing the source files")
    args = parser.parse_args()
    build_world(args.stage)
    build_poland(args.stage)
    build_lines()
