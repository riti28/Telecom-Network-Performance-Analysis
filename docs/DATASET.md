# Dataset and source

## Source (real, public data)

| | |
|---|---|
| Dataset | *5G production dataset* – "Beyond Throughput, The Next Generation: A 5G Dataset with Channel and Context Metrics" |
| Authors | D. Raca, D. Leahy, C. J. Sreenan, J. J. Quinlan – University College Cork (Mobile & Internet Systems Lab) |
| Publication | ACM Multimedia Systems Conference (MMSys) 2020 |
| Repository | https://github.com/uccmisl/5Gdataset (file `5G-production-dataset.zip`, commit `306d92eb`) |
| Licence | GNU GPL v3.0 (redistribution permitted with attribution; licence travels with the data) |
| What it is | Per-second measurements logged by the Android app *G-NetTrack Pro* on a phone connected to a major Irish mobile operator, in and around **Cork, Ireland**, 20 Nov 2019 – 27 Feb 2020 |
| Size | 83 trace files, **188,711 records** |
| Scenarios | Static and Driving × (Netflix, Amazon Prime, file Download) |

A copy of the original zip is stored in `data/source/5G-production-dataset.zip` so the project
does not depend on the upstream repository staying online.

## How the assignment columns were obtained

No public dataset contains exactly the eight columns of the assignment. The UCC dataset contains
genuine, measured equivalents for most of them. `scripts/prepare_dataset.py` builds
`data/raw/telecom_network_performance.csv` by **selecting and renaming** source columns. Values are
copied **verbatim as text** (no cleaning, no imputation, no unit conversion); the placeholders
(`-`) and odd formats of the source are kept on purpose so that the STAGE layer can handle them.

| Assignment column | Source column | Meaning / unit | Notes |
|---|---|---|---|
| `TowerID` | `NODEHEX` | eNodeB / gNodeB (base-station site) id, hex | 98 distinct ids; 176 records `-` (missing) |
| `Location` | derived from `Latitude`/`Longitude` | named area (suburb / electoral division) | see *Location lookup* below |
| `NetworkType` | `NetworkMode` | 5G, LTE, HSPA+, HSDPA, HSUPA, UMTS, EDGE, GPRS | standardised to 5G/4G/3G/2G in STAGE |
| `DataUsage` | `DL_bitrate` | downlink throughput during the 1-second sample, kbit/s | STAGE converts to MB per sample |
| `CallDrops` | `PINGLOSS` | % of ping packets lost in the latency probe | **proxy** – see limitations |
| `SignalStrength` | `RSRP` | reference signal received power, dBm | contains `-200` sentinel values |
| `Latency` | `PINGAVG` | average ping round-trip time, ms | only present when a ping probe ran (3,208 records) |
| `Date` | `Timestamp` | `yyyy.MM.dd_HH.mm.ss` | non-standard format, parsed in STAGE |

Extra provenance columns: `RecordID` (row number in source order), `Latitude`, `Longitude`,
`Scenario` (e.g. `Download/Driving`), `TraceFile` (path of the original trace file in the zip).

### Location lookup
GPS positions were grouped into a 0.01° grid (≈ 1 km) and each grid point was reverse-geocoded once
with OpenStreetMap Nominatim (© OpenStreetMap contributors, ODbL). The most specific named area was
used (suburb → city district/electoral division → town/village → city). The 94 lookups are stored in
`data/source/location_lookup.csv`, so re-running the preparation script needs no network access.
Names are kept exactly as returned (e.g. `Ballinlough ED A`, `Centre B ED`) and standardised in STAGE.

## Real data-quality issues found in the CSV

| Issue | Records |
|---|---|
| Missing tower id (`-`) | 176 |
| Tower id `0` (invalid) | present in 3G records |
| Signal strength `-200` dBm (sentinel, physically impossible) | 73 |
| Constant `-51` dBm signal placeholder on 2G (EDGE/GPRS) | 2G records |
| Latency missing (`-`) – no probe in that second | 185,503 |
| Packet loss missing (`-`) | 185,439 |
| 100 % loss probes with no latency | 64 |
| Duplicate tower records (same tower, same second, same trace) | 7,857 |
| 8 different network-type labels | all |
| Inconsistent location naming (`ED`, sub-division letters) | many |
| Non-standard timestamp format | all |

## Limitations (please read)

* **CallDrops is a proxy.** The dataset is a data-session measurement; it has no voice calls. A
  *call drop* is represented by a latency probe that lost 100 % of its packets (connection lost);
  the call-drop rate is dropped probes ÷ probes. Only 3,208 records carry a probe, at 45 towers.
* **Latency** is measured only when the app ran a ping probe (≈ 1.7 % of seconds). Latency KPIs
  are therefore based on fewer, unevenly distributed measurements and are not imputed.
* **One handset, one operator, one city.** The data describe what one test phone experienced on
  specific routes in Cork, not complete operator network statistics.
* **SignalStrength** is RSRP for 4G/5G; for 3G the app reports its received-power equivalent in the
  same column. RSRP is undefined for 2G and is set to NULL in STAGE.
* **Location** names come from a reverse-geocoding lookup of the GPS position of the phone, not from
  an operator site database.
* **DataUsage** is the measured downlink throughput of each 1-second sample, converted to megabytes;
  it is the traffic of the test phone, not the total traffic of the tower.
