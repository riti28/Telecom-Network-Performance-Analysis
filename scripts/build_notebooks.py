"""
Generates the Colab notebooks in notebooks/ from the cell sources below, so the
main notebook and the four stage notebooks always contain identical code.

    python scripts/build_notebooks.py
"""
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
NB_DIR = ROOT / "notebooks"
REPO = "riti28/Telecom-Network-Performance-Analysis"
BRANCH = "develop"


def colab_badge(name):
    url = f"https://colab.research.google.com/github/{REPO}/blob/{BRANCH}/notebooks/{name}"
    return f"[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)]({url})"


# ----------------------------------------------------------------------------
# SETUP cells (shared by every notebook)
# ----------------------------------------------------------------------------
SETUP_MD = """## Setup
Run these four setup cells first (they are safe to re-run).
1. **Install** – Java 17, PySpark and Delta Lake are installed automatically.
2. **Configure** – the *only* cell you may need to edit (Drive folder name).
3. **Google Drive** – a Google sign-in pop-up appears: choose your account and click *Allow*.
   Outputs (Delta tables, charts, reports) are saved in your Drive so they survive runtime disconnects.
4. **Spark** – starts a local Spark session with Delta Lake.
"""

SETUP_INSTALL = r'''# ===== SETUP 1/4 : install dependencies (safe to re-run) =====
import os, sys, subprocess
from importlib.metadata import version, PackageNotFoundError

IN_COLAB = "google.colab" in sys.modules
PYSPARK_VERSION, DELTA_VERSION = "4.0.1", "4.0.0"   # Delta 4.0 is built for Spark 4.0
JAVA17_HOME = "/usr/lib/jvm/java-17-openjdk-amd64"   # Colab / Ubuntu location

def java_major():
    try:
        out = subprocess.run(["java", "-version"], capture_output=True, text=True).stderr
        v = out.split('"')[1]
        return int(v.split(".")[1]) if v.startswith("1.") else int(v.split(".")[0])
    except Exception:
        return 0

# Spark 4 needs Java 17+
if IN_COLAB and java_major() < 17:
    if not os.path.exists(JAVA17_HOME):
        print("Installing Java 17 (about 1 minute)...")
        subprocess.run("apt-get update -qq && apt-get install -y -qq openjdk-17-jdk-headless > /dev/null",
                       shell=True, check=True)
    os.environ["JAVA_HOME"] = JAVA17_HOME
    os.environ["PATH"] = JAVA17_HOME + "/bin:" + os.environ["PATH"]
if java_major() < 17:
    raise RuntimeError("Java 17 or newer is required by Spark 4. Install it and re-run this cell.")

def installed(pkg, wanted):
    try:
        return version(pkg) == wanted
    except PackageNotFoundError:
        return False

if not (installed("pyspark", PYSPARK_VERSION) and installed("delta-spark", DELTA_VERSION)):
    print("Installing PySpark + Delta Lake ...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q",
                    f"pyspark=={PYSPARK_VERSION}", f"delta-spark=={DELTA_VERSION}",
                    "pandas", "matplotlib", "seaborn"], check=True)
print(f"Java {java_major()} | pyspark {version('pyspark')} | delta-spark {version('delta-spark')} | Colab: {IN_COLAB}")
'''

SETUP_CONFIG = r'''# ===== SETUP 2/4 : configuration  (the ONLY cell you may need to edit) =====
# Folder inside "My Drive" where the data, Delta tables, charts and reports are stored.
DRIVE_FOLDER = "Telecom-Network-Performance-Analysis"  # @param {type:"string"}
# True = save everything to Google Drive (recommended). False = temporary Colab disk only.
USE_GOOGLE_DRIVE = True  # @param {type:"boolean"}
# Where the dataset CSV is downloaded from if it is not yet in your Drive folder.
GITHUB_REPO = "riti28/Telecom-Network-Performance-Analysis"
GITHUB_BRANCH = "develop"  # @param {type:"string"}
'''

SETUP_STORAGE = r'''# ===== SETUP 3/4 : mount Google Drive, create folders, get the dataset =====
import shutil, time, urllib.request
from pathlib import Path

if IN_COLAB and USE_GOOGLE_DRIVE:
    from google.colab import drive
    drive.mount("/content/drive")           # Google sign-in pop-up: choose account -> Allow
    PROJECT_DIR = Path("/content/drive/MyDrive") / DRIVE_FOLDER
elif IN_COLAB:
    PROJECT_DIR = Path("/content") / DRIVE_FOLDER
    print("WARNING: Google Drive disabled - outputs are lost when the runtime disconnects.")
else:  # running outside Colab (e.g. Jupyter inside a clone of the repository)
    here = Path.cwd()
    repo_root = next((p for p in [here, *here.parents] if (p / "data" / "raw").is_dir()), None)
    PROJECT_DIR = Path(os.environ.get("TELECOM_PROJECT_DIR", repo_root or here / DRIVE_FOLDER)).resolve()

CSV_NAME = "telecom_network_performance.csv"
DATA_DIR   = PROJECT_DIR / "data" / "raw"
DELTA_DIR  = PROJECT_DIR / "delta"
CHART_DIR  = PROJECT_DIR / "outputs" / "charts"
REPORT_DIR = PROJECT_DIR / "outputs" / "reports"
for d in (DATA_DIR, DELTA_DIR, CHART_DIR, REPORT_DIR):
    d.mkdir(parents=True, exist_ok=True)

CSV_PATH = DATA_DIR / CSV_NAME
RAW_PATH   = str(DELTA_DIR / "raw_telecom_network")        # RAW  Delta table
STAGE_PATH = str(DELTA_DIR / "stage_telecom_network")      # STAGE Delta table
BASE_PATH  = str(DELTA_DIR / "base_tower_daily_kpis")      # BASE Delta table (main)
BASE_LOCATION_PATH = str(DELTA_DIR / "base_location_summary")
BASE_NETWORK_PATH  = str(DELTA_DIR / "base_network_type_summary")
BASE_RANKING_PATH  = str(DELTA_DIR / "base_tower_ranking")

REQUIRED_COLUMNS = ["TowerID", "Location", "NetworkType", "DataUsage",
                    "CallDrops", "SignalStrength", "Latency", "Date"]

def get_dataset():
    """Use the CSV already in the project folder, otherwise download it from GitHub."""
    if CSV_PATH.exists() and CSV_PATH.stat().st_size > 0:
        return "already in project folder"
    url = f"https://raw.githubusercontent.com/{GITHUB_REPO}/{GITHUB_BRANCH}/data/raw/{CSV_NAME}"
    tmp = CSV_PATH.with_suffix(".part")
    for attempt in range(1, 4):
        try:
            urllib.request.urlretrieve(url, tmp)
            shutil.move(tmp, CSV_PATH)
            return f"downloaded from {url}"
        except Exception as exc:
            print(f"Download attempt {attempt} failed: {exc}")
            time.sleep(3 * attempt)
    raise FileNotFoundError(
        f"Dataset not found. Upload '{CSV_NAME}' (from the repository's data/raw folder) "
        f"to {DATA_DIR} and re-run this cell.")

status = get_dataset()
with open(CSV_PATH, encoding="utf-8") as fh:
    header = fh.readline().strip().split(",")
missing_cols = [c for c in REQUIRED_COLUMNS if c not in header]
assert not missing_cols, f"CSV is missing required columns: {missing_cols}"
print(f"Project folder : {PROJECT_DIR}")
print(f"Dataset        : {CSV_PATH} ({CSV_PATH.stat().st_size/1e6:.1f} MB, {status})")
'''

