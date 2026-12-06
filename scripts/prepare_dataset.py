"""
Build data/raw/telecom_network_performance.csv from the public UCC 5G production dataset.

Source : Raca, Leahy, Sreenan, Quinlan - "Beyond Throughput, The Next Generation:
         A 5G Dataset with Channel and Context Metrics", ACM MMSys 2020.
         https://github.com/uccmisl/5Gdataset  (GPL-3.0), pinned commit below.

What this script does (and does NOT do):
  * Downloads the original zip (pinned commit) and reads every trace CSV as text.
  * Selects source columns and RENAMES them to the assignment schema.
    Values are copied verbatim (as strings) - no cleaning, no imputation,
    no unit conversion. Placeholders such as "-" are kept so the STAGE layer
    can handle them.
  * Adds a Location name looked up from the trace GPS position
    (OpenStreetMap / Nominatim reverse geocoding of a 0.01 degree grid,
    cached in data/source/location_lookup.csv so reruns need no network).
  * Adds provenance columns: RecordID, Latitude, Longitude, Scenario, TraceFile.

Run once (not part of the Colab pipeline):  python scripts/prepare_dataset.py
"""
import csv
import io
import json
import time
import urllib.request
import zipfile
from pathlib import Path

SOURCE_COMMIT = "306d92eba81cb4f1195d8b8eba625666a02a10ec"
SOURCE_URL = (f"https://github.com/uccmisl/5Gdataset/raw/{SOURCE_COMMIT}/"
              "5G-production-dataset.zip")

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "data" / "source"
ZIP_PATH = SOURCE_DIR / "5G-production-dataset.zip"
LOOKUP_PATH = SOURCE_DIR / "location_lookup.csv"
OUT_PATH = ROOT / "data" / "raw" / "telecom_network_performance.csv"

# assignment column  <-  source column (UCC 5G dataset, G-NetTrack Pro log)
COLUMN_MAP = {
    "TowerID": "NODEHEX",         # eNodeB / gNodeB (base-station site) id, hex
    "NetworkType": "NetworkMode",  # radio technology reported by the handset
    "DataUsage": "DL_bitrate",     # downlink throughput in the 1-s sample, kbit/s
    "CallDrops": "PINGLOSS",       # % of ping packets lost in the latency probe
    "SignalStrength": "RSRP",      # reference signal received power, dBm
    "Latency": "PINGAVG",          # average ping round-trip time, ms
    "Date": "Timestamp",           # yyyy.MM.dd_HH.mm.ss
}
OUT_COLUMNS = ["RecordID", "TowerID", "Location", "NetworkType", "DataUsage",
               "CallDrops", "SignalStrength", "Latency", "Date",
               "Latitude", "Longitude", "Scenario", "TraceFile"]
GRID = 2  # decimals used to group GPS points for the location lookup (~1 km)


def download_source():
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    if not ZIP_PATH.exists():
        print("Downloading", SOURCE_URL)
        urllib.request.urlretrieve(SOURCE_URL, ZIP_PATH)
    return zipfile.ZipFile(ZIP_PATH)


def read_traces(zf):
    names = sorted(n for n in zf.namelist()
                   if n.endswith(".csv") and not n.startswith("__MACOSX"))
    for name in names:
        parts = name.split("/")  # 5G-production-dataset/<App>/<Mobility>/.../file.csv
        scenario = f"{parts[1]}/{parts[2]}"
        with zf.open(name) as fh:
            for row in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8")):
                yield scenario, "/".join(parts[1:]), row


def grid_key(lat, lon):
    return f"{round(float(lat), GRID):.{GRID}f},{round(float(lon), GRID):.{GRID}f}"


def load_lookup():
    if not LOOKUP_PATH.exists():
        return {}
    with open(LOOKUP_PATH, newline="", encoding="utf-8") as fh:
        return {r["grid"]: r["location"] for r in csv.DictReader(fh)}


def reverse_geocode(key):
    lat, lon = key.split(",")
    url = ("https://nominatim.openstreetmap.org/reverse?format=jsonv2"
           f"&lat={lat}&lon={lon}&zoom=16&addressdetails=1")
    req = urllib.request.Request(url, headers={"User-Agent": "telecom-etl-college-project/1.0"})
    addr = json.load(urllib.request.urlopen(req, timeout=30)).get("address", {})
    # most specific named area available (kept verbatim; STAGE standardises it)
    for field in ("suburb", "city_district", "town", "village", "city"):
        if addr.get(field):
            return addr[field]
    return ""


def main():
    zf = download_source()
    rows = list(read_traces(zf))
    print(f"Source records: {len(rows):,}")

    lookup = load_lookup()
    missing = sorted({grid_key(r["Latitude"], r["Longitude"]) for _, _, r in rows} - lookup.keys())
    for i, key in enumerate(missing, 1):
        lookup[key] = reverse_geocode(key)
        print(f"  geocoded {i}/{len(missing)} {key} -> {lookup[key]}")
        time.sleep(1.1)  # Nominatim usage policy: max 1 request / second
    with open(LOOKUP_PATH, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["grid", "location"])
        for k in sorted(lookup):
            w.writerow([k, lookup[k]])

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(OUT_COLUMNS)
        for rid, (scenario, trace, r) in enumerate(rows, 1):
            out = {k: r[v] for k, v in COLUMN_MAP.items()}
            out.update(RecordID=rid,
                       Location=lookup[grid_key(r["Latitude"], r["Longitude"])],
                       Latitude=r["Latitude"], Longitude=r["Longitude"],
                       Scenario=scenario, TraceFile=trace)
            w.writerow([out[c] for c in OUT_COLUMNS])
    print(f"Wrote {OUT_PATH.relative_to(ROOT)}  ({len(rows):,} rows)")


if __name__ == "__main__":
    main()
