from pathlib import Path
import osmnx as ox

# 1. Create a folder for raw downloaded data
raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)

# 2. Ask OpenStreetMap for the Karura Forest boundary
place = "Karura Forest, Nairobi, Kenya"
boundary = ox.geocode_to_gdf(place)

# 3. Inspect what we got
print("Name:", boundary["display_name"].iloc[0])
print("Geometry type:", boundary.geometry.iloc[0].geom_type)

# 4. Save it as a GeoJSON file
boundary.to_file(raw_dir / "boundary.geojson", driver="GeoJSON")
print("Saved to data/raw/boundary.geojson")
