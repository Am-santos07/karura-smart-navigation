import json
from datetime import datetime, timezone
from pathlib import Path
import geopandas as gpd

RAW = Path("data/raw")
CLEAN = Path("data/clean")
CLEAN.mkdir(parents=True, exist_ok=True)

def keep_existing(gdf, cols):
    present = [c for c in cols if c in gdf.columns]
    return gdf[present + ["geometry"]].copy()

# 1. Boundary
boundary = gpd.read_file(RAW / "boundary.geojson").drop_duplicates(subset="geometry")
search_poly = boundary.to_crs(epsg=32737).buffer(100).to_crs(epsg=4326).iloc[0]
boundary.to_file(CLEAN / "boundary.geojson", driver="GeoJSON")

# 2. Trails — keep forest-friendly paths, drop highway edge noise
trails = gpd.read_file(RAW / "trails.geojson")
trails = trails[trails.geometry.type.isin(["LineString", "MultiLineString"])]
trails = trails.drop_duplicates(subset="geometry")

drop_types = {"trunk", "primary", "secondary", "tertiary", "residential", "unclassified"}
if "highway" in trails.columns:
    trails = trails[~trails["highway"].isin(drop_types)].copy()

trails = keep_existing(trails, ["name", "highway", "surface", "foot", "bicycle", "access", "ref"])
trails.to_file(CLEAN / "trails.geojson", driver="GeoJSON")

# 3. POIs — clip to Karura (+100m), deduplicate, convert polygons to center points
pois = gpd.read_file(RAW / "pois.geojson")
pois = pois[pois.geometry.intersects(search_poly)].copy()
pois = pois.drop_duplicates(subset="geometry")

# Convert any polygons/lines to centroids in meters (UTM 37S), then back to lat/lon
pois["geometry"] = pois.to_crs(epsg=32737).geometry.centroid.to_crs(epsg=4326)
pois = keep_existing(
    pois,
    ["name", "barrier", "tourism", "natural", "amenity", "leisure", "ref", "opening_hours", "description"],
)
pois["coords"] = pois.geometry.apply(lambda p: f"{p.y:.5f}, {p.x:.5f}")

# Split into 3 separate layers
def filter_col(df, col, values=None):
    if col not in df.columns:
        return df.iloc[0:0]
    return df[df[col].isin(values)] if values else df[df[col].notna()]

gates = filter_col(pois, "barrier", ["gate"]).copy()
attractions = pois[
    pois.index.isin(filter_col(pois, "tourism").index)
    | pois.index.isin(filter_col(pois, "natural").index)
].copy()
facilities = pois[
    pois.index.isin(filter_col(pois, "amenity").index)
    | pois.index.isin(filter_col(pois, "leisure").index)
].copy()

gates.to_file(CLEAN / "gates.geojson", driver="GeoJSON")
attractions.to_file(CLEAN / "attractions.geojson", driver="GeoJSON")
facilities.to_file(CLEAN / "facilities.geojson", driver="GeoJSON")

# 4. Save data date metadata
meta = {
    "source": "OpenStreetMap (Overpass)",
    "extracted_at_utc": datetime.now(timezone.utc).isoformat(),
}
(CLEAN / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

# 5. Print summary & gap list
print("=== CLEAN DATA SUMMARY ===")
print(f"Trails:      {len(trails)} (missing name: {trails['name'].isna().sum() if 'name' in trails else len(trails)})")
print(f"Gates:       {len(gates)} (missing name: {gates['name'].isna().sum() if 'name' in gates else len(gates)})")
print(f"Attractions: {len(attractions)} (missing name: {attractions['name'].isna().sum() if 'name' in attractions else len(attractions)})")
print(f"Facilities:  {len(facilities)} (missing name: {facilities['name'].isna().sum() if 'name' in facilities else len(facilities)})")
print("\nSaved clean GeoJSON layers to data/clean/")
