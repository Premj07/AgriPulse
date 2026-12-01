from flask import Flask, render_template, jsonify, redirect, url_for, session, request
from werkzeug.security import generate_password_hash, check_password_hash
from src.crop_recommender import recommend_crops
from src.db_connection import get_connection

app = Flask(__name__)

# Session security key
app.secret_key = "AgriPulse_Secret_Key_2026_Change_Later"


# ---------------- HOME ----------------

@app.route("/")
def home():
    if "farmer_id" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))

@app.route("/crop-analytics")
def crop_analytics():
    return render_template("crop_analytics.html")
# ---------------- REGISTER ----------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        contact_number = request.form.get("contact_number", "").strip()
        place = request.form.get("place", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        full_name = f"{first_name} {last_name}".strip()

        # Validate input
        if not all([first_name, last_name, contact_number, place, password]):
            return render_template(
                "register.html",
                error="Please fill in all fields."
            )

        if len(contact_number) != 10 or not contact_number.isdigit():
            return render_template(
                "register.html",
                error="Enter a valid 10-digit contact number."
            )

        if len(password) < 6:
            return render_template(
                "register.html",
                error="Password must be at least 6 characters."
            )

        if password != confirm_password:
            return render_template(
                "register.html",
                error="Passwords do not match."
            )

        connection = get_connection()

        if connection is None:
            return render_template(
                "register.html",
                error="Database connection failed."
            )

        cursor = connection.cursor()

        try:

            # Check whether contact number already exists
            cursor.execute(
                "SELECT farmer_id FROM farmers_users WHERE contact_number = %s",
                (contact_number,)
            )

            if cursor.fetchone():
                return render_template(
                    "register.html",
                    error="This contact number is already registered."
                )

            # Check duplicate full name
            cursor.execute(
                "SELECT farmer_id FROM farmers_users WHERE full_name = %s",
                (full_name,)
            )

            if cursor.fetchone():
                return render_template(
                    "register.html",
                    error="This name is already registered. Please contact us."
                )

            # Hash password
            password_hash = generate_password_hash(password)

            # Insert farmer into MySQL
            cursor.execute("""
                INSERT INTO farmers_users
                (first_name, last_name, full_name,
                 contact_number, place, password_hash)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                first_name,
                last_name,
                full_name,
                contact_number,
                place,
                password_hash
            ))

            connection.commit()

            return render_template(
                "login.html",
                success="Registration successful! Please login."
            )

        except Exception as e:

            connection.rollback()

            print("Registration error:", e)

            return render_template(
                "register.html",
                error="Registration failed. Please try again."
            )

        finally:
            cursor.close()
            connection.close()

    return render_template("register.html")


# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        password = request.form.get("password", "")

        connection = get_connection()

        if connection is None:
            return render_template(
                "login.html",
                error="Database connection failed."
            )

        cursor = connection.cursor(dictionary=True)

        try:

            cursor.execute("""
                SELECT *
                FROM farmers_users
                WHERE full_name = %s
            """, (full_name,))

            farmer = cursor.fetchone()

            if farmer and check_password_hash(
                farmer["password_hash"], password
            ):

                session.clear()

                session["farmer_id"] = farmer["farmer_id"]
                session["farmer_name"] = farmer["full_name"]

                return redirect(url_for("dashboard"))

            return render_template(
                "login.html",
                error="Invalid name or password."
            )

        except Exception as e:

            print("Login error:", e)

            return render_template(
                "login.html",
                error="Login failed. Please try again."
            )

        finally:
            cursor.close()
            connection.close()

    return render_template("login.html")


# ---------------- DASHBOARD ----------------

@app.route("/dashboard")
def dashboard():

    if "farmer_id" not in session:
        return redirect(url_for("login"))

    return render_template("dashboard.html")


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# ---------------- SUMMARY API ----------------

@app.route("/api/summary")
def summary():

    connection = get_connection()

    if connection is None:
        return {"error": "Database connection failed"}, 500

    try:

        cursor = connection.cursor(dictionary=True)

        queries = {
            "farms": "SELECT COUNT(*) AS total FROM farms",
            "crop_cycles": "SELECT COUNT(*) AS total FROM crop_cycles",
            "soil_tests": "SELECT COUNT(*) AS total FROM soil_tests",
            "weather_records": "SELECT COUNT(*) AS total FROM weather_records"
        }

        result = {}

        for key, query in queries.items():

            cursor.execute(query)

            result[key] = cursor.fetchone()["total"]

        cursor.close()

        return result

    except Exception as e:

        return {"error": str(e)}, 500

    finally:
        connection.close()


# ---------------- CROPS API ----------------

@app.route("/api/crops")
def crops():

    connection = get_connection()

    if connection is None:
        return {"error": "Database connection failed"}, 500

    try:

        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                crop,
                COUNT(*) AS total_cycles,
                SUM(harvest_quantity_quintals) AS total_production,
                SUM(estimated_revenue_inr) AS total_revenue
            FROM crop_cycles
            GROUP BY crop
            ORDER BY total_revenue DESC
        """)

        data = cursor.fetchall()

        cursor.close()

        return data

    except Exception as e:

        return {"error": str(e)}, 500

    finally:
        connection.close()


# ---------------- RUN APP ----------------
# ---------------- FARM MANAGEMENT ----------------

@app.route("/farms", methods=["GET", "POST"])
def farms():

    if "farmer_id" not in session:
        return redirect(url_for("login"))

    farmer_id = session["farmer_id"]

    if request.method == "POST":

        farm_name = request.form.get("farm_name")
        location = request.form.get("location")
        district = request.form.get("district")
        area = request.form.get("area")
        area_unit = request.form.get("area_unit")
        soil_type = request.form.get("soil_type")
        soil_ph = request.form.get("soil_ph") or None
        nitrogen = request.form.get("nitrogen") or None
        phosphorus = request.form.get("phosphorus") or None
        potassium = request.form.get("potassium") or None
        irrigation = request.form.get("irrigation")

        connection = get_connection()

        if connection is None:
            return "Database connection failed", 500

        cursor = connection.cursor()

        try:

            cursor.execute("""
                INSERT INTO farmer_farms (
                    farmer_id,
                    farm_name,
                    location,
                    district,
                    area,
                    area_unit,
                    soil_type,
                    soil_ph,
                nitrogen,
                    phosphorus,
                    potassium,
                    irrigation_available
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                farmer_id,
                farm_name,
                location,
                district,
                area,
                area_unit,
                soil_type,
                soil_ph,
                nitrogen,
                phosphorus,
                potassium,
                irrigation
            ))

            connection.commit()

            return redirect(url_for("farms"))

        except Exception as e:

            connection.rollback()

            print("Farm save error:", e)

            return f"Error saving farm: {e}", 500

        finally:
            cursor.close()
            connection.close()

    # Get only this farmer's farms
    connection = get_connection()

    cursor = connection.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM farmer_farms
        WHERE farmer_id = %s
        ORDER BY farm_id DESC
    """, (farmer_id,))

    farm_list = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template("farms.html", farms=farm_list)

# ---------------- CROP RECOMMENDATION ----------------

@app.route("/recommendations", methods=["GET", "POST"])
def crop_recommendation():

    if "farmer_id" not in session:
        return redirect(url_for("login"))

    farmer_id = session["farmer_id"]

    connection = get_connection()

    if connection is None:
        return "Database connection failed", 500

    cursor = connection.cursor(dictionary=True)

    try:

        # Get farms belonging to the logged-in farmer
        cursor.execute("""
            SELECT *
            FROM farmer_farms
            WHERE farmer_id = %s
        """, (farmer_id,))

        farms = cursor.fetchall()

        recommendations = []
        selected_farm = None
        selected_season = None

        if request.method == "POST":

            farm_id = request.form.get("farm_id")
            selected_season = request.form.get("season")

            # Verify farm belongs to current farmer
            cursor.execute("""
                SELECT *
                FROM farmer_farms
                WHERE farm_id = %s
                AND farmer_id = %s
            """, (farm_id, farmer_id))

            selected_farm = cursor.fetchone()

            if selected_farm:

                # Get historical crop performance
                cursor.execute("""
                    SELECT
                        crop,
                        season,
                        AVG(harvest_quantity_quintals / area_hectares)
                            AS average_yield,
                        AVG(selling_price_inr_per_quintal)
                            AS average_price
                    FROM crop_cycles
                    GROUP BY crop, season
                """)

                historical_data = cursor.fetchall()

                # Generate recommendations
                recommendations = recommend_crops(
                    selected_farm,
                    selected_season,
                    historical_data
                )

        return render_template(
            "recommendations.html",
            farms=farms,
            recommendations=recommendations,
            selected_farm=selected_farm,
            selected_season=selected_season
        )

    except Exception as e:

        print("Recommendation error:", e)

        return f"Recommendation error: {e}", 500

    finally:
        cursor.close()
        connection.close()

@app.route("/api/crop-analytics")
def crop_analytics_api():
    connection = get_connection()

    if connection is None:
        return jsonify({"error": "Database connection failed"}), 500

    try:
        cursor = connection.cursor(dictionary=True)

        # Get the selected season from the frontend
        selected_season = request.args.get("season")

        if selected_season:
            cursor.execute("""
                SELECT
                    crop,
                    season,
                    COUNT(*) AS total_cycles,
                    SUM(harvest_quantity_quintals) AS total_production,
                    AVG(harvest_quantity_quintals / area_hectares) AS average_yield,
                    AVG(selling_price_inr_per_quintal) AS average_price,
                    SUM(estimated_revenue_inr) AS total_revenue
                FROM crop_cycles
                WHERE season = %s
                GROUP BY crop, season
                ORDER BY crop
            """, (selected_season,))

        else:
            cursor.execute("""
                SELECT
                    crop,
                    season,
                    COUNT(*) AS total_cycles,
                    SUM(harvest_quantity_quintals) AS total_production,
                    AVG(harvest_quantity_quintals / area_hectares) AS average_yield,
                    AVG(selling_price_inr_per_quintal) AS average_price,
                    SUM(estimated_revenue_inr) AS total_revenue
                FROM crop_cycles
                GROUP BY crop, season
                ORDER BY crop, season
            """)

        data = cursor.fetchall()

        cursor.close()

        return jsonify(data)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        connection.close()

    if connection is None:
        return jsonify({"error": "Database connection failed"}), 500

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                crop,
                season,
                COUNT(*) AS total_cycles,
                SUM(harvest_quantity_quintals) AS total_production,
                AVG(harvest_quantity_quintals / area_hectares) AS average_yield,
                AVG(selling_price_inr_per_quintal) AS average_price,
                SUM(estimated_revenue_inr) AS total_revenue
            FROM crop_cycles
            GROUP BY crop, season
            ORDER BY crop, season
        """)

        data = cursor.fetchall()

        cursor.close()
        return jsonify(data)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        connection.close()

# ================= SOIL HEALTH API =================

@app.route("/api/soil-health")
def soil_health_api():

    connection = get_connection()

    if connection is None:
        return jsonify({"error": "Database connection failed"}), 500

    try:
        cursor = connection.cursor(dictionary=True)

        # Soil summary statistics
        cursor.execute("""
            SELECT
                COUNT(*) AS total_tests,
                ROUND(AVG(ph), 2) AS average_ph,
                ROUND(AVG(nitrogen), 2) AS average_nitrogen,
                ROUND(AVG(phosphorus), 2) AS average_phosphorus,
                ROUND(AVG(potassium), 2) AS average_potassium
            FROM soil_tests
        """)

        summary = cursor.fetchone()

        # Soil pH classification
        cursor.execute("""
            SELECT
                CASE
                    WHEN ph < 6 THEN 'Acidic'
                    WHEN ph <= 7.5 THEN 'Neutral'
                    ELSE 'Alkaline'
                END AS soil_category,
                COUNT(*) AS total
            FROM soil_tests
            GROUP BY soil_category
        """)

        ph_distribution = cursor.fetchall()

        # Soil test records. Use farm details if farm_id exists in the table.
        try:
            cursor.execute("""
                SELECT
                    s.soil_test_id,
                    s.farm_id,
                    f.farm_name,
                    s.test_date,
                    s.ph,
                    s.nitrogen,
                    s.phosphorus,
                    s.potassium
                FROM soil_tests s
                LEFT JOIN farms f ON s.farm_id = f.farm_id
                ORDER BY s.test_date DESC
            """)
            records = cursor.fetchall()
        except Exception:
            # Fallback for database schema without farm_id relationship
            cursor.execute("""
                SELECT
                    soil_test_id,
                    test_date,
                    ph,
                    nitrogen,
                    phosphorus,
                    potassium
                FROM soil_tests
                ORDER BY test_date DESC
            """)
            records = cursor.fetchall()

        cursor.close()

        return jsonify({
            "summary": summary,
            "ph_distribution": ph_distribution,
            "records": records
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        connection.close()  

@app.route("/soil-health")
def soil_health():
    return render_template("soil_health.html")
# ================= WEATHER DATA API =================

@app.route("/api/weather")
def weather_api():

    connection = get_connection()

    if connection is None:
        return jsonify({"error": "Database connection failed"}), 500

    try:
        cursor = connection.cursor(dictionary=True)

        # WEATHER SUMMARY
        cursor.execute("""
            SELECT
                COUNT(*) AS total_records,
                AVG(temperature_c) AS average_temperature,
                SUM(rainfall_mm) AS total_rainfall,
                AVG(humidity_percent) AS average_humidity
            FROM weather_records
        """)

        summary = cursor.fetchone()

        # WEATHER RECORDS
        cursor.execute("""
            SELECT
                observation_date,
                temperature_c,
                rainfall_mm,
                humidity_percent
            FROM weather_records
            ORDER BY observation_date DESC
        """)

        records = cursor.fetchall()

        # TEMPERATURE DATA
        cursor.execute("""
            SELECT
                observation_date,
                AVG(temperature_c) AS temperature
            FROM weather_records
            GROUP BY observation_date
            ORDER BY observation_date
        """)

        temperature_data = cursor.fetchall()

        # RAINFALL DATA
        cursor.execute("""
            SELECT
                observation_date,
                SUM(rainfall_mm) AS rainfall
            FROM weather_records
            GROUP BY observation_date
            ORDER BY observation_date
        """)

        rainfall_data = cursor.fetchall()

        data = {
            "summary": summary,
            "records": records,
            "temperature_data": temperature_data,
            "rainfall_data": rainfall_data
        }

        cursor.close()

        return jsonify(data)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        connection.close()
@app.route("/weather")
def weather_page():
    return render_template("weather.html")

    # ================= REAL-TIME WEATHER API =================

@app.route("/api/live-weather")
def live_weather():
    import urllib.request
    import json

    try:
        # Pune coordinates
        latitude = 18.5204
        longitude = 73.8567

        url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={latitude}"
            f"&longitude={longitude}"
            "&current=temperature_2m,relative_humidity_2m,"
            "precipitation,wind_speed_10m"
            "&timezone=Asia%2FKolkata"
        )

        with urllib.request.urlopen(url, timeout=10) as response:
            weather_data = json.loads(response.read().decode())

        return jsonify({
            "location": "Pune",
            "current": weather_data["current"],
            "units": weather_data["current_units"]
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/save-live-weather', methods=['POST'])
def save_live_weather():
    try:
        data = request.get_json()

        conn = get_connection()
        cursor = conn.cursor()

        query = """
            INSERT INTO live_weather_history
            (location, temperature_c, humidity_percent,
             precipitation_mm, wind_speed_kmh)
            VALUES (%s, %s, %s, %s, %s)
        """

        values = (
            data.get('location'),
            data.get('temperature'),
            data.get('humidity'),
            data.get('precipitation'),
            data.get('wind_speed')
        )

        cursor.execute(query, values)
        conn.commit()

        cursor.close()
        conn.close()

        return jsonify({
            "success": True,
            "message": "Weather data saved successfully"
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

    @app.route('/api/live-weather-history')
def live_weather_history():
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        query = """
            SELECT
                location,
                temperature_c,
                humidity_percent,
                precipitation_mm,
                wind_speed_kmh,
                recorded_at
            FROM live_weather_history
            ORDER BY recorded_at DESC
            LIMIT 100
        """

        cursor.execute(query)
        records = cursor.fetchall()

        cursor.close()
        conn.close()

        # Reverse records so charts display oldest to newest
        records.reverse()

        return jsonify(records)

    except Exception as e:
        return jsonify({
            "error": str(e)
        }), 500

if __name__ == "__main__":
    app.run(debug=True)