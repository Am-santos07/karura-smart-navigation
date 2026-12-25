import json
from pathlib import Path
import geopandas as gpd
import pandas as pd
import folium
from folium.plugins import LocateControl, Search

CLEAN = Path("data/clean")
meta = json.loads((CLEAN / "metadata.json").read_text(encoding="utf-8"))
checked_date = meta["extracted_at_utc"][:10]

# 1. Load cleaned layers
boundary = gpd.read_file(CLEAN / "boundary.geojson")
trails = gpd.read_file(CLEAN / "trails.geojson")
gates = gpd.read_file(CLEAN / "gates.geojson")
attractions = gpd.read_file(CLEAN / "attractions.geojson")
facilities = gpd.read_file(CLEAN / "facilities.geojson")
junctions = gpd.read_file(CLEAN / "junctions.geojson")

# 2. Center map on Karura Forest
center = boundary.to_crs(epsg=32737).centroid.to_crs(epsg=4326).iloc[0]

m = folium.Map(
    location=[center.y, center.x],
    zoom_start=14,
    tiles=None,
    control_scale=True,
)

# Free, no-API-key basemaps
folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
    attr="Tiles © Esri — Sources: Esri, OpenStreetMap contributors",
    name="Topo Map",
    show=True,
).add_to(m)

folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr="Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics",
    name="Satellite",
    show=False,
).add_to(m)

folium.TileLayer(
    tiles="OpenStreetMap",
    name="OpenStreetMap",
    show=False,
).add_to(m)

def make_popup_html(row, fields, fallback):
    lines = []
    for col, label in fields:
        if col in row:
            val = row[col]
            if pd.notna(val) and str(val).strip() not in ("", "nan", "None"):
                lines.append(f"<b>{label}:</b> {val}")
    return "<br>".join(lines) if lines else f"<i>{fallback}</i>"

def walk_button(lat, lon):
    url = f"https://www.google.com/maps/dir/?api=1&destination={lat:.6f},{lon:.6f}&travelmode=walking"
    return (
        f'<a href="{url}" target="_blank" '
        f'style="display:inline-block;margin-top:8px;padding:6px 12px;'
        f'background:#1b5e20;color:#fff;text-decoration:none;'
        f'border-radius:4px;font-weight:bold;font-size:12px;">'
        f'Walk here</a>'
    )

# 3. Forest Boundary
fg_boundary = folium.FeatureGroup(name="Forest Boundary", show=True)
folium.GeoJson(
    boundary,
    style_function=lambda _: {
        "color": "#1b5e20",
        "weight": 3,
        "fillColor": "#2e7d32",
        "fillOpacity": 0.06,
    },
).add_to(fg_boundary)
fg_boundary.add_to(m)

# 4. Trails
trail_fields = [
    ("name", "Name"),
    ("ref", "Junction/Ref"),
    ("route_class", "Category"),
    ("highway", "OSM Type"),
    ("surface", "Surface"),
    ("foot", "Walking"),
    ("bicycle", "Cycling"),
    ("access", "Access"),
]
fg_trails = folium.FeatureGroup(name="Trails", show=True)
for _, row in trails.iterrows():
    html = make_popup_html(row, trail_fields, "Unconfirmed OSM trail (no details yet)")
    folium.GeoJson(
        row.geometry,
        style_function=(lambda _, rc=str(row.get("route_class", "Forest Trail")): (
            {"color": "#6d4c41", "weight": 3.0, "opacity": 0.95} if rc == "Forest Trail"
            else {"color": "#546e7a", "weight": 2.0, "dashArray": "5, 5", "opacity": 0.85} if rc == "Access Road"
            else {"color": "#90a4ae", "weight": 1.5, "opacity": 0.55}
        )),
        tooltip=str(row["name"]) if "name" in row and pd.notna(row["name"]) else None,
        popup=folium.Popup(html, max_width=260),
    ).add_to(fg_trails)
fg_trails.add_to(m)

# 5. Point layers with Walk here button in every popup
poi_fields = [
    ("name", "Name"),
    ("ref", "Junction/Ref"),
    ("barrier", "Barrier"),
    ("tourism", "Tourism"),
    ("natural", "Natural"),
    ("amenity", "Amenity"),
    ("leisure", "Leisure"),
    ("opening_hours", "Hours"),
    ("description", "Description"),
    ("coords", "Coordinates"),
]

def add_poi_layer(gdf, layer_name, color, icon_name):
    fg = folium.FeatureGroup(name=layer_name, show=True)
    for _, row in gdf.iterrows():
        html = make_popup_html(row, poi_fields, "Unconfirmed OSM feature")
        html += "<br>" + walk_button(row.geometry.y, row.geometry.x)
        folium.Marker(
            location=[row.geometry.y, row.geometry.x],
            icon=folium.Icon(color=color, icon=icon_name, prefix="fa"),
            popup=folium.Popup(html, max_width=260),
            tooltip=row["name"] if "name" in row and pd.notna(row["name"]) else layer_name[:-1],
        ).add_to(fg)
    fg.add_to(m)
    return fg

