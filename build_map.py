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
    ("highway", "Type"),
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
        style_function=lambda _: {"color": "#795548", "weight": 2.5},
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

add_poi_layer(gates, "Gates", "green", "sign-in")
add_poi_layer(attractions, "Attractions", "orange", "star")
add_poi_layer(facilities, "Facilities", "blue", "info-circle")

# 6. Hidden Search Index + Search bar that AUTO-OPENS popup with "Walk here"
searchable_parts = []
for gdf, cat in [(gates, "Gate"), (attractions, "Attraction"), (facilities, "Facility")]:
    if not gdf.empty and "name" in gdf.columns:
        named = gdf[gdf["name"].notna() & (gdf["name"].astype(str).str.strip() != "")].copy()
        named["category"] = cat
        searchable_parts.append(named[["name", "category", "geometry"]])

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
        placeholder="Search gates, waterfalls, cafes...",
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
folium.LayerControl(collapsed=False).add_to(m)

# 8. Disclaimer & data date badge
disclaimer = f"""
<div style="
    position: fixed; bottom: 12px; left: 12px; z-index: 9999;
    background: rgba(255,255,255,0.94); padding: 7px 11px;
    border-radius: 6px; font-size: 11px; max-width: 290px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.25); font-family: sans-serif; line-height: 1.35;">
    <b>Karura Smart Navigation</b> (independent)<br>
    Data extracted: {checked_date} from © OpenStreetMap contributors (unconfirmed until field-checked).<br>
    GPS may be inaccurate under tree cover. This map does not replace rangers or emergency help.
</div>
"""
m.get_root().html.add_child(folium.Element(disclaimer))

m.save("index.html")
print("Rebuilt index.html with auto-popup 'Walk here' button!")
