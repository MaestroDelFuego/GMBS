
#!/usr/bin/env python3

"""
Download bus stops geographically inside Greater Manchester.

Outputs:
    naptan_gm_stops.csv
    naptan_gm_stops.geojson

Requires:
    pip install requests shapely

NaPTAN source: Department for Transport
Boundary: Greater Manchester Boundary ArcGIS layer
"""

import csv
import io
import json
import requests

from shapely.geometry import shape, Point

# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

NAPTAN_URL = (
    "https://naptan.api.dft.gov.uk/v1/access-nodes"
    "?dataFormat=csv"
)

BOUNDARY_URL = (
    "https://services-eu1.arcgis.com/"
    "TSkUZPV4pvisWowL/ArcGIS/rest/services/"
    "GM_Boundary/FeatureServer/0/query"
)

# All bus-related NaPTAN classifications
BUS_TYPES = {
    "BCT",
    "BCS",
    "BCQ",
    "BST",
    "BCE",
    "BCP"
}

HEADERS = [
    "ATCOCode",
    "NaptanCode",
    "CommonName",
    "Street",
    "Indicator",
    "LocalityName",
    "Latitude",
    "Longitude",
    "StopType"
]

# --------------------------------------------------
# DOWNLOAD GREATER MANCHESTER BOUNDARY
# --------------------------------------------------

print("Downloading Greater Manchester boundary...")

boundary_response = requests.get(
    BOUNDARY_URL,
    params={
        "where": "1=1",
        "outFields": "*",
        "returnGeometry": "true",
        "outSR": "4326",
        "f": "geojson"
    },
    timeout=120
)

boundary_response.raise_for_status()

boundary_data = boundary_response.json()

features = boundary_data.get("features", [])

if not features:
    raise RuntimeError("Could not download GM boundary.")

# Combine boundary features
from shapely.ops import unary_union

gm_boundary = unary_union([
    shape(feature["geometry"])
    for feature in features
])

print("Greater Manchester boundary loaded.")

# --------------------------------------------------
# DOWNLOAD NATIONAL NAPTAN DATA
# --------------------------------------------------

print("Downloading national NaPTAN data...")

response = requests.get(
    NAPTAN_URL,
    timeout=300,
    headers={
        "User-Agent": "gm-bus-sim-naptan-fetch/1.0"
    }
)

response.raise_for_status()

text = response.content.decode(
    "utf-8-sig",
    errors="replace"
)

all_stops = list(
    csv.DictReader(io.StringIO(text))
)

print("Total national records:", len(all_stops))

# --------------------------------------------------
# FILTER BUS STOPS GEOGRAPHICALLY
# --------------------------------------------------

gm_stops = []

for stop in all_stops:

    stop_type = stop.get("StopType", "").strip()

    status = stop.get(
        "Status", "active"
    ).strip().lower()

    if stop_type not in BUS_TYPES:
        continue

    if status != "active":
        continue

    try:
        latitude = float(stop["Latitude"])
        longitude = float(stop["Longitude"])
    except (ValueError, TypeError, KeyError):
        continue

    point = Point(longitude, latitude)

    if gm_boundary.covers(point):
        gm_stops.append(stop)

# --------------------------------------------------
# WRITE CSV
# --------------------------------------------------

print("Writing CSV...")

with open(
    "naptan_gm_stops.csv",
    "w",
    newline="",
    encoding="utf-8-sig"
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=HEADERS,
        extrasaction="ignore"
    )

    writer.writeheader()
    writer.writerows(gm_stops)

# --------------------------------------------------
# WRITE GEOJSON
# --------------------------------------------------

print("Writing GeoJSON...")

geojson_features = []

for stop in gm_stops:

    longitude = float(stop["Longitude"])
    latitude = float(stop["Latitude"])

    geojson_features.append({
        "type": "Feature",

        "geometry": {
            "type": "Point",
            "coordinates": [
                longitude,
                latitude
            ]
        },

        "properties": {
            key: stop.get(key, "")
            for key in HEADERS
            if key not in (
                "Latitude",
                "Longitude"
            )
        }
    })

with open(
    "naptan_gm_stops.geojson",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        {
            "type": "FeatureCollection",
            "features": geojson_features
        },
        file,
        separators=(",", ":")
    )

# --------------------------------------------------
# REPORT
# --------------------------------------------------

print("\n===================================")
print("GREATER MANCHESTER BUS STOPS")
print("===================================")

print("National records:", len(all_stops))
print("Bus stops inside GM:", len(gm_stops))

print("\nStop type breakdown:")

for stop_type in sorted(BUS_TYPES):

    count = sum(
        1 for stop in gm_stops
        if stop["StopType"] == stop_type
    )

    print(f"{stop_type}: {count}")

print("\nFiles created:")
print("naptan_gm_stops.csv")
print("naptan_gm_stops.geojson")

print("\nDownload complete.")
