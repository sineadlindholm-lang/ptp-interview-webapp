"""
One-time build step: download the official US Census 2022 cartographic
boundary file for 118th Congressional Districts, keep only Arizona (04),
Michigan (26), Pennsylvania (42), and Wisconsin (55), simplify the geometry,
and write a small `districts.geojson` used by the Streamlit app's choropleth.

The GeoJSON `GEOID` property (STATEFP + CD, e.g. "0401") matches the GEOID
the app builds from the Census API response, so the two join directly.

Requires geopandas (only needed to regenerate the file, NOT to run the app):
    pip install geopandas pyogrio
    python build_geojson.py
"""

import os

import geopandas as gpd

SOURCE = "https://www2.census.gov/geo/tiger/GENZ2022/shp/cb_2022_us_cd118_500k.zip"
STATES = ["04", "26", "42", "55"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "districts.geojson")


def main() -> None:
    print(f"Reading {SOURCE} …")
    gdf = gpd.read_file(SOURCE)
    sub = gdf[gdf["STATEFP"].isin(STATES)].copy()
    sub = sub.to_crs(epsg=4326)
    # Simplify to shrink the payload while preserving recognizable shapes.
    sub["geometry"] = sub["geometry"].simplify(0.005, preserve_topology=True)
    sub = sub[["GEOID", "STATEFP", "CD118FP", "NAMELSAD", "geometry"]]
    if os.path.exists(OUT):
        os.remove(OUT)
    sub.to_file(OUT, driver="GeoJSON")
    print(f"Wrote {len(sub)} districts to {OUT} "
          f"({os.path.getsize(OUT) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