fg_gates = add_poi_layer(gates, "Gates", "green", "sign-in")
fg_attractions = add_poi_layer(attractions, "Attractions", "orange", "star")
# Facilities with specific small icons instead of a shared "i"
def facility_badge(row):
    amenity = str(row.get("amenity", "")).strip().lower()
    leisure = str(row.get("leisure", "")).strip().lower()

    if amenity == "toilets":
        bg, inner = "#00838f", "WC"
    elif amenity == "parking":
        bg, inner = "#1565c0", "P"
    elif amenity in ("cafe", "restaurant"):
        bg, inner = "#d84315", '<i class="fa fa-cutlery"></i>'
    elif leisure in ("picnic_site", "picnic_table"):
        bg, inner = "#2e7d32", '<i class="fa fa-tree"></i>'
    elif amenity == "drinking_water":
        bg, inner = "#0288d1", '<i class="fa fa-tint"></i>'
    elif amenity == "shelter":
        bg, inner = "#6d4c41", '<i class="fa fa-home"></i>'
    elif amenity == "bench":
        return (
            '<div style="background:#78909c;width:10px;height:10px;'
            'border-radius:50%;border:1.5px solid #fff;'
            'box-shadow:0 1px 2px rgba(0,0,0,0.35);"></div>',
            (12, 12),
            (6, 6),
        )
    else:
        bg, inner = "#455a64", '<i class="fa fa-info"></i>'

    html = (
        f'<div style="background:{bg};color:#fff;font-size:9px;font-weight:bold;'
        f'width:22px;height:22px;line-height:20px;text-align:center;border-radius:50%;'
        f'border:1.5px solid #fff;box-shadow:0 1px 3px rgba(0,0,0,0.4);">{inner}</div>'
    )
    return html, (22, 22), (11, 11)

fg_facilities = folium.FeatureGroup(name="Facilities", show=True)
for _, row in facilities.iterrows():
    html = make_popup_html(row, poi_fields, "Unconfirmed OSM facility")
    html += "<br>" + walk_button(row.geometry.y, row.geometry.x)
    icon_html, isize, ianchor = facility_badge(row)
    tip = (
        str(row["name"])
        if "name" in row and pd.notna(row["name"])
        else str(row.get("amenity") or row.get("leisure") or "Facility").replace("_", " ").title()
    )
    folium.Marker(
        location=[row.geometry.y, row.geometry.x],
        icon=folium.DivIcon(html=icon_html, icon_size=isize, icon_anchor=ianchor),
        popup=folium.Popup(html, max_width=260),
        tooltip=tip,
    ).add_to(fg_facilities)
fg_facilities.add_to(m)

# Trail Junction Signposts (clean small numbered badges)
fg_junctions = folium.FeatureGroup(name="Junctions (Trail Posts)", show=True)
for _, row in junctions.iterrows():
    jno = str(row.get("junction_no", "")).strip() or str(row.get("name", "")).replace("Junction ", "")
    html = make_popup_html(row, poi_fields, "Karura trail junction signpost")
    html += "<br>" + walk_button(row.geometry.y, row.geometry.x)
    icon_html = (
        f'<div style="background:#6a1b9a;color:#fff;font-size:10px;font-weight:bold;'
        f'min-width:22px;height:22px;line-height:22px;text-align:center;border-radius:50%;'
        f'border:1.5px solid #fff;box-shadow:0 1px 3px rgba(0,0,0,0.4);padding:0 3px;">{jno}</div>'
    )
    folium.Marker(
        location=[row.geometry.y, row.geometry.x],
        icon=folium.DivIcon(html=icon_html, icon_size=(24, 24), icon_anchor=(12, 12)),
        popup=folium.Popup(html, max_width=260),
        tooltip=str(row.get("name", f"Junction {jno}")),
    ).add_to(fg_junctions)
fg_junctions.add_to(m)

# 6. Hidden Search Index + Search bar that AUTO-OPENS popup with "Walk here"
searchable_parts = []
for gdf, cat in [(gates, "Gate"), (attractions, "Attraction"), (facilities, "Facility"), (junctions, "Trail Junction")]:
    if not gdf.empty and "name" in gdf.columns:
        named = gdf[gdf["name"].notna() & (gdf["name"].astype(str).str.strip() != "")].copy()
        named["category"] = cat
        searchable_parts.append(named[["name", "category", "geometry"]])

