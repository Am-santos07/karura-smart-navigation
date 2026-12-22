from pathlib import Path
import geopandas as gpd
import osmnx as ox

raw_dir = Path("data/raw")

# 1. Reuse the boundary we already saved (saves an extra request)
boundary = gpd.read_file(raw_dir / "boundary.geojson")
polygon = boundary.geometry.iloc[0]

# 2. Try public Overpass servers until one responds
servers = [
    "https://overpass-api.de/api",
    "https://overpass.kumi.systems/api",
    "https://overpass.private.coffee/api",
]

ox.settings.requests_timeout = 180
trails = None

for server in servers:
    print(f"Trying {server} ...")
    ox.settings.overpass_url = server
    try:
        trails = ox.features_from_polygon(polygon, tags={"highway": True})
        print("Success!")
        break
    except Exception as e:
        print(f"Failed ({type(e).__name__}), trying next server...")

if trails is None:
    raise RuntimeError("All Overpass servers were busy. Wait a minute and re-run.")

# 3. Keep only lines (skip points like crossing markers)
trails = trails[trails.geometry.type.isin(["LineString", "MultiLineString"])]

print("\nTotal trail segments:", len(trails))
print("Columns found:", [c for c in ["name", "highway", "surface", "foot", "bicycle", "ref"] if c in trails.columns])
print("\nTypes of paths:")
print(trails["highway"].value_counts())

trails.to_file(raw_dir / "trails.geojson", driver="GeoJSON")
print("\nSaved to data/raw/trails.geojson")