SETUP_SPARK = r'''# ===== SETUP 4/4 : start Spark with Delta Lake (safe to re-run) =====
import pandas as pd
from pyspark.sql import SparkSession, functions as F, Window
from delta import configure_spark_with_delta_pip

builder = (SparkSession.builder.appName("Team5-Telecom-ETL").master("local[*]")
           .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
           .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
           .config("spark.sql.session.timeZone", "UTC")
           .config("spark.sql.shuffle.partitions", "8")
           .config("spark.driver.memory", "4g")
           .config("spark.ui.showConsoleProgress", "false"))
spark = configure_spark_with_delta_pip(builder).getOrCreate()
spark.sparkContext.setLogLevel("ERROR")

# --- small helpers used by every stage ---
VALIDATION_LOG = []

def check(stage, name, passed, detail=""):
    """Record a validation result and stop the pipeline if it failed."""
    VALIDATION_LOG.append({"stage": stage, "check": name, "passed": bool(passed), "detail": str(detail)})
    print(f"  [{'PASS' if passed else 'FAIL'}] {stage}: {name} {detail}")
    if not passed:
        raise AssertionError(f"{stage} validation failed: {name} {detail}")

def delta_exists(path):
    return Path(path, "_delta_log").is_dir()

def require_delta(path, layer, notebook):
    if not delta_exists(path):
        raise FileNotFoundError(f"{layer} Delta table not found at {path}. Run {notebook} first "
                                "(or the main notebook), then re-run this cell.")

def write_delta(df, path):
    """Overwrite a Delta table (re-runnable). Few files keeps Google Drive fast."""
    (df.coalesce(1).write.format("delta").mode("overwrite")
       .option("overwriteSchema", "true").save(path))
    return spark.read.format("delta").load(path)

def delta_version(path):
    return spark.sql(f"DESCRIBE HISTORY delta.`{path}`").agg(F.max("version")).first()[0]

print("Spark", spark.version, "ready")
'''

# ----------------------------------------------------------------------------
# RAW
# ----------------------------------------------------------------------------
RAW_MD = """## RAW layer – data ingestion
* Reads the original CSV with **every column as text** (`inferSchema=false`) so no value is changed.
* Adds two audit columns only: `_ingest_ts`, `_source_file`.
* Saves the **RAW Delta table** and verifies schema and record count against the CSV file.
"""

RAW_CODE = r'''# ===== RAW : ingest the original CSV into a Delta table =====
def run_raw():
    print("RAW: reading", CSV_PATH)
    src = spark.read.option("header", True).option("inferSchema", False).csv(str(CSV_PATH))
    raw = (src.withColumn("_ingest_ts", F.current_timestamp())
              .withColumn("_source_file", F.lit(CSV_NAME)))
    raw_tbl = write_delta(raw, RAW_PATH)

    # ---- validation ----
    with open(CSV_PATH, encoding="utf-8") as fh:
        csv_rows = sum(1 for _ in fh) - 1
    n = raw_tbl.count()
    check("RAW", "record count equals CSV rows", n == csv_rows, f"(delta={n:,}, csv={csv_rows:,})")
    check("RAW", "all required columns present",
          all(c in raw_tbl.columns for c in REQUIRED_COLUMNS), REQUIRED_COLUMNS)
    check("RAW", "data kept as original text (no type conversion)",
          all(t == "string" for c, t in raw_tbl.dtypes if not c.startswith("_")))
    sample = raw_tbl.select(*src.columns).limit(1000).toPandas()
    original = pd.read_csv(CSV_PATH, dtype=str, nrows=1000, keep_default_na=False)
    check("RAW", "first 1,000 rows identical to CSV", sample.fillna("").equals(original))
    print(f"RAW Delta table: {RAW_PATH} (version {delta_version(RAW_PATH)})")
    raw_tbl.printSchema()
    raw_tbl.select(*REQUIRED_COLUMNS).show(5, truncate=False)
    return raw_tbl
'''