# Add named trails (one midpoint per unique trail name) to Search Index
if not trails.empty and "name" in trails.columns:
    NON_TRAIL_ROADS = {
    "balozi drive", "coffee garden drive", "icraf road", "jacaranda brook",
    "limuru road", "old kiambu road", "peponi gardens", "pipeline estate road",
    "ridgeways springs", "soweto road", "tara road", "thigiri close",
    "thigiri gardens", "thigiri grove", "thigiri lane", "thika road",
    "unmarked road", "whispers avenue",
}
t_named = trails[
    trails["name"].notna()
    & (trails["name"].astype(str).str.strip() != "")
    & (trails["route_class"] == "Forest Trail")
].copy()
t_named = t_named.drop_duplicates(subset=["name"])
t_named_m = t_named.to_crs(epsg=32737)
t_named["geometry"] = t_named_m.geometry.interpolate(0.5, normalized=True).to_crs(epsg=4326)
t_named["category"] = "Trail"
searchable_parts.append(t_named[["name", "category", "geometry"]])

if searchable_parts:
    searchable = gpd.GeoDataFrame(pd.concat(searchable_parts, ignore_index=True), crs="EPSG:4326")
    search_layer = folium.GeoJson(
        searchable,
        name="Search Index",
        show=True,
        control=False,
        marker=folium.CircleMarker(radius=0, opacity=0, fill_opacity=0),
    ).add_to(m)

    search_ctrl = Search(
        layer=search_layer,
        geom_type="Point",
        search_label="name",
        placeholder="Search trails, gates, attractions...",
        collapsed=False,
    ).add_to(m)

    # Auto-open a popup with "Walk here" when a user selects a search result
    auto_popup_js = f"""
    <script>
    window.addEventListener("load", function() {{
        setTimeout(function() {{
            var mapObj = {m.get_name()};
            var searchObj = {search_ctrl.get_name()};
            searchObj.on("search:locationfound", function(e) {{
                var lat = e.latlng.lat.toFixed(6);
                var lon = e.latlng.lng.toFixed(6);
                var name = (e.layer && e.layer.feature && e.layer.feature.properties.name) || e.text || "Selected place";
                var cat = (e.layer && e.layer.feature && e.layer.feature.properties.category) || "";
                var url = "https://www.google.com/maps/dir/?api=1&destination=" + lat + "," + lon + "&travelmode=walking";
                var html = "<b>" + name + "</b>"
                    + (cat ? "<br><i>" + cat + "</i>" : "")
                    + "<br><small>" + lat + ", " + lon + "</small>"
                    + '<br><a href="' + url + '" target="_blank" '
                    + 'style="display:inline-block;margin-top:8px;padding:6px 12px;'
                    + 'background:#1b5e20;color:#fff;text-decoration:none;'
                    + 'border-radius:4px;font-weight:bold;font-size:12px;">Walk here</a>';
                L.popup({{maxWidth: 240}}).setLatLng(e.latlng).setContent(html).openOn(mapObj);
            }});
        }}, 400);
    }});
    </script>
    """
    m.get_root().html.add_child(folium.Element(auto_popup_js))

# 7. Live GPS + Layer toggle
LocateControl(auto_start=False, flyTo=True, strings={"title": "Show my location"}).add_to(m)
folium.LayerControl(collapsed=True).add_to(m)

# 8. Disclaimer & data date badge
disclaimer = f"""
<div style="
    position: fixed; bottom: 28px; left: 10px; z-index: 9997;
    background: rgba(255,255,255,0.94); padding: 7px 11px;
    border-radius: 6px; font-size: 10px; max-width: min(265px, 52vw);
    box-shadow: 0 1px 4px rgba(0,0,0,0.25); font-family: sans-serif; line-height: 1.35;">
    <b>Karura Smart Navigation</b> (independent)<br>
    Data extracted: {checked_date} from © OpenStreetMap contributors (unconfirmed until field-checked).<br>
    GPS may be inaccurate under tree cover. This map does not replace rangers or emergency help.
</div>
"""
m.get_root().html.add_child(folium.Element(disclaimer))

# === FASTEST TRAIL ROUTING PANEL ===
routing_graph = json.loads((CLEAN / "routing_graph.json").read_text(encoding="utf-8"))

# Build unique named options for the Start dropdown and Gates dropdown
gate_options = []
if not gates.empty and "name" in gates.columns:
    seen_gates = set()
    for _, row in gates[gates["name"].notna()].sort_values("name").iterrows():
        nm = str(row["name"]).strip()
        if nm and nm not in seen_gates:
            seen_gates.add(nm)
            gate_options.append({"name": nm, "lat": round(row.geometry.y, 5), "lon": round(row.geometry.x, 5)})

place_options = []
seen_places = set()
for gdf, cat in [(attractions, "Attraction"), (facilities, "Facility")]:
    if not gdf.empty and "name" in gdf.columns:
        for _, row in gdf[gdf["name"].notna()].sort_values("name").iterrows():
            nm = str(row["name"]).strip()
            if nm and nm not in seen_places:
                seen_places.add(nm)
                place_options.append({"name": nm, "cat": cat, "lat": round(row.geometry.y, 5), "lon": round(row.geometry.x, 5)})

