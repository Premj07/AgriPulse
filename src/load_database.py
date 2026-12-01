
import pandas as pd
import json
from pathlib import Path

from db_connection import get_connection

# ==========================================
# 1. PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

print("\n========== AGRIPULSE DATABASE LOADER ==========\n")


# ==========================================
# 2. HELPER FUNCTION
# ==========================================

def clean_value(value):

    if pd.isna(value):
        return None

    if isinstance(value, pd.Timestamp):
        return value.date()

    if hasattr(value, "item"):
        value = value.item()

    return value


def dataframe_records(df, columns):

    records = []

    for row in df[columns].to_dict(orient="records"):
        records.append(
            tuple(clean_value(row[column]) for column in columns)
        )

    return records


# ==========================================
# 3. LOAD SOURCE DATASETS
# ==========================================

farms = pd.read_csv(PROCESSED_DIR / "farms_clean.csv")

master = pd.read_csv(
    PROCESSED_DIR / "agri_master_dataset.csv"
)

soil = pd.read_csv(
    PROCESSED_DIR / "soil_tests_clean.csv"
)

with open(
    RAW_DIR / "weather_mock.json",
    "r",
    encoding="utf-8"
) as file:
    weather_data = json.load(file)

weather = pd.DataFrame(weather_data["observations"])

print("All source datasets loaded successfully!")

print("Farms:", len(farms))
print("Crop cycles:", len(master))
print("Soil tests:", len(soil))
print("Weather records:", len(weather))


# ==========================================
# 4. PREPARE DATE COLUMNS
# ==========================================

master["sowing_date"] = pd.to_datetime(
    master["sowing_date"], errors="coerce"
)