# ----------------------------------------------------------------------------
# STAGE
# ----------------------------------------------------------------------------
STAGE_MD = """## STAGE layer – data cleaning
| # | Issue in the real data | Rule applied |
|---|---|---|
| 1 | Missing values written as `-` (signal, latency, packet loss, tower) | trimmed, converted to NULL |
| 2 | All columns are text | cast to proper types with `try_cast` (bad values become NULL and are counted) |
| 3 | Non-standard timestamp `2019.11.28_07.27.57` | parsed to `MeasurementTime` + `Date` |
| 4 | Missing / invalid tower id (`-`, `0`) | record removed (cannot be attributed to a tower) |
| 5 | Inconsistent network types (`5G, LTE, HSPA+, HSDPA, HSUPA, UMTS, EDGE, GPRS`) | standardised to `5G / 4G / 3G / 2G`; original kept in `RadioTechnology` |
| 6 | Inconsistent location names (`Ballinlough ED A`, `Centre B ED`) | ` ED` and sub-division letters removed → `Ballinlough`, `Centre` |
| 7 | Invalid signal values (`-200` sentinel, outside −140…−44 dBm; 2G placeholder) | set to NULL |
| 8 | Invalid latency (≤0 ms, >5000 ms, or reported for a 100 %-loss probe) and packet loss outside 0–100 % | set to NULL |
| 9 | Negative data usage | set to NULL |
| 10 | Exact duplicate rows, and duplicate tower records (same tower + same second + same trace) | keep one record per tower per second: the one with a latency probe if any, otherwise the lowest `RecordID` |
| 11 | Missing signal strength | imputed with the median of the same tower & network type (fallback: network-type median); flagged in `SignalImputed` |
| 12 | Units | `DataUsage` converted from kbit/s per 1-s sample to **MB**; `CallDrops` = 1 when the latency probe lost 100 % of packets |

Latency and packet loss are only measured when the app ran a ping probe, so NULL latency means *not measured* and is **not** imputed.
"""

