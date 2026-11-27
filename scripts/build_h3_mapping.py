# /// script
# requires-python = ">=3.10"
# dependencies = ["h3>=4.2,<5", "pyshp>=2.3,<4"]
# ///
"""Build a SQLite table that maps JMA warning areas (市町村等) to H3 cells.

Warning areas and H3 cells rarely change, so the mapping is computed once here
and consumers only need to look up cell IDs for the latest XML.

Source polygons: the official JMA GIS data "市町村等（気象警報等）" shapefile
(https://www.data.jma.go.jp/developer/gis.html). The zip is downloaded into
data/source/ on first run and reused afterwards.

Usage:
  uv run scripts/build_h3_mapping.py                 # resolutions 5, 6 (demo size)
  uv run scripts/build_h3_mapping.py --res 7 8       # pick resolutions
  uv run scripts/build_h3_mapping.py --zip path/to/AreaInformationCity_weather_GIS.zip
"""

import argparse
import datetime as dt
import io
import sqlite3
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import h3
import shapefile

ROOT = Path(__file__).resolve().parent.parent
GIS_URL = "https://www.data.jma.go.jp/developer/gis/20260226_AreaInformationCity_weather_GIS.zip"
DEFAULT_OUT = ROOT / "data" / "jma_h3.sqlite"
SOURCE_DIR = ROOT / "data" / "source"

SCHEMA = """
CREATE TABLE meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
-- JMA warning areas (気象・地震・火山情報／市町村等, 7-digit code)
CREATE TABLE areas (
  code        TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  region_name TEXT NOT NULL
);
-- Many-to-many: every H3 cell that overlaps an area, one row per (cell, area)
CREATE TABLE area_cells (
  area_code  TEXT    NOT NULL REFERENCES areas(code),
  resolution INTEGER NOT NULL,
  h3         TEXT    NOT NULL,
  PRIMARY KEY (resolution, h3, area_code)
) WITHOUT ROWID;
CREATE INDEX area_cells_by_area ON area_cells (resolution, area_code);
"""


def ensure_zip(path: Path | None) -> Path:
  if path:
    return path
  path = SOURCE_DIR / GIS_URL.rsplit("/", 1)[-1]
  if not path.exists():
    print(f"download {GIS_URL}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    urllib.request.urlretrieve(GIS_URL, tmp)
    tmp.replace(path)
  return path


def read_areas(zip_path: Path) -> list[dict]:
  """Read (code, name, region_name, geometry) from the shapefile inside the zip."""
  with zipfile.ZipFile(zip_path) as z:
    # Member names are Japanese; pick the parts by extension
    parts = {i.filename.rsplit(".", 1)[-1].lower(): i.filename for i in z.infolist() if "." in i.filename}
    reader = shapefile.Reader(
      shp=io.BytesIO(z.read(parts["shp"])),
      shx=io.BytesIO(z.read(parts["shx"])),
      dbf=io.BytesIO(z.read(parts["dbf"])),
      encoding="utf-8",
    )
    areas = []
    for rec in reader.iterShapeRecords():
      code = rec.record["regioncode"].strip()
      # A few polygons have no area code (not part of any warning area); skip them
      if not code:
        continue
      areas.append({
        "code": code,
        "name": rec.record["name"].strip(),
        "region_name": rec.record["regionname"].strip(),
        "geometry": rec.shape.__geo_interface__,
      })
  return areas


def cells_for_area(args: tuple[dict, list[int]]) -> list[tuple[str, int, str]]:
  area, resolutions = args
  # The shapefile has no .prj; JMA GIS data uses JGD2011 lon/lat, treated as WGS84 (< 1 m apart)
  shape = h3.geo_to_h3shape(area["geometry"])
  rows = []
  for res in resolutions:
    # 'overlap' keeps every cell touching the area, so coasts and small islands are not dropped
    cells = h3.h3shape_to_cells_experimental(shape, res, contain="overlap")
    rows += [(area["code"], res, c) for c in cells]
  return rows


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  parser.add_argument("--res", type=int, nargs="+", default=[5, 6], help="H3 resolutions to build")
  parser.add_argument("--zip", type=Path, help="local copy of the JMA shapefile zip (downloaded if omitted)")
  parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output SQLite file")
  args = parser.parse_args()

  zip_path = ensure_zip(args.zip)
  print(f"read {zip_path}")
  areas = read_areas(zip_path)
  print(f"{len(areas)} polygons")

  args.out.parent.mkdir(parents=True, exist_ok=True)
  tmp = args.out.with_suffix(".tmp")
  tmp.unlink(missing_ok=True)
  db = sqlite3.connect(tmp)
  db.executescript(SCHEMA)
  # Some areas consist of several polygons; keep one row per code
  db.executemany(
    "INSERT OR IGNORE INTO areas (code, name, region_name) VALUES (?, ?, ?)",
    [(a["code"], a["name"], a["region_name"]) for a in areas],
  )

  with ProcessPoolExecutor() as pool:
    for i, rows in enumerate(pool.map(cells_for_area, [(a, args.res) for a in areas], chunksize=4), 1):
      # A cell can be listed by several polygons of the same area; keep one row
      db.executemany("INSERT OR IGNORE INTO area_cells (area_code, resolution, h3) VALUES (?, ?, ?)", rows)
      if i % 200 == 0:
        print(f"  {i}/{len(areas)}")

  for res in args.res:
    pairs, cells = db.execute(
      "SELECT count(*), count(DISTINCT h3) FROM area_cells WHERE resolution = ?", (res,)
    ).fetchone()
    print(f"res {res}: {pairs} area-cell pairs, {cells} distinct cells")

  db.executemany(
    "INSERT INTO meta (key, value) VALUES (?, ?)",
    [
      ("built_at", dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")),
      ("h3_version", h3.__version__),
      ("resolutions", ",".join(map(str, args.res))),
      ("containment", "overlap"),
      ("area_source", GIS_URL),
    ],
  )
  db.commit()
  db.execute("VACUUM")
  db.close()
  tmp.replace(args.out)
  print(f"wrote {args.out} ({args.out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
  main()