import re as _re
def _jkey(val):
    m = _re.match(r"^Junction (\d+)([a-zA-Z]?)$", str(val).strip())
    return (int(m.group(1)), m.group(2).lower()) if m else (9999, str(val))

if not junctions.empty and "name" in junctions.columns:
    j_rows = sorted(junctions[junctions["name"].notna()].iterrows(), key=lambda r: _jkey(r[1]["name"]))
    for _, row in j_rows:
        nm = str(row["name"]).strip()
        if nm and nm not in seen_places:
            seen_places.add(nm)
            place_options.append({"name": nm, "cat": "Trail Junction", "lat": round(row.geometry.y, 5), "lon": round(row.geometry.x, 5)})

routing_widget = """
<div id="route-panel" style="
    position: fixed; bottom: 34px; right: 10px; z-index: 9999;
    background: rgba(255,255,255,0.96); padding: 10px 12px;
    border-radius: 8px; font-family: sans-serif; font-size: 12px;
    width: min(240px, calc(100vw - 24px)); box-shadow: 0 2px 8px rgba(0,0,0,0.28);">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
        <b style="color:#1b5e20;font-size:13px;">Find Fastest Trail</b>
        <button id="route-toggle-btn" type="button" style="border:none;background:none;cursor:pointer;font-size:14px;color:#555;" title="Minimize">&minus;</button>
    </div>
    <div id="route-body">
        <label style="display:block;font-weight:bold;margin-top:4px;">From</label>
        <select id="route-start" style="width:100%;padding:4px;margin-top:2px;border:1px solid #ccc;border-radius:4px;">
            <option value="__GPS__">My live GPS location</option>
        </select>
        <label style="display:block;font-weight:bold;margin-top:6px;">To Gate</label>
        <select id="route-gate" style="width:100%;padding:4px;margin-top:2px;border:1px solid #ccc;border-radius:4px;">
            <option value="__AUTO__">Nearest / Fastest Gate</option>
        </select>
        <div style="display:flex;gap:6px;margin-top:8px;">
            <button id="route-go-btn" type="button" style="flex:1;padding:6px;background:#1b5e20;color:#fff;border:none;border-radius:4px;font-weight:bold;cursor:pointer;">Find Route</button>
            <button id="route-clear-btn" type="button" style="padding:6px 10px;background:#eee;color:#333;border:1px solid #ccc;border-radius:4px;cursor:pointer;">Clear</button>
        </div>
        <div id="route-result" style="margin-top:7px;font-size:11.5px;line-height:1.4;color:#222;"></div>
    </div>
</div>

<script>
(function() {
    var GRAPH = __GRAPH_JSON__;
    var GATES = __GATES_JSON__;
    var PLACES = __PLACES_JSON__;

    var startSel = document.getElementById("route-start");
    var gateSel = document.getElementById("route-gate");
    var resultDiv = document.getElementById("route-result");
    var toggleBtn = document.getElementById("route-toggle-btn");
    var routeBody = document.getElementById("route-body");

    PLACES.forEach(function(pl, idx) {
        var opt = document.createElement("option");
        opt.value = String(idx);
        opt.textContent = pl.name;
        startSel.appendChild(opt);
    });

    GATES.forEach(function(gt, idx) {
        var opt = document.createElement("option");
        opt.value = String(idx);
        opt.textContent = gt.name;
        gateSel.appendChild(opt);
    });

    toggleBtn.addEventListener("click", function() {
        if (routeBody.style.display === "none") {
            routeBody.style.display = "block";
            toggleBtn.innerHTML = "&minus;";
        } else {
            routeBody.style.display = "none";
            toggleBtn.textContent = "+";
        }
    });

    function haversineM(lat1, lon1, lat2, lon2) {
        var R = 6371000;
        var toRad = Math.PI / 180;
        var dLat = (lat2 - lat1) * toRad;
        var dLon = (lon2 - lon1) * toRad;
        var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
                Math.cos(lat1 * toRad) * Math.cos(lat2 * toRad) *
                Math.sin(dLon / 2) * Math.sin(dLon / 2);
        return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }

    function nearestNode(lat, lon) {
        var bestIdx = 0;
        var bestDist = Infinity;
        for (var i = 0; i < GRAPH.nodes.length; i++) {
            var nd = GRAPH.nodes[i];
            var d = haversineM(lat, lon, nd[0], nd[1]);
            if (d < bestDist) {
                bestDist = d;
                bestIdx = i;
            }
        }
        return { id: bestIdx, distM: bestDist };
    }

    // Dijkstra shortest-time algorithm
    function dijkstra(startId, endId) {
        var n = GRAPH.nodes.length;
        var distT = new Float64Array(n).fill(Infinity);
        var distM = new Float64Array(n).fill(Infinity);
        var prev = new Int32Array(n).fill(-1);
        var visited = new Uint8Array(n);
        distT[startId] = 0;
        distM[startId] = 0;

        for (var step = 0; step < n; step++) {
            var u = -1;
            var best = Infinity;
            for (var i = 0; i < n; i++) {
                if (!visited[i] && distT[i] < best) {
                    best = distT[i];
                    u = i;
                }
            }
            if (u === -1 || u === endId) break;
            visited[u] = 1;
            var edges = GRAPH.adj[String(u)] || [];
            for (var e = 0; e < edges.length; e++) {
                var v = edges[e][0];
                var lenM = edges[e][1];
                var tMin = edges[e][2];
                var alt = distT[u] + tMin;
                if (alt < distT[v]) {
                    distT[v] = alt;
                    distM[v] = distM[u] + lenM;
                    prev[v] = u;
                }
            }
        }

        if (distT[endId] === Infinity) return null;
        var path = [];
        var cur = endId;
        while (cur !== -1) {
            path.push(GRAPH.nodes[cur]);
            cur = prev[cur];
        }
        path.reverse();
        return { path: path, distM: distM[endId], timeMin: distT[endId] };
    }

    var routeLayer = null;
    function clearRoute() {
        var mapObj = __MAP_NAME__;
        if (routeLayer) {
            mapObj.removeLayer(routeLayer);
            routeLayer = null;
        }
        resultDiv.innerHTML = "";
    }

    function runRouting(startLat, startLon, startLabel) {
        var mapObj = __MAP_NAME__;
        clearRoute();
        var s = nearestNode(startLat, startLon);

        var candidates = gateSel.value === "__AUTO__"
            ? GATES
            : [GATES[parseInt(gateSel.value, 10)]];

        var bestRes = null;
        var bestGate = null;
        var bestEndSnap = 0;

        for (var i = 0; i < candidates.length; i++) {
            var gt = candidates[i];
            var e = nearestNode(gt.lat, gt.lon);
            var res = dijkstra(s.id, e.id);
            if (res && (!bestRes || res.timeMin < bestRes.timeMin)) {
                bestRes = res;
                bestGate = gt;
                bestEndSnap = e.distM;
            }
        }

        if (!bestRes) {
            resultDiv.innerHTML = '<span style="color:#c62828;">No connected trail found.</span>';
            return;
        }

        var layers = [
            L.polyline(bestRes.path, { color: "#00e5ff", weight: 9, opacity: 0.7 }),
            L.polyline(bestRes.path, { color: "#1565c0", weight: 4, opacity: 1.0 }),
        ];
        // Dashed connector if start or gate sits off the mapped OSM trail
        var startNodePt = bestRes.path[0];
        var endNodePt = bestRes.path[bestRes.path.length - 1];
        if (s.distM > 15) {
            layers.push(L.polyline([[startLat, startLon], startNodePt], { color: "#e65100", weight: 3, dashArray: "6, 8" }));
        }
        if (bestEndSnap > 15) {
            layers.push(L.polyline([endNodePt, [bestGate.lat, bestGate.lon]], { color: "#e65100", weight: 3, dashArray: "6, 8" }));
        }
        layers.push(L.circleMarker([startLat, startLon], { radius: 6, color: "#fff", fillColor: "#2e7d32", fillOpacity: 1, weight: 2 }));
        layers.push(L.circleMarker([bestGate.lat, bestGate.lon], { radius: 7, color: "#fff", fillColor: "#d32f2f", fillOpacity: 1, weight: 2 }));
        routeLayer = L.layerGroup(layers).addTo(mapObj);

        var allPts = bestRes.path.concat([[startLat, startLon], [bestGate.lat, bestGate.lon]]);
        mapObj.fitBounds(L.polyline(allPts).getBounds(), { padding: [50, 50] });

        var warn = "";
        if (s.distM > 80 || bestEndSnap > 80) {
            warn = '<br><span style="color:#e65100;">Note: start/gate is ' +
                Math.round(Math.max(s.distM, bestEndSnap)) + ' m off mapped trails.</span>';
        }

        resultDiv.innerHTML =
            '<b>' + startLabel + ' &rarr; ' + bestGate.name + '</b><br>' +
            'Distance: <b>' + (bestRes.distM / 1000).toFixed(2) + ' km</b><br>' +
            'Est. walking time: <b>~' + bestRes.timeMin.toFixed(1) + ' min</b>' +
            warn;
    }

    document.getElementById("route-go-btn").addEventListener("click", function() {
        if (startSel.value === "__GPS__") {
            if (!navigator.geolocation) {
                resultDiv.innerHTML = '<span style="color:#c62828;">GPS not supported in this browser.</span>';
                return;
            }
            resultDiv.innerHTML = "Getting your GPS location...";
            navigator.geolocation.getCurrentPosition(
                function(pos) {
                    runRouting(pos.coords.latitude, pos.coords.longitude, "Your GPS");
                },
                function() {
                    resultDiv.innerHTML = '<span style="color:#c62828;">GPS denied or unavailable. Pick a place from the list instead.</span>';
                },
                { enableHighAccuracy: true, timeout: 10000 }
            );
        } else {
            var pl = PLACES[parseInt(startSel.value, 10)];
            runRouting(pl.lat, pl.lon, pl.name);
        }
    });

    document.getElementById("route-clear-btn").addEventListener("click", clearRoute);
})();
</script>
"""