STAGE_CODE = r'''# ===== STAGE : clean, standardise and de-duplicate =====
PLACEHOLDERS = ["", "-", "NA", "N/A", "null", "NULL", "None"]
NETWORK_TYPE_MAP = {"5G": "5G", "LTE": "4G", "LTE-A": "4G", "4G": "4G",
                    "HSPA+": "3G", "HSPA": "3G", "HSDPA": "3G", "HSUPA": "3G", "UMTS": "3G", "WCDMA": "3G", "3G": "3G",
                    "EDGE": "2G", "GPRS": "2G", "GSM": "2G", "2G": "2G"}
SIGNAL_MIN, SIGNAL_MAX = -140.0, -44.0     # valid RSRP range (3GPP TS 36.133)
LATENCY_MAX_MS = 5000.0

def run_stage():
    require_delta(RAW_PATH, "RAW", "01_RAW_Ingestion")
    raw = spark.read.format("delta").load(RAW_PATH)
    n_raw = raw.count()
    report = []
    def log(step, rows, rule):
        report.append({"step": step, "rows_affected": int(rows), "rule": rule})

    text_cols = [c for c in raw.columns if not c.startswith("_")]
    # 1. trim + placeholders -> NULL
    missing_before = raw.select([F.sum(F.trim(F.col(c)).isin(PLACEHOLDERS).cast("int")).alias(c)
                                 for c in text_cols]).first().asDict()
    df = raw.select([F.when(F.trim(F.col(c)).isin(PLACEHOLDERS), None).otherwise(F.trim(F.col(c))).alias(c)
                     for c in text_cols])
    for c, k in missing_before.items():
        if k:
            log("1 missing placeholder -> NULL", k, f"column {c}")

    # 2. data types (try_cast: invalid text becomes NULL instead of failing)
    numeric = {"RecordID": "BIGINT", "DataUsage": "DOUBLE", "CallDrops": "DOUBLE", "SignalStrength": "DOUBLE",
               "Latency": "DOUBLE", "Latitude": "DOUBLE", "Longitude": "DOUBLE"}
    for c, t in numeric.items():
        df = df.withColumn(c + "_typed", F.expr(f"try_cast({c} AS {t})"))
    bad = df.select([F.sum((F.col(c).isNotNull() & F.col(c + "_typed").isNull()).cast("int")).alias(c)
                     for c in numeric]).first().asDict()
    for c in numeric:
        df = df.drop(c).withColumnRenamed(c + "_typed", c)
        log("2 type conversion", bad[c] or 0, f"{c} -> {numeric[c]} (unparseable values set NULL)")

    # 3. timestamp
    df = df.withColumn("MeasurementTime", F.expr("try_to_timestamp(Date, 'yyyy.MM.dd_HH.mm.ss')"))
    bad_ts = df.filter(F.col("MeasurementTime").isNull()).count()
    df = df.filter(F.col("MeasurementTime").isNotNull())
    log("3 invalid timestamp removed", bad_ts, "Date not in yyyy.MM.dd_HH.mm.ss format")

    # 4. tower id
    df = df.withColumn("TowerID", F.upper("TowerID"))
    bad_tower = df.filter(F.col("TowerID").isNull() | (F.col("TowerID") == "0")).count()
    df = df.filter(F.col("TowerID").isNotNull() & (F.col("TowerID") != "0"))
    log("4 missing/invalid TowerID removed", bad_tower, "TowerID NULL or '0'")

    # 5. network type
    map_expr = F.create_map(*[F.lit(x) for kv in NETWORK_TYPE_MAP.items() for x in kv])
    df = (df.withColumn("RadioTechnology", F.upper("NetworkType"))
            .withColumn("NetworkType", F.coalesce(map_expr[F.upper("NetworkType")], F.lit("Unknown"))))
    changed = df.filter(F.col("RadioTechnology") != F.col("NetworkType")).count()
    log("5 network type standardised", changed, "5G / 4G(LTE) / 3G(HSPA+,HSDPA,HSUPA,UMTS) / 2G(EDGE,GPRS)")

    # 6. location names
    clean_loc = F.initcap(F.trim(F.regexp_replace(F.regexp_replace(
        F.regexp_replace(F.col("Location"), r"\bED\b", " "), r"\s+[A-E]$", ""), r"\s+", " ")))
    clean_loc = F.trim(F.regexp_replace(clean_loc, r"\s+[A-E]$", ""))
    df = df.withColumn("LocationOriginal", F.col("Location")) \
           .withColumn("Location", F.coalesce(F.when(clean_loc != "", clean_loc), F.lit("Unknown")))
    changed = df.filter(F.col("Location") != F.col("LocationOriginal")).count()
    log("6 location names standardised", changed, "removed ' ED' and sub-division letters, title case")

    # 7. invalid signal values
    invalid_sig = (F.col("SignalStrength") < SIGNAL_MIN) | (F.col("SignalStrength") > SIGNAL_MAX)
    is_2g = F.col("NetworkType") == "2G"
    log("7 invalid signal -> NULL", df.filter(invalid_sig).count(), f"outside {SIGNAL_MIN}..{SIGNAL_MAX} dBm")
    log("7 2G signal placeholder -> NULL", df.filter(is_2g & F.col("SignalStrength").isNotNull()).count(),
        "RSRP is not defined for 2G (app logs a fixed -51)")
    df = df.withColumn("SignalStrength", F.when(invalid_sig | is_2g, None).otherwise(F.col("SignalStrength")))

    # 8. invalid latency / packet loss
    bad_lat = (F.col("Latency") <= 0) | (F.col("Latency") > LATENCY_MAX_MS) | \
              ((F.col("CallDrops") >= 100) & F.col("Latency").isNotNull())
    bad_loss = (F.col("CallDrops") < 0) | (F.col("CallDrops") > 100)
    log("8 invalid latency -> NULL", df.filter(bad_lat).count(), f"<=0 ms, >{LATENCY_MAX_MS:.0f} ms or on 100% loss")
    log("8 invalid packet loss -> NULL", df.filter(bad_loss).count(), "outside 0..100 %")
    df = (df.withColumn("Latency", F.when(bad_lat, None).otherwise(F.col("Latency")))
            .withColumn("CallDrops", F.when(bad_loss, None).otherwise(F.col("CallDrops"))))

    # 9. negative data usage
    log("9 negative data usage -> NULL", df.filter(F.col("DataUsage") < 0).count(), "DataUsage < 0")
    df = df.withColumn("DataUsage", F.when(F.col("DataUsage") < 0, None).otherwise(F.col("DataUsage")))

    # 10. duplicates
    before = df.count()
    df = df.dropDuplicates([c for c in df.columns if c != "RecordID"])
    exact = before - df.count()
    # keep the most complete record: the one carrying a latency probe first, then the earliest
    w = Window.partitionBy("TowerID", "MeasurementTime", "TraceFile").orderBy(
        F.col("CallDrops").isNull().asc(), F.col("RecordID").asc())
    df = df.withColumn("_rn", F.row_number().over(w))
    dup_tower = df.filter(F.col("_rn") > 1).count()
    df = df.filter(F.col("_rn") == 1).drop("_rn")
    log("10 exact duplicate rows removed", exact, "all columns identical")
    log("10 duplicate tower records removed", dup_tower, "same TowerID + second + trace, kept most complete record")

    # 11. impute missing signal (median of tower+network type, then network type)
    missing_sig = df.filter(F.col("SignalStrength").isNull()).count()
    med_tn = df.groupBy("TowerID", "NetworkType").agg(F.percentile_approx("SignalStrength", 0.5).alias("_m1"))
    med_n = df.groupBy("NetworkType").agg(F.percentile_approx("SignalStrength", 0.5).alias("_m2"))
    df = (df.join(med_tn, ["TowerID", "NetworkType"], "left").join(med_n, ["NetworkType"], "left")
            .withColumn("SignalImputed", F.col("SignalStrength").isNull() & F.coalesce("_m1", "_m2").isNotNull())
            .withColumn("SignalStrength", F.coalesce("SignalStrength", "_m1", "_m2"))
            .drop("_m1", "_m2"))
    still = df.filter(F.col("SignalStrength").isNull()).count()
    log("11 missing signal imputed", missing_sig - still, "median of tower+network type (fallback network type)")
    if still:
        log("11 signal still missing", still, "no valid reading for that network type - left NULL")

    # 12. units + derived columns
    stage = (df.withColumn("DataUsageKbps", F.col("DataUsage"))
               .withColumn("DataUsage", F.round(F.col("DataUsage") / 8 / 1000, 6))   # MB in the 1-s sample
               .withColumn("PacketLossPct", F.col("CallDrops"))
               .withColumn("CallDrops", F.when(F.col("CallDrops").isNull(), None)
                                         .otherwise((F.col("CallDrops") >= 100).cast("int")))
               .withColumn("HasLatencyProbe", F.col("PacketLossPct").isNotNull())
               .withColumn("Date", F.to_date("MeasurementTime"))
               .withColumn("Hour", F.hour("MeasurementTime"))
               .select("RecordID", "TowerID", "Location", "NetworkType", "RadioTechnology",
                       "DataUsage", "DataUsageKbps", "CallDrops", "PacketLossPct", "HasLatencyProbe",
                       "SignalStrength", "SignalImputed", "Latency", "Date", "MeasurementTime", "Hour",
                       "Latitude", "Longitude", "Scenario", "TraceFile", "LocationOriginal"))
    stage_tbl = write_delta(stage, STAGE_PATH)

    # ---- validation ----
    n = stage_tbl.count()
    removed = bad_ts + bad_tower + exact + dup_tower
    check("STAGE", "row count reconciles with RAW", n == n_raw - removed,
          f"(raw={n_raw:,} - removed={removed:,} = {n:,})")
    check("STAGE", "no NULL TowerID / Date / NetworkType",
          stage_tbl.filter(F.col("TowerID").isNull() | F.col("Date").isNull() | F.col("NetworkType").isNull()).count() == 0)
    check("STAGE", "network types standardised",
          {r[0] for r in stage_tbl.select("NetworkType").distinct().collect()} <= {"5G", "4G", "3G", "2G", "Unknown"})
    check("STAGE", "no duplicate tower records",
          stage_tbl.groupBy("TowerID", "MeasurementTime", "TraceFile").count().filter("count > 1").count() == 0)
    check("STAGE", "signal within valid range",
          stage_tbl.filter((F.col("SignalStrength") < SIGNAL_MIN) | (F.col("SignalStrength") > SIGNAL_MAX)).count() == 0)
    check("STAGE", "latency valid (0 < ms <= 5000)",
          stage_tbl.filter((F.col("Latency") <= 0) | (F.col("Latency") > LATENCY_MAX_MS)).count() == 0)
    check("STAGE", "data usage non-negative", stage_tbl.filter(F.col("DataUsage") < 0).count() == 0)

    rep = pd.DataFrame(report)
    rep.to_csv(REPORT_DIR / "stage_cleaning_report.csv", index=False)
    print(f"STAGE Delta table: {STAGE_PATH} (version {delta_version(STAGE_PATH)}), {n:,} rows")
    print(rep.to_string(index=False))
    stage_tbl.select("TowerID", "Location", "NetworkType", "DataUsage", "CallDrops",
                     "SignalStrength", "Latency", "Date").show(5)
    return stage_tbl
'''