master["harvest_date"] = pd.to_datetime(
    master["harvest_date"], errors="coerce"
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

farm_data = farms.rename(columns={
    "area_hectares": "total_area_hectares"
})

farm_columns = [
    "farm_id",
    "farm_name",
    "district",
    "location",
    "total_area_hectares"
]

farm_records = dataframe_records(
    farm_data,
    farm_columns
)


# ==========================================
# 6. PREPARE CROP DATA
# ==========================================

crop_columns = [
    "cycle_id",
    "farm_id",
    "crop",
    "season",
    "sowing_date",
    "harvest_date",
    "area_hectares",
    "fertilizer_kg",
    "harvest_quantity_quintals",
    "selling_price_inr_per_quintal",
    "price_unit",
    "yield_quintals_per_hectare",
    "estimated_revenue_inr",
    "crop_duration_days"
]

crop_records = dataframe_records(
    master,
    crop_columns
)


# ==========================================
# 7. PREPARE SOIL DATA
# ==========================================

soil_columns = [
    "test_id",
    "farm_id",
    "test_date",
    "ph",
    "nitrogen",
    "phosphorus",
    "potassium"
]

soil_records = dataframe_records(
    soil,
    soil_columns
)


# ==========================================
# 8. PREPARE WEATHER DATA
# ==========================================

weather_columns = [
    "district",
    "observation_date",
    "temperature_c",
    "rainfall_mm",
    "humidity_percent"
]

weather_records = dataframe_records(
    weather,
    weather_columns
)


# ==========================================
# 9. CONNECT TO MYSQL
# ==========================================

connection = get_connection()

if connection is None:
    raise SystemExit("Database connection failed. Import cancelled.")

cursor = connection.cursor()

try:

    # ======================================
    # 10. INSERT FARMS
    # ======================================

    farm_sql = """
    INSERT INTO farms
    (farm_id, farm_name, district, location, total_area_hectares)
    VALUES (%s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE
        farm_name = VALUES(farm_name),
        district = VALUES(district),
        location = VALUES(location),
        total_area_hectares = VALUES(total_area_hectares)
    """

    cursor.executemany(farm_sql, farm_records)

    print("\nFarm data imported successfully!")


    # ======================================
    # 11. INSERT CROP CYCLES
    # ======================================

    crop_sql = """
    INSERT INTO crop_cycles (
        cycle_id,
        farm_id,
        crop,
        season,
        sowing_date,
        harvest_date,
        area_hectares,
        fertilizer_kg,
        harvest_quantity_quintals,
        selling_price_inr_per_quintal,
        price_unit,
        yield_quintals_per_hectare,
        estimated_revenue_inr,
        crop_duration_days
    )
    VALUES (
        %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s, %s
    )
    ON DUPLICATE KEY UPDATE
        farm_id = VALUES(farm_id),
        crop = VALUES(crop),
        season = VALUES(season),
        sowing_date = VALUES(sowing_date),
        harvest_date = VALUES(harvest_date),
        area_hectares = VALUES(area_hectares),
        fertilizer_kg = VALUES(fertilizer_kg),
        harvest_quantity_quintals = VALUES(harvest_quantity_quintals),
        selling_price_inr_per_quintal = VALUES(selling_price_inr_per_quintal),
        price_unit = VALUES(price_unit),
        yield_quintals_per_hectare = VALUES(yield_quintals_per_hectare),
        estimated_revenue_inr = VALUES(estimated_revenue_inr),
        crop_duration_days = VALUES(crop_duration_days)
    """

    cursor.executemany(crop_sql, crop_records)

    print("Crop cycle data imported successfully!")


    # ======================================
    # 12. INSERT SOIL TESTS
    # ======================================

    soil_sql = """
    INSERT INTO soil_tests (
        soil_test_id,
        farm_id,
        test_date,
        ph,
        nitrogen,
        phosphorus,
        potassium
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE
        farm_id = VALUES(farm_id),
        test_date = VALUES(test_date),
        ph = VALUES(ph),
        nitrogen = VALUES(nitrogen),
        phosphorus = VALUES(phosphorus),
        potassium = VALUES(potassium)
    """

    cursor.executemany(soil_sql, soil_records)

    print("Soil test data imported successfully!")


    # ======================================
    # 13. INSERT WEATHER RECORDS
    # ======================================

    weather_sql = """
    INSERT INTO weather_records (
        district,
        observation_date,
        temperature_c,
        rainfall_mm,
        humidity_percent
    )
    VALUES (%s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE
        temperature_c = VALUES(temperature_c),
        rainfall_mm = VALUES(rainfall_mm),
        humidity_percent = VALUES(humidity_percent)
    """

    cursor.executemany(weather_sql, weather_records)

    print("Weather data imported successfully!")


    # ======================================
    # 14. COMMIT TRANSACTION
    # ======================================

    connection.commit()

    print("\nAll datasets committed to MySQL!")


    # ======================================
    # 15. VERIFY DATABASE RECORDS
    # ======================================

    print("\n========== DATABASE VERIFICATION ==========\n")

    tables = [
        "farms",
        "crop_cycles",
        "soil_tests",
        "weather_records"
    ]

    for table in tables:

        cursor.execute(
            f"SELECT COUNT(*) FROM `{table}`"
        )

        count = cursor.fetchone()[0]

        print(f"{table}: {count} records")


    # ======================================
    # 16. DISPLAY CROP ANALYTICS
    # ======================================

    cursor.execute("""
        SELECT
            crop,
            COUNT(*) AS total_cycles,
            ROUND(AVG(yield_quintals_per_hectare), 2)
                AS average_yield,
            ROUND(SUM(estimated_revenue_inr), 2)
                AS total_revenue
        FROM crop_cycles
        GROUP BY crop
        ORDER BY crop
    """)

    print("\n========== CROP ANALYTICS ==========\n")

    for row in cursor.fetchall():
        print(row)

    print("\nDATABASE IMPORT COMPLETED SUCCESSFULLY!")


except Exception as error:

    connection.rollback()

    print("\nDATABASE IMPORT FAILED!")
    print("Error:", error)
    print("All changes in this import transaction were rolled back.")

    raise

finally:

    cursor.close()
    connection.close()

    print("\nMySQL connection closed.")
