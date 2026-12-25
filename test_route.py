from pathlib import Path
import geopandas as gpd
import networkx as nx
import pandas as pd
from shapely.geometry import LineString, MultiLineString, Point

CLEAN = Path("data/clean")

# 1. Load layers in meters (UTM 37S)
trails = gpd.read_file(CLEAN / "trails.geojson").to_crs(epsg=32737)
gates = gpd.read_file(CLEAN / "gates.geojson").to_crs(epsg=32737)
attractions = gpd.read_file(CLEAN / "attractions.geojson").to_crs(epsg=32737)

# 2. Build weighted graph (distance in meters + walking time in minutes)
G = nx.Graph()

SPEED_KMH = {
    "track": 5.0,
    "service": 5.0,
    "footway": 4.5,
    "path": 4.5,
    "steps": 2.5,
}

def snap_node(coord):
    return (round(coord[0], 0), round(coord[1], 0))

def add_line(line: LineString, row):
    hw = str(row.get("highway", "path"))
    speed_m_per_min = (SPEED_KMH.get(hw, 4.5) * 1000.0) / 60.0
    coords = list(line.coords)
    for i in range(len(coords) - 1):
        p1, p2 = coords[i], coords[i + 1]
        u, v = snap_node(p1), snap_node(p2)
        if u == v:
            continue
        length_m = LineString([p1, p2]).length
        G.add_edge(
            u,
            v,
            length_m=length_m,
            time_min=length_m / speed_m_per_min,
            highway=hw,
            name=str(row.get("name", "")) if pd.notna(row.get("name")) else "",
        )

for _, row in trails.iterrows():
    geom = row.geometry
    if isinstance(geom, LineString):
        add_line(geom, row)
    elif isinstance(geom, MultiLineString):
        for part in geom.geoms:
            add_line(part, row)

# Keep only the main connected trail network
main_nodes = max(nx.connected_components(G), key=len)
G = G.subgraph(main_nodes).copy()

def nearest_node(pt: Point):
    best_node = min(G.nodes, key=lambda n: (n[0] - pt.x) ** 2 + (n[1] - pt.y) ** 2)
    dist_m = ((best_node[0] - pt.x) ** 2 + (best_node[1] - pt.y) ** 2) ** 0.5
    return best_node, dist_m

# 3. Pick starting point: Lily Lake
lily = attractions[attractions["name"].astype(str).str.contains("Lily Lake", case=False, na=False)].iloc[0]
start_node, start_snap_m = nearest_node(lily.geometry)
print(f"Start: {lily['name']} (snapped {start_snap_m:.0f} m to nearest trail)\n")

# 4. Compute shortest distance & fastest time to every named gate
named_gates = gates[gates["name"].notna()].copy()
print(f"{'Gate':<32} {'Distance':>10} {'Time':>10} {'Snap':>8}")
print("-" * 64)

results = []
for _, g in named_gates.iterrows():
    end_node, end_snap_m = nearest_node(g.geometry)
    path_fast = nx.shortest_path(G, start_node, end_node, weight="time_min")
    dist_m = nx.path_weight(G, path_fast, weight="length_m")
    time_min = nx.path_weight(G, path_fast, weight="time_min")
    results.append((time_min, dist_m, end_snap_m, g["name"], path_fast))

# Sort from closest/fastest gate to farthest
results.sort(key=lambda r: r[0])
for time_min, dist_m, end_snap_m, name, _ in results:
    print(f"{name:<32} {dist_m/1000:>7.2f} km {time_min:>6.1f} min {end_snap_m:>5.0f} m")

# Save the fastest route (to the nearest named gate) as GeoJSON to preview next
best_time, best_dist, _, best_gate, best_path = results[0]
route_line = LineString(best_path)
route_gdf = gpd.GeoDataFrame(
    [{"from": lily["name"], "to": best_gate, "distance_km": round(best_dist / 1000, 2), "time_min": round(best_time, 1)}],
    geometry=[route_line],
    crs="EPSG:32737",
).to_crs(epsg=4326)
route_gdf.to_file(CLEAN / "test_route.geojson", driver="GeoJSON")
print(f"\nFastest gate from Lily Lake: {best_gate} ({best_dist/1000:.2f} km, ~{best_time:.1f} min)")
print("Saved route line -> data/clean/test_route.geojson")