# ----------------------------------------------------------------------------
# BASE
# ----------------------------------------------------------------------------
BASE_MD = """## BASE layer – analytics
Main BASE Delta table **`base_tower_daily_kpis`** – one row per *tower × location × network type × day*:
samples, total data usage (MB), average throughput, average signal strength, latency probes,
average / max latency, dropped probes, **call-drop rate**, signal-quality class and latency class.

Business summaries (also saved as Delta tables in the BASE layer):
* `base_location_summary` – network usage by location, average signal, call-drop rate, **high-latency areas**
* `base_network_type_summary` – 5G / 4G / 3G comparison
* `base_tower_ranking` – **tower performance ranking**

Business rules
* Signal quality (RSRP): Excellent ≥ −80 dBm, Good −80…−90, Fair −90…−100, Poor < −100
  (bands are defined for 4G/5G RSRP; 3G values are the app's received-power equivalent and read higher).
* Call-drop rate = probes with 100 % packet loss ÷ latency probes × 100.
* High latency: average latency ≥ 100 ms (a location needs ≥ 5 probes to be classified).
* Tower score (0–100) = weighted average of signal (40 %), throughput (20 %), latency (20 %) and call drops (20 %);
  latency/drop parts are used only when the tower has ≥ 5 probes (weights re-normalised). Towers with < 300 samples are not ranked.
"""

BASE_CODE = r'''# ===== BASE : calculated columns, classifications and business summaries =====
HIGH_LATENCY_MS = 100.0
MIN_PROBES = 5
MIN_RANK_SAMPLES = 300

def signal_quality(c):
    return (F.when(c.isNull(), "Unknown").when(c >= -80, "Excellent").when(c >= -90, "Good")
             .when(c >= -100, "Fair").otherwise("Poor"))

def kpi_aggs():
    return [F.count("*").alias("Samples"),
            F.round(F.sum("DataUsage"), 3).alias("DataUsageMB"),
            F.round(F.avg("DataUsageKbps") / 1000, 3).alias("AvgThroughputMbps"),
            F.round(F.avg("SignalStrength"), 2).alias("AvgSignalDbm"),
            F.sum(F.col("HasLatencyProbe").cast("int")).alias("LatencyProbes"),
            F.round(F.avg("Latency"), 2).alias("AvgLatencyMs"),
            F.max("Latency").alias("MaxLatencyMs"),
            F.coalesce(F.sum("CallDrops"), F.lit(0)).alias("DroppedProbes")]

def add_rates(df):
    return (df.withColumn("CallDropRatePct", F.when(F.col("LatencyProbes") > 0,
                    F.round(F.col("DroppedProbes") / F.col("LatencyProbes") * 100, 2)))
              .withColumn("SignalQuality", signal_quality(F.col("AvgSignalDbm")))
              .withColumn("LatencyClass", F.when(F.col("AvgLatencyMs").isNull(), "Not measured")
                          .when(F.col("AvgLatencyMs") >= HIGH_LATENCY_MS, "High").otherwise("Normal")))

def run_base():
    require_delta(STAGE_PATH, "STAGE", "02_STAGE_Cleaning")
    st = spark.read.format("delta").load(STAGE_PATH)

    # main BASE table: tower x location x network type x day
    base = add_rates(st.groupBy("TowerID", "Location", "NetworkType", "Date").agg(*kpi_aggs()))
    base = base.withColumn("HighLatencyFlag", F.col("LatencyClass") == "High")
    base_tbl = write_delta(base.orderBy("Date", "TowerID"), BASE_PATH)

    # network usage / high-latency areas by location
    loc = add_rates(st.groupBy("Location").agg(F.countDistinct("TowerID").alias("Towers"), *kpi_aggs()))
    loc = (loc.withColumn("IsHighLatencyArea", (F.col("LatencyProbes") >= MIN_PROBES) &
                                              (F.col("AvgLatencyMs") >= HIGH_LATENCY_MS))
              .withColumn("UsageRank", F.row_number().over(Window.orderBy(F.desc("DataUsageMB")))))
    loc_tbl = write_delta(loc, BASE_LOCATION_PATH)

    # network-type comparison
    net = add_rates(st.groupBy("NetworkType").agg(F.countDistinct("TowerID").alias("Towers"), *kpi_aggs()))
    net = net.withColumn("SharePctOfSamples", F.round(F.col("Samples") / F.sum("Samples").over(Window.partitionBy()) * 100, 2))
    net_tbl = write_delta(net, BASE_NETWORK_PATH)

    # tower performance ranking
    main_loc = (st.groupBy("TowerID", "Location").count()
                  .withColumn("_r", F.row_number().over(Window.partitionBy("TowerID").orderBy(F.desc("count"), "Location")))
                  .filter("_r = 1").select("TowerID", F.col("Location").alias("PrimaryLocation")))
    tw = add_rates(st.groupBy("TowerID").agg(F.concat_ws("/", F.sort_array(F.collect_set("NetworkType"))).alias("NetworkTypes"),
                                             *kpi_aggs())).join(main_loc, "TowerID")
    clip = lambda e: F.greatest(F.lit(0.0), F.least(F.lit(1.0), e))
    probes_ok = F.col("LatencyProbes") >= MIN_PROBES
    s_sig = clip((F.col("AvgSignalDbm") + 120) / 50)                 # -120 dBm -> 0, -70 dBm -> 1
    s_thr = clip(F.col("AvgThroughputMbps") / 50)                    # 50 Mbit/s or more -> 1
    s_lat = F.when(probes_ok, clip((200 - F.col("AvgLatencyMs")) / 150))   # 50 ms -> 1, 200 ms -> 0
    s_drp = F.when(probes_ok, clip(1 - F.col("CallDropRatePct") / 10))     # 10 % drops or more -> 0
    num = s_sig * 0.4 + s_thr * 0.2 + F.coalesce(s_lat * 0.2, F.lit(0.0)) + F.coalesce(s_drp * 0.2, F.lit(0.0))
    den = F.lit(0.6) + F.when(s_lat.isNotNull(), 0.2).otherwise(0.0) + F.when(s_drp.isNotNull(), 0.2).otherwise(0.0)
    tw = (tw.withColumn("PerformanceScore", F.round(num / den * 100, 1))
            .withColumn("Ranked", F.col("Samples") >= MIN_RANK_SAMPLES))
    rank_w = Window.orderBy(F.desc("PerformanceScore"), F.desc("Samples"), "TowerID")
    ranked = tw.filter("Ranked").withColumn("PerformanceRank", F.row_number().over(rank_w))
    tw = (ranked.unionByName(tw.filter("NOT Ranked").withColumn("PerformanceRank", F.lit(None).cast("int")))
            .withColumn("PerformanceTier", F.when(~F.col("Ranked"), "Not ranked (<300 samples)")
                        .when(F.col("PerformanceScore") >= 70, "Good")
                        .when(F.col("PerformanceScore") >= 50, "Average").otherwise("Needs attention")))
    rank_tbl = write_delta(tw.orderBy(F.col("PerformanceRank").asc_nulls_last()), BASE_RANKING_PATH)

    # ---- validation ----
    st_tot = st.agg(F.count("*").alias("n"), F.sum("DataUsage").alias("mb"), F.sum("CallDrops").alias("d")).first()
    b_tot = base_tbl.agg(F.sum("Samples").alias("n"), F.sum("DataUsageMB").alias("mb"), F.sum("DroppedProbes").alias("d")).first()
    check("BASE", "samples reconcile with STAGE", b_tot.n == st_tot.n, f"({b_tot.n:,})")
    check("BASE", "data usage reconciles with STAGE (MB)", abs(b_tot.mb - st_tot.mb) < 1, f"({b_tot.mb:,.1f} MB)")
    check("BASE", "dropped probes reconcile with STAGE", b_tot.d == (st_tot.d or 0), f"({b_tot.d})")
    check("BASE", "grain unique (tower, location, network, date)",
          base_tbl.groupBy("TowerID", "Location", "NetworkType", "Date").count().filter("count > 1").count() == 0)
    ranks = [r[0] for r in rank_tbl.filter("Ranked").orderBy("PerformanceRank").select("PerformanceRank").collect()]
    check("BASE", "tower ranks are 1..N", ranks == list(range(1, len(ranks) + 1)), f"({len(ranks)} ranked towers)")
    check("BASE", "every location summarised", loc_tbl.count() == st.select("Location").distinct().count())

    for name, tbl in [("base_location_summary", loc_tbl), ("base_network_type_summary", net_tbl),
                      ("base_tower_ranking", rank_tbl), ("base_tower_daily_kpis", base_tbl)]:
        tbl.toPandas().to_csv(REPORT_DIR / f"{name}.csv", index=False)
    print(f"BASE Delta table: {BASE_PATH} (version {delta_version(BASE_PATH)}), {base_tbl.count():,} rows")
    print("\nNetwork usage by location (top 10):")
    loc_tbl.orderBy("UsageRank").select("Location", "Towers", "Samples", "DataUsageMB", "AvgSignalDbm",
                                        "AvgLatencyMs", "CallDropRatePct", "IsHighLatencyArea").show(10)
    print("High-latency areas:")
    loc_tbl.filter("IsHighLatencyArea").select("Location", "LatencyProbes", "AvgLatencyMs").show()
    print("Network-type comparison:")
    net_tbl.select("NetworkType", "Towers", "Samples", "SharePctOfSamples", "AvgThroughputMbps", "AvgSignalDbm",
                   "AvgLatencyMs", "CallDropRatePct").orderBy("NetworkType").show()
    print("Tower performance ranking (top 10):")
    rank_tbl.filter("Ranked").select("PerformanceRank", "TowerID", "PrimaryLocation", "NetworkTypes", "Samples",
                                     "AvgSignalDbm", "AvgThroughputMbps", "AvgLatencyMs", "CallDropRatePct",
                                     "PerformanceScore", "PerformanceTier").show(10)
    return base_tbl
'''