routing_widget = (
    routing_widget
    .replace("__GRAPH_JSON__", json.dumps(routing_graph, separators=(",", ":")))
    .replace("__GATES_JSON__", json.dumps(gate_options, separators=(",", ":")))
    .replace("__PLACES_JSON__", json.dumps(place_options, separators=(",", ":")))
    .replace("__MAP_NAME__", m.get_name())
)
m.get_root().html.add_child(folium.Element(routing_widget))

# === ZOOM DECLUTTER ===
zoom_declutter_js = f"""
<div id="zoom-hint" style="
    position: fixed; top: 12px; left: 50%; transform: translateX(-50%); z-index: 9998;
    background: rgba(255,255,255,0.92); padding: 4px 10px; border-radius: 14px;
    font-family: sans-serif; font-size: 11px; color: #1b5e20; font-weight: bold;
    box-shadow: 0 1px 4px rgba(0,0,0,0.22); pointer-events: none;">
    Zoom in to reveal attractions, facilities &amp; junction posts
</div>
<script>
window.addEventListener("load", function() {{
    setTimeout(function() {{
        var mapObj = {m.get_name()};
        var fgAttr = {fg_attractions.get_name()};
        var fgFac = {fg_facilities.get_name()};
        var fgJunc = {fg_junctions.get_name()};
        var hint = document.getElementById("zoom-hint");

        function setGroupVisible(fg, visible) {{
            fg.eachLayer(function(layer) {{
                if (layer._icon) layer._icon.style.display = visible ? "" : "none";
                if (layer._shadow) layer._shadow.style.display = visible ? "" : "none";
            }});
        }}

        function updateByZoom() {{
            var z = mapObj.getZoom();
            setGroupVisible(fgAttr, z >= 15);
            setGroupVisible(fgFac, z >= 15);
            setGroupVisible(fgJunc, z >= 16);
            if (z >= 16) {{
                hint.style.display = "none";
            }} else if (z === 15) {{
                hint.style.display = "block";
                hint.textContent = "Zoom in once more for numbered junction posts";
            }} else {{
                hint.style.display = "block";
                hint.textContent = "Zoom in to reveal attractions, facilities & junction posts";
            }}
        }}

        mapObj.on("zoomend", updateByZoom);
        mapObj.on("overlayadd", updateByZoom);
        updateByZoom();
    }}, 350);
}});
</script>
"""
m.get_root().html.add_child(folium.Element(zoom_declutter_js))


