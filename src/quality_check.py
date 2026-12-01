
import pandas as pd
import os

# ==========================================
# 1. DEFINE PROJECT PATHS
# ==========================================

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")
REPORT_DIR = os.path.join(BASE_DIR, "reports")

os.makedirs(PROCESSED_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)


# ==========================================
# 2. FUNCTION TO CHECK DATA QUALITY
# ==========================================

def create_quality_report(name, original, cleaned,
                          duplicates, invalid, incomplete=0):

    report = {
        "Dataset": name,
        "Rows_Before": len(original),
        "Rows_After": len(cleaned),
        "Missing_Values_Before": int(original.isnull().sum().sum()),
        "Missing_Values_After": int(cleaned.isnull().sum().sum()),
        "Duplicate_Rows": duplicates,
        "Invalid_Rows": invalid,
        "Incomplete_Rows": incomplete,
        "Rows_Removed": len(original) - len(cleaned)
    }

    return report


# ==========================================
# 3. LOAD RAW DATASETS
# ==========================================

print("\n========== AGRIPULSE DATA QUALITY ==========")

farms = pd.read_csv(os.path.join(RAW_DIR, "farms.csv"))
crops = pd.read_csv(os.path.join(RAW_DIR, "crop_cycles.csv"))
soil = pd.read_csv(os.path.join(RAW_DIR, "soil_tests.csv"))

print("\nRaw datasets loaded successfully!")

print("Farms:", len(farms))
print("Crop cycles:", len(crops))
print("Soil tests:", len(soil))


# ==========================================
# 4. FARM DATA QUALITY
# ==========================================

farms["area_hectares"] = pd.to_numeric(
    farms["area_hectares"], errors="coerce"
)

farm_duplicates = farms.duplicated(
    subset=["farm_id"], keep="first"
)

farm_invalid = (
    farms["farm_id"].isna()
    | farms["farm_name"].isna()
    | farms["district"].isna()
    | farms["location"].isna()
    | farms["area_hectares"].isna()
    | (farms["area_hectares"] <= 0)
)

clean_farms = farms.loc[
    ~(farm_duplicates | farm_invalid)
].copy()

farm_report = create_quality_report(
    "Farms",
    farms,
    clean_farms,
    int(farm_duplicates.sum()),
    int(farm_invalid.sum())
)


# ==========================================
# 5. CROP CYCLE DATA QUALITY
# ==========================================

crops["area_hectares"] = pd.to_numeric(
    crops["area_hectares"], errors="coerce"
)

numeric_columns = [
    "fertilizer_kg",
    "harvest_quantity_quintals",
    "selling_price_per_quintal"
]

for column in numeric_columns:
    crops[column] = pd.to_numeric(
        crops[column], errors="coerce"
    )

crops["sowing_date"] = pd.to_datetime(
    crops["sowing_date"], errors="coerce"
)

crops["harvest_date"] = pd.to_datetime(
    crops["harvest_date"], errors="coerce"
)

# Detect duplicate crop cycles using business fields.
crop_duplicates = crops.duplicated(
    subset=[
        "farm_id", "crop", "season", "sowing_date"
    ],
    keep="first"
)

# Detect incomplete crop cycles.
crop_incomplete = crops["harvest_date"].isna()

# Detect invalid records.
crop_invalid = (
    crops["cycle_id"].isna()
    | crops["farm_id"].isna()
    | crops["crop"].isna()
    | crops["season"].isna()
    | crops["sowing_date"].isna()
    | crops["area_hectares"].isna()
    | (crops["area_hectares"] <= 0)
    | (crops[numeric_columns].isna().any(axis=1))
    | (crops[numeric_columns] < 0).any(axis=1)
    | (
        crops["harvest_date"].notna()
        & (crops["harvest_date"] < crops["sowing_date"])
    )
)

# Keep only valid completed crop cycles.
crop_bad = crop_duplicates | crop_incomplete | crop_invalid

clean_crops = crops.loc[~crop_bad].copy()

# Save rejected crop cycles separately for auditing.
rejected_crops = crops.loc[crop_bad].copy()