# ----------------------------------------------------------------------------
# VISUALIZATION
# ----------------------------------------------------------------------------
VIZ_MD = """## VISUALIZATION
All five charts read the **BASE Delta tables** and are saved as PNG files in `outputs/charts/`.
1. Network usage by location 2. Call-drop comparison 3. Latency distribution 4. Network-type comparison 5. Tower performance ranking
"""

VIZ_CODE = r'''# ===== VISUALIZATION : five charts from the BASE layer =====
import matplotlib
import matplotlib.pyplot as plt
import seaborn as sns

def run_visualization(show=True):
    for path, nb in [(BASE_PATH, "03_BASE_Analytics"), (BASE_LOCATION_PATH, "03_BASE_Analytics"),
                     (BASE_NETWORK_PATH, "03_BASE_Analytics"), (BASE_RANKING_PATH, "03_BASE_Analytics")]:
        require_delta(path, "BASE", nb)
    load = lambda p: spark.read.format("delta").load(p).toPandas()
    daily, loc, net, rank = load(BASE_PATH), load(BASE_LOCATION_PATH), load(BASE_NETWORK_PATH), load(BASE_RANKING_PATH)
    sns.set_theme(style="whitegrid")
    NET_COLORS = {"5G": "#4C72B0", "4G": "#55A868", "3G": "#DD8452", "2G": "#8172B3", "Unknown": "#999999"}
    files = []

    def save(fig, name):
        path = CHART_DIR / name
        fig.tight_layout()
        fig.savefig(path, dpi=130, bbox_inches="tight")
        files.append(path)
        plt.show() if show else None
        plt.close(fig)

    # 1. network usage by location
    top = loc.sort_values("DataUsageMB", ascending=False).head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.barh(top["Location"], top["DataUsageMB"] / 1024, color="#4C72B0")
    ax.bar_label(bars, labels=[f"{v/1024:,.1f} GB" for v in top["DataUsageMB"]], padding=3, fontsize=8)
    ax.set(title="1. Network usage by location (top 15, downlink data)", xlabel="Data usage (GB)", ylabel="Location")
    save(fig, "01_network_usage_by_location.png")

    # 2. call-drop comparison (locations with enough latency probes)
    cd = loc[loc["LatencyProbes"] >= MIN_PROBES].sort_values("CallDropRatePct", ascending=False).head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 6))
    colors = ["#C44E52" if v > 0 else "#8C8C8C" for v in cd["CallDropRatePct"]]
    bars = ax.barh(cd["Location"], cd["CallDropRatePct"], color=colors)
    ax.bar_label(bars, labels=[f"{r:.1f}%  ({int(d)}/{int(p)})" for r, d, p in
                               zip(cd["CallDropRatePct"], cd["DroppedProbes"], cd["LatencyProbes"])], padding=3, fontsize=8)
    ax.set(title="2. Call-drop rate by location (dropped probes / latency probes)",
           xlabel="Call-drop rate (%)", ylabel="Location")
    ax.set_xlim(0, max(cd["CallDropRatePct"].max() * 1.35, 1))
    save(fig, "02_call_drop_comparison.png")

    # 3. latency distribution (tower-day averages, by network type)
    lat = daily.dropna(subset=["AvgLatencyMs"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), gridspec_kw={"width_ratios": [3, 2]})
    for nt, g in lat.groupby("NetworkType"):
        ax1.hist(g["AvgLatencyMs"], bins=30, range=(50, 300), alpha=0.6, label=f"{nt} (n={len(g)})", color=NET_COLORS.get(nt))
    ax1.axvline(HIGH_LATENCY_MS, color="red", ls="--", label=f"High-latency threshold ({HIGH_LATENCY_MS:.0f} ms)")
    ax1.set(title="3. Latency distribution (tower-day average)", xlabel="Average latency (ms)", ylabel="Tower-days")
    ax1.legend(fontsize=8)
    order = [n for n in ["5G", "4G", "3G", "2G"] if n in set(lat["NetworkType"])]
    sns.boxplot(data=lat, x="NetworkType", y="AvgLatencyMs", order=order, palette=NET_COLORS, hue="NetworkType",
                legend=False, ax=ax2, showfliers=True)
    ax2.axhline(HIGH_LATENCY_MS, color="red", ls="--")
    ax2.set(title="Latency by network type", xlabel="Network type", ylabel="Average latency (ms)")
    save(fig, "03_latency_distribution.png")

    # 4. network-type comparison
    n2 = net[net["NetworkType"].isin(["5G", "4G", "3G", "2G"])].set_index("NetworkType").reindex(order)
    metrics = [("SharePctOfSamples", "Share of samples (%)"), ("AvgThroughputMbps", "Avg throughput (Mbit/s)"),
               ("AvgSignalDbm", "Avg signal strength (dBm)"), ("AvgLatencyMs", "Avg latency (ms)")]
    fig, axes = plt.subplots(1, 4, figsize=(15, 4.5))
    for ax, (col, label) in zip(axes, metrics):
        vals = n2[col]
        base = -120 if col == "AvgSignalDbm" else 0     # dBm bars start at -120 dBm (very weak)
        bars = ax.bar(n2.index, vals - base, bottom=base, color=[NET_COLORS[i] for i in n2.index])
        ax.bar_label(bars, labels=["n/a" if pd.isna(v) else f"{v:,.1f}" for v in vals], fontsize=8)
        ax.set(title=label, xlabel="Network type")
        if base:
            ax.set_ylim(base, -50)
    axes[0].set_ylabel("Value")
    fig.suptitle("4. Network-type comparison (5G vs 4G vs 3G)", fontsize=13, y=1.03)
    save(fig, "04_network_type_comparison.png")

    # 5. tower performance ranking
    rk = rank[rank["Ranked"]].sort_values("PerformanceRank")
    show_rk = pd.concat([rk.head(10), rk.tail(5)]).drop_duplicates("TowerID").iloc[::-1]
    tier_colors = {"Good": "#55A868", "Average": "#DD8452", "Needs attention": "#C44E52"}
    fig, ax = plt.subplots(figsize=(10, 6.5))
    labels = [f"#{int(r)} {t} ({l})" for r, t, l in zip(show_rk["PerformanceRank"], show_rk["TowerID"], show_rk["PrimaryLocation"])]
    bars = ax.barh(labels, show_rk["PerformanceScore"], color=[tier_colors[t] for t in show_rk["PerformanceTier"]])
    ax.bar_label(bars, fmt="%.1f", padding=3, fontsize=8)
    ax.set(title=f"5. Tower performance ranking (top 10 and bottom 5 of {len(rk)} ranked towers)",
           xlabel="Performance score (0-100)", ylabel="Tower (primary location)", xlim=(0, 105))
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=c, label=t) for t, c in tier_colors.items()], loc="lower right", fontsize=8)
    save(fig, "05_tower_performance_ranking.png")

    check("VIZ", "five charts saved", len(files) == 5 and all(p.stat().st_size > 0 for p in files),
          [p.name for p in files])
    return files
'''

