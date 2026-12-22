# Karura Smart Navigation

**[Open the Live Interactive Map](https://am-santos07.github.io/karura-smart-navigation/)**

An independent, interactive web map to help visitors to Karura Forest see where they are, find places (including Lily Lake, Amani Garden, Mau-Mau Caves, gates, and facilities), and follow trails—opened directly in Chrome from a link, with nothing to install.

# Karura Smart Navigation

An independent, interactive web map to help visitors to Karura Forest see where they are, find places, and follow trails—opened directly in Chrome from a link, with nothing to install.

## Tech Stack
- **Data:** OpenStreetMap (OSM), extracted with Python (`osmnx`, `geopandas`, `shapely`)
- **Map:** Folium (built on Leaflet)
- **Hosting:** GitHub Pages (HTTPS, required for live browser location)

## Project Setup
```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
pip install osmnx geopandas folium shapely
```

## Notes & Disclaimers
- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL). OSM data should be treated as unconfirmed until verified on the ground.
- This is an independent project and is not affiliated with or endorsed by Friends of Karura Forest (FKF) or Kenya Forest Service (KFS).
- Live location runs strictly in the visitor's browser and is not collected or stored.
- GPS accuracy can be weak under tree cover. This map does not replace rangers or emergency help.

