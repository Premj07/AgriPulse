
# src/crop_recommender.py

CROP_PROFILES = {
    "Soybean": {
        "seasons": ["Kharif"],
        "ph_min": 6.0,
        "ph_max": 7.5,
        "soil_types": ["Black Soil", "Loamy Soil"],
        "irrigation": "Rain-fed",
    },

    "Sugarcane": {
        "seasons": ["Kharif"],
        "ph_min": 6.0,
        "ph_max": 7.5,
        "soil_types": ["Black Soil", "Loamy Soil", "Alluvial Soil"],
        "irrigation": "Available",
    },

    "Tomato": {
        "seasons": ["Kharif", "Rabi"],
        "ph_min": 6.0,
        "ph_max": 7.0,
        "soil_types": ["Black Soil", "Loamy Soil", "Alluvial Soil"],
        "irrigation": "Available",
    },

    "Onion": {
        "seasons": ["Rabi"],
        "ph_min": 6.0,
        "ph_max": 7.0,
        "soil_types": ["Black Soil", "Loamy Soil"],
        "irrigation": "Available",
    },

    "Wheat": {
        "seasons": ["Rabi"],
        "ph_min": 6.0,
        "ph_max": 7.5,
        "soil_types": ["Black Soil", "Loamy Soil", "Alluvial Soil"],
        "irrigation": "Available",
    },
}


def normalize_season(season):
    """Convert season values into a consistent format."""

    season = str(season).lower()

    if "kharif" in season:
        return "Kharif"

    if "rabi" in season:
        return "Rabi"

    return season.title()


def recommend_crops(farm, season, historical_data):

    recommendations = []

    selected_season = normalize_season(season)

    soil_ph = farm.get("soil_ph")
    soil_type = farm.get("soil_type")
    irrigation = farm.get("irrigation_available")

    # Safely convert soil pH
    try:
        soil_ph = float(soil_ph) if soil_ph is not None else None
    except (ValueError, TypeError):
        soil_ph = None

    for crop, profile in CROP_PROFILES.items():

        score = 0
        reasons = []
        warnings = []

        # ----------------------------------------
        # 1. SEASON COMPATIBILITY (35 POINTS)
        # ----------------------------------------

        if selected_season in profile["seasons"]:
            score += 35
            reasons.append("Suitable for the selected season")
        else:
            warnings.append("Not recommended for the selected season")

        # ----------------------------------------
        # 2. SOIL PH COMPATIBILITY (20 POINTS)
        # ----------------------------------------

        if soil_ph is not None:

            if profile["ph_min"] <= soil_ph <= profile["ph_max"]:
                score += 20
                reasons.append("Soil pH is within the ideal range")

            elif profile["ph_min"] - 0.5 <= soil_ph <= profile["ph_max"] + 0.5:
                score += 12
                reasons.append("Soil pH is moderately suitable")
                warnings.append("Soil pH adjustment may be beneficial")

            else:
                score += 5
                warnings.append("Soil pH may require significant improvement")

        else:
            score += 10
            warnings.append("Soil pH information is unavailable")

        # ----------------------------------------
        # 3. SOIL TYPE (15 POINTS)
        # ----------------------------------------

        if soil_type:

            if soil_type in profile["soil_types"]:
                score += 15
                reasons.append("Soil type is compatible with this crop")

            else:
                score += 5
                warnings.append("Soil type compatibility is limited")

        else:
            score += 7
            warnings.append("Soil type information is unavailable")

        # ----------------------------------------
        # 4. IRRIGATION (15 POINTS)
        # ----------------------------------------

        if irrigation:

            if irrigation == profile["irrigation"]:
                score += 15
                reasons.append("Irrigation conditions match crop requirements")

            elif irrigation == "Available":
                score += 12
                reasons.append("Irrigation is available")

            elif irrigation == "Rain-fed":
                score += 10
                reasons.append("Rain-fed cultivation may be possible")

            else:
                score += 5
                warnings.append("Irrigation availability may be a limitation")

        else:
            score += 7
            warnings.append("Irrigation information is unavailable")

        # ----------------------------------------
        # 5. HISTORICAL PERFORMANCE (15 POINTS)
        # ----------------------------------------

        historical = []

        for record in historical_data:

            record_crop = str(record.get("crop", "")).lower()
            record_season = str(record.get("season", "")).lower()

            if record_crop == crop.lower() and selected_season.lower() in record_season:

                historical.append(record)

        average_yield = 0
        average_price = 0

        if historical:

            yields = []
            prices = []

            for record in historical:

                try:
                    yields.append(float(record.get("average_yield", 0)))
                except (ValueError, TypeError):
                    pass

                try:
                    prices.append(float(record.get("average_price", 0)))
                except (ValueError, TypeError):
                    pass

            if yields:
                average_yield = sum(yields) / len(yields)

            if prices:
                average_price = sum(prices) / len(prices)

            # Historical data availability
            score += 5
            reasons.append("Historical crop performance data available")

            # Yield performance
            if average_yield > 0:

                if average_yield >= 100:
                    score += 5
                    reasons.append("Strong historical yield performance")

                elif average_yield >= 40:
                    score += 3
                    reasons.append("Moderate historical yield performance")

                else:
                    score += 2
                    reasons.append("Historical yield data available")

            # Selling price information
            if average_price > 0:
                score += 5
                reasons.append("Historical selling price available")

        else:
            warnings.append("No historical data for this crop and season")

        # ----------------------------------------
        # FINAL SCORE
        # ----------------------------------------

        score = min(round(score), 100)

        # Recommendation category
        if score >= 80:
            category = "Highly Suitable"

        elif score >= 65:
            category = "Suitable"

        elif score >= 50:
            category = "Moderately Suitable"

        else:
            category = "Low Suitability"

        recommendations.append({
            "crop": crop,
            "score": score,
            "category": category,
            "average_yield": round(average_yield, 2),
            "average_price": round(average_price, 2),
            "reasons": reasons,
            "warnings": warnings
        })

    # Rank recommendations by score
    recommendations.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return recommendations