# ----------------------------------------------------------------------------
# ORCHESTRATION (main notebook only)
# ----------------------------------------------------------------------------
ORCH_MD = """## Pipeline automation – RAW → STAGE → BASE → VISUALIZATION
**Platform substitution:** the assignment asks for a *Databricks Job* with dependent tasks.
This project runs on Google Colab, which has no Jobs service, so the cell below is the
equivalent orchestration: the four tasks run **sequentially**, each task starts only if the
task it depends on succeeded, and a run log (status, duration, error) is written to
`outputs/reports/pipeline_run_log.csv`. It is *not* a Databricks Job.

| Task | Depends on |
|---|---|
| RAW | – |
| STAGE | RAW |
| BASE | STAGE |
| VISUALIZATION | BASE |
"""

ORCH_CODE = r'''# ===== RUN THE PIPELINE (Runtime -> Run all) =====
import json, datetime as dt

TASKS = [("RAW", run_raw, None), ("STAGE", run_stage, "RAW"),
         ("BASE", run_base, "STAGE"), ("VISUALIZATION", run_visualization, "BASE")]

def run_pipeline():
    VALIDATION_LOG.clear()
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    status, log = {}, []
    for name, fn, depends_on in TASKS:
        start = dt.datetime.now(dt.timezone.utc)
        if depends_on and status.get(depends_on) != "SUCCESS":
            status[name], err = "SKIPPED", f"upstream task {depends_on} did not succeed"
        else:
            print(f"\n{'='*20} TASK {name} {'='*20}")
            try:
                fn()
                status[name], err = "SUCCESS", ""
            except Exception as exc:
                status[name], err = "FAILED", f"{type(exc).__name__}: {exc}"
                print("ERROR:", err)
        secs = (dt.datetime.now(dt.timezone.utc) - start).total_seconds()
        log.append({"run_id": run_id, "task": name, "depends_on": depends_on or "", "status": status[name],
                    "duration_s": round(secs, 1), "error": err})
    run_log = pd.DataFrame(log)
    log_file = REPORT_DIR / "pipeline_run_log.csv"
    run_log.to_csv(log_file, mode="a", header=not log_file.exists(), index=False)
    pd.DataFrame(VALIDATION_LOG).to_csv(REPORT_DIR / "validation_results.csv", index=False)
    print("\nPIPELINE RUN SUMMARY")
    print(run_log[["task", "depends_on", "status", "duration_s", "error"]].to_string(index=False))
    if any(s != "SUCCESS" for s in status.values()):
        raise RuntimeError("Pipeline did not complete - see the error above, fix it and re-run this cell.")
    return run_log

run_log = run_pipeline()
'''

