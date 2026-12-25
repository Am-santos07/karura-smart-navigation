import json
from pathlib import Path
import geopandas as gpd
import networkx as nx
from pyproj import Transformer
from shapely.geometry import LineString, MultiLineString

CLEAN = Path("data/clean")

# 1. Load cleaned trails in meters (UTM 37S)
trails = gpd.read_file(CLEAN / "trails.geojson").to_crs(epsg=32737)

SPEED_KMH = {
    "track": 5.0,
    "service": 5.0,
    "footway": 4.5,
    "path": 4.5,
    "steps": 2.5,
}

G = nx.Graph()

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

# 2. Convert nodes back to lat/lon with compact integer IDs (0..N-1)
to_wgs84 = Transformer.from_crs("EPSG:32737", "EPSG:4326", always_xy=True)

node_list = list(G.nodes())
node_to_id = {node: idx for idx, node in enumerate(node_list)}

nodes_latlon = []
for x, y in node_list:
    lon, lat = to_wgs84.transform(x, y)
    nodes_latlon.append([round(lat, 5), round(lon, 5)])

# 3. Build compact adjacency list: {id: [[neighbor_id, length_m, time_min], ...]}
adj = {}
for u, v, data in G.edges(data=True):
    uid = str(node_to_id[u])
    vid = str(node_to_id[v])
    lm = round(data["length_m"], 1)
    tm = round(data["time_min"], 2)
    adj.setdefault(uid, []).append([node_to_id[v], lm, tm])
    adj.setdefault(vid, []).append([node_to_id[u], lm, tm])

out_path = CLEAN / "routing_graph.json"
out_path.write_text(
    json.dumps({"nodes": nodes_latlon, "adj": adj}, separators=(",", ":")),
    encoding="utf-8",
)

size_kb = out_path.stat().st_size / 1024
print(f"Exported {len(nodes_latlon)} nodes and {G.number_of_edges()} edges")
print(f"Saved {out_path} ({size_kb:.1f} KB)")
