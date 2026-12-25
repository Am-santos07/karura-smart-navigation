from pathlib import Path
import geopandas as gpd
import networkx as nx
from shapely.geometry import LineString, MultiLineString

CLEAN = Path("data/clean")

# 1. Load your cleaned trails and project to meters (UTM Zone 37S for Nairobi)
trails = gpd.read_file(CLEAN / "trails.geojson").to_crs(epsg=32737)

# 2. Build an undirected graph (trails can be walked in both directions)
G = nx.Graph()

def snap_node(coord, precision=1):
    # Round X, Y to the nearest meter so endpoints that almost touch join together
    return (round(coord[0], 0), round(coord[1], 0))

def add_line(line: LineString, row):
    coords = list(line.coords)
    for i in range(len(coords) - 1):
        p1, p2 = coords[i], coords[i + 1]
        u = snap_node(p1)
        v = snap_node(p2)
        if u == v:
            continue
        seg = LineString([p1, p2])
        length_m = seg.length
        # Store length (meters) and basic walking time (minutes at 4.5 km/h = 75 m/min)
        G.add_edge(
            u,
            v,
            length_m=length_m,
            time_min=length_m / 75.0,
            highway=str(row.get("highway", "")),
            surface=str(row.get("surface", "")),
            name=str(row.get("name", "")),
        )

for _, row in trails.iterrows():
    geom = row.geometry
    if isinstance(geom, LineString):
        add_line(geom, row)
    elif isinstance(geom, MultiLineString):
        for part in geom.geoms:
            add_line(part, row)

# 3. Inspect network connectivity
components = sorted(nx.connected_components(G), key=len, reverse=True)
total_km = sum(data["length_m"] for _, _, data in G.edges(data=True)) / 1000.0

print(f"Nodes (junctions/points): {G.number_of_nodes()}")
print(f"Edges (trail segments):   {G.number_of_edges()}")
print(f"Total trail length:       {total_km:.2f} km")
print(f"Connected groups:         {len(components)}")
print("Nodes in top 5 groups:   ", [len(c) for c in components[:5]])