VERIFY_MD = """## Final verification of the Delta tables"""

VERIFY_CODE = r'''# ===== VERIFY the three layers =====
rows = []
for layer, path in [("RAW", RAW_PATH), ("STAGE", STAGE_PATH), ("BASE", BASE_PATH),
                    ("BASE (summary)", BASE_LOCATION_PATH), ("BASE (summary)", BASE_NETWORK_PATH),
                    ("BASE (summary)", BASE_RANKING_PATH)]:
    t = spark.read.format("delta").load(path)
    rows.append({"layer": layer, "table": Path(path).name, "rows": t.count(), "columns": len(t.columns),
                 "delta_version": delta_version(path), "format": spark.sql(f"DESCRIBE DETAIL delta.`{path}`").first()["format"]})
summary = pd.DataFrame(rows)
summary.to_csv(REPORT_DIR / "delta_table_verification.csv", index=False)
print(summary.to_string(index=False))
v = pd.DataFrame(VALIDATION_LOG)
print(f"\nValidation checks passed: {v.passed.sum()} / {len(v)}")
print("Outputs saved in:", PROJECT_DIR)
'''

STAGE_RUN = {"RAW": "raw_df = run_raw()", "STAGE": "stage_df = run_stage()",
             "BASE": "base_df = run_base()", "VIZ": "chart_files = run_visualization()"}


def md(text):
    return nbf.v4.new_markdown_cell(text)


def code(text):
    return nbf.v4.new_code_cell(text.strip("\n"))


def setup_cells():
    return [md(SETUP_MD), code(SETUP_INSTALL), code(SETUP_CONFIG), code(SETUP_STORAGE), code(SETUP_SPARK)]


def notebook(cells, name):
    nb = nbf.v4.new_notebook()
    nb.cells = cells
    for i, cell in enumerate(nb.cells):  # stable ids -> no diff noise when rebuilding
        cell["id"] = f"cell-{i:02d}"
    nb.metadata = {"colab": {"name": name, "provenance": []},
                   "kernelspec": {"name": "python3", "display_name": "Python 3"},
                   "language_info": {"name": "python"}}
    nbf.write(nb, NB_DIR / name)
    print("wrote", (NB_DIR / name).relative_to(ROOT))


def intro(title, extra):
    return md(f"""# Team 5 – Telecom Network Performance Analysis
### {title}
{extra}

**Business problem:** a telecom operator wants to identify network performance issues across different locations.
**Data:** real drive-test measurements from a major Irish mobile operator (Cork, Nov 2019 – Feb 2020),
public dataset by University College Cork – see `docs/DATASET.md` in the repository.

**How to run:** open in Colab → *Runtime → Run all* → approve the Google Drive sign-in pop-up.
""")


def main():
    NB_DIR.mkdir(exist_ok=True)
    stages = {"RAW": (RAW_MD, RAW_CODE), "STAGE": (STAGE_MD, STAGE_CODE),
              "BASE": (BASE_MD, BASE_CODE), "VIZ": (VIZ_MD, VIZ_CODE)}

    main_nb = "Telecom_ETL_Main.ipynb"
    cells = [intro("Main notebook – complete ETL pipeline (RAW → STAGE → BASE → VISUALIZATION)",
                   colab_badge(main_nb) +
                   "\n\nThis notebook runs the whole pipeline top to bottom. The same code is split into "
                   "four task notebooks (`01_` … `04_`) that mirror the Databricks task layout.")]
    cells += setup_cells()
    for key in ["RAW", "STAGE", "BASE", "VIZ"]:
        text, src = stages[key]
        cells += [md(text + "\n*This cell only defines the task; it is executed by the pipeline cell at the end.*"),
                  code(src)]
    cells += [md(ORCH_MD), code(ORCH_CODE), md(VERIFY_MD), code(VERIFY_CODE)]
    notebook(cells, main_nb)

    parts = [("01_RAW_Ingestion.ipynb", "RAW", "Task 1 – RAW ingestion (no dependency)"),
             ("02_STAGE_Cleaning.ipynb", "STAGE", "Task 2 – STAGE cleaning (depends on RAW)"),
             ("03_BASE_Analytics.ipynb", "BASE", "Task 3 – BASE analytics (depends on STAGE)"),
             ("04_Visualization.ipynb", "VIZ", "Task 4 – Visualization (depends on BASE)")]
    for name, key, title in parts:
        text, src = stages[key]
        cells = [intro(title, colab_badge(name) +
                       "\n\nReads its input from the Delta table written by the previous task in your Drive folder.")]
        cells += setup_cells() + [md(text), code(src), code(STAGE_RUN[key])]
        if key == "VIZ":
            cells.insert(-2, code("HIGH_LATENCY_MS, MIN_PROBES = 100.0, 5   # same thresholds as the BASE task"))
        notebook(cells, name)


if __name__ == "__main__":
    main()