# Fit opening view tightly to the Karura Forest boundary
minx, miny, maxx, maxy = boundary.total_bounds
m.fit_bounds([[miny, minx], [maxy, maxx]], padding=(20, 20))

m.get_root().html.add_child(folium.Element("""
<style>
  .leaflet-control-search .search-input {
    max-width: min(220px, 52vw) !important;
  }
  .leaflet-control-scale {
    margin-bottom: 4px !important;
    margin-left: 10px !important;
  }
  @media (max-width: 680px) {
    #zoom-hint {
      top: auto !important;
      bottom: 8px !important;
      left: 50% !important;
      font-size: 10px !important;
      white-space: nowrap !important;
    }
    #route-panel {
      bottom: 38px !important;
      right: 8px !important;
    }
    div[style*="bottom: 28px; left: 10px"] {
      display: none !important;
    }
  }
</style>
<script>
window.addEventListener("load", function() {
  if (window.innerWidth < 680) {
    var body = document.getElementById("route-body");
    var btn = document.getElementById("route-toggle-btn");
    if (body && btn) {
      body.style.display = "none";
      btn.textContent = "+";
    }
  }
});
</script>
"""))

# === MOBILE RESPONSIVE POLISH ===
mobile_polish_html = """
<style>
  /* Desktop + Mobile: keep touch panning & pinch zoom smooth */
  html, body, .folium-map {
    touch-action: manipulation;
  }

  /* Make Walk here buttons comfortable to tap everywhere */
  .leaflet-popup-content a[href*="google.com/maps/dir"] {
    min-height: 36px;
    line-height: 24px;
    padding: 6px 14px !important;
    font-size: 13px !important;
  }

  /* Mobile-only automatic layout (< 680px wide) */
  @media (max-width: 680px) {
    /* 40-44px thumb-friendly map buttons */
    .leaflet-control-zoom a,
    .leaflet-control-locate a,
    .leaflet-control-layers-toggle,
    .leaflet-control-search .search-button {
      width: 40px !important;
      height: 40px !important;
      line-height: 40px !important;
      font-size: 18px !important;
    }

    /* Prevent iOS/Android from auto-zooming page when tapping inputs */
    .leaflet-control-search .search-input,
    #route-start,
    #route-gate {
      font-size: 16px !important;
      min-height: 40px !important;
    }

    .leaflet-control-search .search-input {
      max-width: calc(100vw - 125px) !important;
      height: 40px !important;
      padding: 0 10px !important;
    }

    /* Bigger tap targets inside Find Fastest Trail */
    #route-toggle-btn {
      width: 34px !important;
      height: 34px !important;
      font-size: 18px !important;
    }
    #route-go-btn,
    #route-clear-btn {
      min-height: 42px !important;
      font-size: 14px !important;
    }

    /* Clean bottom sheet width on phones */
    #route-panel {
      right: 8px !important;
      left: 8px !important;
      width: auto !important;
      bottom: 36px !important;
    }

    /* Mobile safety info toggle button (replaces hidden box) */
    #mobile-info-btn {
      display: flex !important;
    }
  }

  #mobile-info-btn {
    display: none;
    position: fixed;
    bottom: 36px;
    left: 10px;
    z-index: 9998;
    width: 36px;
    height: 36px;
    border-radius: 50%;
    border: 1.5px solid #1b5e20;
    background: rgba(255,255,255,0.95);
    color: #1b5e20;
    font-weight: bold;
    font-size: 16px;
    font-family: serif;
    align-items: center;
    justify-content: center;
    box-shadow: 0 1px 5px rgba(0,0,0,0.3);
    cursor: pointer;
  }
</style>

<button id="mobile-info-btn" type="button" title="Map &amp; GPS Safety Info">i</button>

<script>
window.addEventListener("load", function() {
  var infoBtn = document.getElementById("mobile-info-btn");
  if (infoBtn) {
    infoBtn.addEventListener("click", function() {
      alert(
        "Karura Smart Navigation (independent)\n\n" +
        "Data from ? OpenStreetMap contributors (unconfirmed until field-checked).\n\n" +
        "GPS accuracy may be weak under tree cover. Use the numbered trail junction posts if unsure. " +
        "This map does not replace rangers or emergency help."
      );
    });
  }
});
</script>
"""
m.get_root().html.add_child(folium.Element(mobile_polish_html))

