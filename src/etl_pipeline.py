
import pandas as pd
import json
from pathlib import Path

# ==========================================
# 1. PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORT_DIR = BASE_DIR / "reports"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

print("\n========== AGRIPULSE ETL PIPELINE ==========\n")


# ==========================================
# 2. LOAD CLEANED DATASETS
# ==========================================

farms = pd.read_csv(PROCESSED_DIR / "farms_clean.csv")
crops = pd.read_csv(PROCESSED_DIR / "crop_cycles_clean.csv")
soil = pd.read_csv(PROCESSED_DIR / "soil_tests_clean.csv")

print("Cleaned datasets loaded successfully!")

print("Farms:", len(farms))
print("Crop cycles:", len(crops))
print("Soil tests:", len(soil))


# ==========================================
# 3. LOAD WEATHER DATA
# ==========================================

with open(RAW_DIR / "weather_mock.json", "r", encoding="utf-8") as file:
    weather_data = json.load(file)

weather = pd.DataFrame(weather_data["observations"])

print("Weather observations:", len(weather))


# ==========================================
# 4. CONVERT DATE COLUMNS
# ==========================================

crops["sowing_date"] = pd.to_datetime(
    crops["sowing_date"], errors="coerce"
)

crops["harvest_date"] = pd.to_datetime(
    crops["harvest_date"], errors="coerce"
)

soil["test_date"] = pd.to_datetime(
    soil["test_date"], errors="coerce"
)

weather["observation_date"] = pd.to_datetime(
    weather["observation_date"], errors="coerce"
)


# ==========================================
# 5. PREPARE FARM DATA
# ==========================================

# Keep crop area if available.
# Otherwise, use the farm profile area.

if "area_hectares" in crops.columns:
    crop_area_column = "area_hectares"
else:
    crop_area_column = None

if "area_hectares" in farms.columns:

    if crop_area_column:
        farms = farms.drop(columns=["area_hectares"])

# Merge crop cycles with farm profiles

master = crops.merge(
    farms,
    on="farm_id",
    how="left",
    validate="many_to_one"
)

# Ensure area_hectares exists

if crop_area_column:
    master["area_hectares"] = pd.to_numeric(
        master[crop_area_column], errors="coerce"
    )

elif "area_hectares" not in master.columns:
    raise KeyError(
        "area_hectares is missing from both crop and farm datasets."
    )

master["area_hectares"] = pd.to_numeric(
    master["area_hectares"], errors="coerce"
)

print("\nFarm and crop datasets merged successfully!")


# ==========================================
# 6. ATTACH LATEST SOIL TEST
# ==========================================

soil_columns = [
    "soil_test_date",
    "soil_ph",
    "soil_nitrogen",
    "soil_phosphorus",
    "soil_potassium"
]

def find_previous_soil_test(crop_row):

    candidates = soil[
        (soil["farm_id"] == crop_row["farm_id"]) &
        (soil["test_date"] <= crop_row["sowing_date"])
    ]

    if candidates.empty:
        return pd.Series({
            column: pd.NA for column in soil_columns
        })

    latest = candidates.sort_values(
        "test_date"
    ).iloc[-1]

    return pd.Series({
        "soil_test_date": latest["test_date"],
        "soil_ph": latest["ph"],
        "soil_nitrogen": latest["nitrogen"],
        "soil_phosphorus": latest["phosphorus"],
        "soil_potassium": latest["potassium"]
    })


soil_matches = master.apply(
    find_previous_soil_test,
    axis=1
)

master = pd.concat(
    [master.reset_index(drop=True),
     soil_matches.reset_index(drop=True)],
    axis=1
)

print("Soil information attached successfully!")


# ==========================================
# 7. ATTACH WEATHER INFORMATION
# ==========================================

master = master.merge(
    weather,
    left_on=["district", "sowing_date"],
    right_on=["district", "observation_date"],
    how="left",
    validate="many_to_one"
)

print("Weather information attached successfully!")


# ==========================================
# 8. CALCULATE AGRICULTURAL INDICATORS
# ==========================================

master["harvest_quantity_quintals"] = pd.to_numeric(
    master["harvest_quantity_quintals"],
    errors="coerce"
)

master["selling_price_per_quintal"] = pd.to_numeric(
    master["selling_price_per_quintal"],
    errors="coerce"
)

# Calculate crop yield per hectare

master["yield_quintals_per_hectare"] = (
    master["harvest_quantity_quintals"] /
    master["area_hectares"].where(
        master["area_hectares"] > 0
    )
)

# Calculate estimated revenue

master["estimated_revenue_inr"] = (
    master["harvest_quantity_quintals"] *
    master["selling_price_per_quintal"]
)

# Calculate crop duration

master["crop_duration_days"] = (
    master["harvest_date"] -
    master["sowing_date"]
).dt.days


# ==========================================
# 9. CREATE MATCH STATUS
# ==========================================

master["soil_match_status"] = master[
    "soil_test_date"
].notna().map({
    True: "Available",
    False: "Not available"
})

master["weather_match_status"] = master[
    "observation_date"
].notna().map({
    True: "Available",
    False: "Not available"
})

master["farm_match_status"] = master[
    "farm_name"
].notna().map({
    True: "Available",
    False: "Not available"
})


# ==========================================
# 10. RENAME COLUMNS
# ==========================================

master = master.rename(columns={
    "selling_price_per_quintal":
        "selling_price_inr_per_quintal"
})


# ==========================================
# 11. SAVE MASTER DATASET
# ==========================================

output_file = (
    PROCESSED_DIR / "agri_master_dataset.csv"
)

master.to_csv(
    output_file,
    index=False
)

print("\nMaster dataset saved successfully!")

print("\n========== MISSING WEATHER RECORDS ==========")

missing_weather = master[
    master["weather_match_status"] == "Not available"
]

print(
    missing_weather[
        ["cycle_id", "farm_id", "district", "sowing_date"]
    ].to_string(index=False)
)

# ==========================================
# 12. GENERATE ETL SUMMARY
# ==========================================

summary = [
    ["Metric", "Value"],

    ["Clean crop cycles processed", len(master)],

    ["Farm records matched",
     (master["farm_match_status"] == "Available").sum()],

    ["Soil matches available",
     (master["soil_match_status"] == "Available").sum()],

    ["Soil matches missing",
     (master["soil_match_status"] == "Not available").sum()],

    ["Weather matches available",
     (master["weather_match_status"] == "Available").sum()],

    ["Weather matches missing",
     (master["weather_match_status"] == "Not available").sum()],

    ["Master dataset columns", len(master.columns)],

    ["Missing values in master dataset",
     int(master.isnull().sum().sum())]
]

summary_df = pd.DataFrame(
    summary[1:],
    columns=summary[0]
)

summary_df.to_csv(
    REPORT_DIR / "etl_summary.csv",
    index=False
)


# ==========================================
# 13. DISPLAY FINAL RESULTS
# ==========================================

print("\n========== AGRIPULSE ETL SUMMARY ==========\n")

print(summary_df.to_string(index=False))

print("\n========== MASTER DATASET PREVIEW ==========\n")

print(master.head().to_string(index=False))

print("\n============================================")
print("ETL PIPELINE COMPLETED SUCCESSFULLY!")
print("============================================")

print("\nGenerated files:")

print("1.", output_file)
print("2.", REPORT_DIR / "etl_summary.csv")
