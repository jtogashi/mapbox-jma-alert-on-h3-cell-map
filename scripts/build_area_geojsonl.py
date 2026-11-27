# /// script
# requires-python = ">=3.10"
# dependencies = ["pyshp>=2.3,<4", "h3>=4.2,<5"]  # h3 is pulled in by the shared reader module
# ///
"""Convert the JMA "市町村等（気象警報等）" shapefile to line-delimited GeoJSON for Mapbox MTS.

One feature per line with properties code / name / region_name, which is the input format
the Mapbox Tiling Service expects for a tileset source.

Usage:
  uv run scripts/build_area_geojsonl.py
  uv run scripts/build_area_geojsonl.py --zip path/to/AreaInformationCity_weather_GIS.zip --out areas.geojsonl
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_h3_mapping import SOURCE_DIR, ensure_zip, read_areas  # noqa: E402

DEFAULT_OUT = SOURCE_DIR / "jma_warning_areas.geojsonl"
# 6 decimal places is about 0.1 m, far below what the tiles can show
PRECISION = 6


def round_coords(value):
  if isinstance(value, (int, float)):
    return round(value, PRECISION)
  return [round_coords(v) for v in value]


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  parser.add_argument("--zip", type=Path, help="local copy of the JMA shapefile zip (downloaded if omitted)")
  parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output line-delimited GeoJSON")
  args = parser.parse_args()

  areas = read_areas(ensure_zip(args.zip))
  args.out.parent.mkdir(parents=True, exist_ok=True)
  with args.out.open("w", encoding="utf-8") as f:
    for a in areas:
      geom = a["geometry"]
      feature = {
        "type": "Feature",
        "properties": {"code": a["code"], "name": a["name"], "region_name": a["region_name"]},
        "geometry": {"type": geom["type"], "coordinates": round_coords(geom["coordinates"])},
      }
      f.write(json.dumps(feature, ensure_ascii=False, separators=(",", ":")) + "\n")
  print(f"wrote {len(areas)} features to {args.out} ({args.out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
  main()