# === TRAIL SEARCH HIGHLIGHT ===
# Build a compact dictionary of {trail_name: {"lines": [[[lat, lon], ...]], "km": total_km}}
trail_lines_dict = {}
if not trails.empty and "name" in trails.columns:
    t_m = trails.to_crs(epsg=32737)
    for idx, row in trails[trails["name"].notna() & (trails["route_class"] == "Forest Trail")].iterrows():
        tname = str(row["name"]).strip()
        if not tname:
            continue
        geom = row.geometry
        segs = list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom]
        entry = trail_lines_dict.setdefault(tname, {"lines": [], "km": 0.0})
        entry["km"] += t_m.loc[idx].geometry.length / 1000.0
        for seg in segs:
            entry["lines"].append([[round(y, 5), round(x, 5)] for x, y in seg.coords])
    for v in trail_lines_dict.values():
        v["km"] = round(v["km"], 2)

trail_hl_js = """
<script>
window.addEventListener("load", function() {
    setTimeout(function() {
        var TRAIL_LINES = __TRAIL_LINES_JSON__;
        var mapObj = __MAP_NAME__;
        var searchObj = __SEARCH_NAME__;
        var activeTrailHL = null;

        function clearTrailHL() {
            if (activeTrailHL) {
                mapObj.removeLayer(activeTrailHL);
                activeTrailHL = null;
            }
        }

        searchObj.on("search:locationfound", function(e) {
            clearTrailHL();
            var props = (e.layer && e.layer.feature && e.layer.feature.properties) || {};
            var foundName = (props.name || e.text || "").trim();
            if (TRAIL_LINES[foundName]) {
                props.name = foundName;
                var info = TRAIL_LINES[props.name];
                var layers = [];
                var bounds = L.latLngBounds();
                info.lines.forEach(function(coords) {
                    layers.push(L.polyline(coords, { color: "#ffeb3b", weight: 10, opacity: 0.75 }));
                    layers.push(L.polyline(coords, { color: "#e65100", weight: 4, opacity: 1.0 }));
                    coords.forEach(function(pt) { bounds.extend(pt); });
                });
                activeTrailHL = L.layerGroup(layers).addTo(mapObj);
                mapObj.fitBounds(bounds, { padding: [45, 45] });
                L.popup({ maxWidth: 240 })
                    .setLatLng(bounds.getCenter())
                    .setContent("<b>" + props.name + "</b><br><i>Trail</i><br>Mapped length: <b>" + info.km.toFixed(2) + " km</b>")
                    .openOn(mapObj);
            }
        });

        mapObj.on("click", clearTrailHL);
        searchObj.on("search:collapsed", clearTrailHL);
    }, 450);
});
</script>
"""
trail_hl_js = (
    trail_hl_js
    .replace("__TRAIL_LINES_JSON__", json.dumps(trail_lines_dict, separators=(",", ":")))
    .replace("__MAP_NAME__", m.get_name())
    .replace("__SEARCH_NAME__", search_ctrl.get_name())
)
m.get_root().html.add_child(folium.Element(trail_hl_js))