crop_report = create_quality_report(
    "Crop Cycles",
    crops,
    clean_crops,
    int(crop_duplicates.sum()),
    int(crop_invalid.sum()),
    int(crop_incomplete.sum())
)


# ==========================================
# 6. SOIL TEST DATA QUALITY
# ==========================================

soil["ph"] = pd.to_numeric(soil["ph"], errors="coerce")

soil_numeric = ["nitrogen", "phosphorus", "potassium"]

for column in soil_numeric:
    soil[column] = pd.to_numeric(
        soil[column], errors="coerce"
    )

soil["test_date"] = pd.to_datetime(
    soil["test_date"], errors="coerce"
)

soil_duplicates = soil.duplicated(
    subset=["farm_id", "test_date"],
    keep="first"
)

soil_invalid = (
    soil["test_id"].isna()
    | soil["farm_id"].isna()
    | soil["test_date"].isna()
    | soil["ph"].isna()
    | (soil["ph"] < 0)
    | (soil["ph"] > 14)
    | (soil[soil_numeric].isna().any(axis=1))
    | (soil[soil_numeric] < 0).any(axis=1)
)

soil_bad = soil_duplicates | soil_invalid

clean_soil = soil.loc[~soil_bad].copy()

rejected_soil = soil.loc[soil_bad].copy()

soil_report = create_quality_report(
    "Soil Tests",
    soil,
    clean_soil,
    int(soil_duplicates.sum()),
    int(soil_invalid.sum())
)


# ==========================================
# 7. OUTLIER ASSESSMENT
# ==========================================

outlier_results = []

outlier_columns = {
    "Crop Cycles": (
        crops,
        ["area_hectares", "harvest_quantity_quintals",
         "selling_price_per_quintal"]
    ),
    "Soil Tests": (
        soil,
        ["nitrogen", "phosphorus", "potassium"]
    )
}

for dataset_name, (df, columns) in outlier_columns.items():

    for column in columns:

        values = df[column].dropna()

        if len(values) < 4:
            outlier_count = 0
        else:
            q1 = values.quantile(0.25)
            q3 = values.quantile(0.75)
            iqr = q3 - q1

            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr

            outlier_count = int(
                ((values < lower) | (values > upper)).sum()
            )

        outlier_results.append({
            "Dataset": dataset_name,
            "Column": column,
            "Outlier_Count": outlier_count
        })


# ==========================================
# 8. SAVE CLEANED DATASETS
# ==========================================

clean_farms.to_csv(
    os.path.join(PROCESSED_DIR, "farms_clean.csv"),
    index=False
)

clean_crops.to_csv(
    os.path.join(PROCESSED_DIR, "crop_cycles_clean.csv"),
    index=False
)

clean_soil.to_csv(
    os.path.join(PROCESSED_DIR, "soil_tests_clean.csv"),
    index=False
)

rejected_crops.to_csv(
    os.path.join(REPORT_DIR, "rejected_crop_cycles.csv"),
    index=False
)

rejected_soil.to_csv(
    os.path.join(REPORT_DIR, "rejected_soil_tests.csv"),
    index=False
)


# ==========================================
# 9. GENERATE QUALITY REPORT
# ==========================================

quality_report = pd.DataFrame([
    farm_report,
    crop_report,
    soil_report
])

outlier_report = pd.DataFrame(outlier_results)

quality_report.to_csv(
    os.path.join(REPORT_DIR, "data_quality_report.csv"),
    index=False
)

outlier_report.to_csv(
    os.path.join(REPORT_DIR, "outlier_report.csv"),
    index=False
)


# ==========================================
# 10. DISPLAY RESULTS
# ==========================================

print("\n========== DATA QUALITY REPORT ==========")

print(quality_report.to_string(index=False))

print("\n========== OUTLIER REPORT ==========")

print(outlier_report.to_string(index=False))

print("\n========== CLEANING COMPLETED ==========")

print("Cleaned files saved in data/processed/")
print("Quality reports saved in reports/")
