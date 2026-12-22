import json
from datetime import datetime, timezone
from pathlib import Path
import geopandas as gpd
import pandas as pd
import osmnx as ox

raw_dir = Path("data/raw")

# 1. Load boundary and make a 100m buffer around it
boundary = gpd.read_file(raw_dir / "boundary.geojson")
search_polygon = (
    boundary.to_crs(epsg=32737)
    .buffer(100)
    .to_crs(epsg=4326)
    .iloc[0]
)

# Print bbox so we can verify it's around Nairobi (-1.24, 36.82)
bbox = search_polygon.bounds  # (west, south, east, north)
print("Search bbox (W, S, E, N):", [round(x, 4) for x in bbox])

ox.settings.overpass_url = "https://overpass.kumi.systems/api"
ox.settings.requests_timeout = 180

tag_groups = {
    "gates": {"barrier": "gate"},
    "attractions": {
        "tourism": True,
        "natural": ["waterfall", "cave_entrance"],
    },
    "facilities": {
        "amenity": ["toilets", "parking", "cafe", "restaurant", "shelter", "bench", "drinking_water"],
        "leisure": ["picnic_site", "picnic_table"],
    },
}

parts = []
for group_name, tags in tag_groups.items():
    print(f"Fetching {group_name} ...")
    try:
        # Query simple bounding box, then clip locally to our forest polygon
        gdf = ox.features_from_bbox(bbox=bbox, tags=tags)
        gdf = gdf[gdf.geometry.intersects(search_polygon)].copy()
        gdf["group"] = group_name
        print(f"  Found {len(gdf)} {group_name}")
        if not gdf.empty:
            parts.append(gdf)
    except ox._errors.InsufficientResponseError:
        print(f"  None found on OSM for {group_name}")
    except Exception as e:
        print(f"  Error fetching {group_name}: {type(e).__name__} - {e}")

if not parts:
    raise RuntimeError("No POIs returned.")

pois = pd.concat(parts, ignore_index=False)
pois = gpd.GeoDataFrame(pois, crs="EPSG:4326")
pois.to_file(raw_dir / "pois.geojson", driver="GeoJSON")

meta = {
    "source": "OpenStreetMap",
    "extracted_at_utc": datetime.now(timezone.utc).isoformat(),
    "place": "Karura Forest, Nairobi, Kenya",
}
(raw_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

print(f"\nTotal saved: {len(pois)} POIs -> data/raw/pois.geojson")
print("Recorded extraction date -> data/raw/metadata.json")