# === COLLAPSIBLE LEGEND ===
legend_html = """
<div id="map-legend-wrap" style="position:fixed;bottom:118px;left:10px;z-index:9997;font-family:sans-serif;font-size:11px;">
  <button id="legend-toggle" type="button" style="
    background:rgba(255,255,255,0.95);border:1px solid #bbb;border-radius:6px;
    padding:5px 10px;font-weight:bold;color:#1b5e20;cursor:pointer;
    box-shadow:0 1px 4px rgba(0,0,0,0.22);">Legend</button>
  <div id="legend-body" style="
    display:none;margin-top:6px;background:rgba(255,255,255,0.96);padding:9px 11px;
    border-radius:8px;width:205px;line-height:1.6;box-shadow:0 2px 8px rgba(0,0,0,0.25);">
    <div style="font-weight:bold;color:#1b5e20;margin-bottom:4px;">Map Key</div>
    <div><span style="display:inline-block;width:22px;height:0;border-top:3px solid #1b5e20;vertical-align:middle;margin-right:6px;"></span>Gazetted Boundary</div>
    <div><span style="display:inline-block;width:22px;height:0;border-top:3px solid #6d4c41;vertical-align:middle;margin-right:6px;"></span>Forest Trail</div>
    <div><span style="display:inline-block;width:22px;height:0;border-top:2px dashed #546e7a;vertical-align:middle;margin-right:6px;"></span>Access Road</div>
    <div><span style="display:inline-block;width:22px;height:0;border-top:2px solid #90a4ae;vertical-align:middle;margin-right:6px;"></span>Perimeter Road</div>
    <div><span style="display:inline-block;width:22px;height:0;border-top:4px solid #1565c0;vertical-align:middle;margin-right:6px;"></span>Fastest Route</div>
    <div><span style="display:inline-block;width:22px;height:0;border-top:3px dashed #e65100;vertical-align:middle;margin-right:6px;"></span>Off-trail Gap</div>
    <hr style="border:none;border-top:1px solid #e0e0e0;margin:5px 0;">
    <div><span style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#388e3c;vertical-align:middle;margin-right:6px;"></span>Gate &nbsp;&nbsp;<span style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#f57c00;vertical-align:middle;margin-right:6px;"></span>Attraction</div>
    <div><span style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#6a1b9a;color:#fff;font-size:8px;line-height:12px;text-align:center;vertical-align:middle;margin-right:6px;">7</span>Junction Post (zoom 16+)</div>
    <div style="margin-top:3px;">
      <span style="display:inline-block;width:16px;height:16px;border-radius:50%;background:#1565c0;color:#fff;font-size:9px;font-weight:bold;line-height:16px;text-align:center;">P</span> Parking &nbsp;
      <span style="display:inline-block;width:16px;height:16px;border-radius:50%;background:#00838f;color:#fff;font-size:7px;font-weight:bold;line-height:16px;text-align:center;">WC</span> Toilets
    </div>
    <div style="margin-top:2px;">
      <span style="display:inline-block;width:16px;height:16px;border-radius:50%;background:#d84315;color:#fff;font-size:9px;line-height:16px;text-align:center;"><i class="fa fa-cutlery"></i></span> Food &nbsp;
      <span style="display:inline-block;width:16px;height:16px;border-radius:50%;background:#2e7d32;color:#fff;font-size:9px;line-height:16px;text-align:center;"><i class="fa fa-tree"></i></span> Picnic &nbsp;
      <span style="display:inline-block;width:16px;height:16px;border-radius:50%;background:#0288d1;color:#fff;font-size:9px;line-height:16px;text-align:center;"><i class="fa fa-tint"></i></span> Water
    </div>
  </div>
</div>
<script>
window.addEventListener("load", function() {
  var btn = document.getElementById("legend-toggle");
  var body = document.getElementById("legend-body");
  if (btn && body) {
    btn.addEventListener("click", function() {
      body.style.display = (body.style.display === "none") ? "block" : "none";
    });
  }
});
</script>
"""
m.get_root().html.add_child(folium.Element(legend_html))

m.save("index.html")
print("Rebuilt index.html with auto-popup 'Walk here' button!")
