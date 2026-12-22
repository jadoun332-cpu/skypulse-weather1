"""
SkyPulse Python (Flask) Weather & Safety Advisory App
-----------------------------------------------------
Routes:
  GET /              -> Renders the responsive web dashboard
  GET /api/search    -> Geocoding search via Open-Meteo
  GET /api/weather   -> Live weather + AQI + Python Advisory & Alert report
                        (Supports ?simulate=heatwave|storm|pollution|cold_drop for college demos)
"""

from datetime import datetime, timedelta
from flask import Flask, jsonify, render_template, request, send_from_directory
import requests

from advisory_engine import generate_advisory_report

app = Flask(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AQI_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"

DEFAULT_CITY = {
    "name": "Sikandra Rao",
    "region": "Uttar Pradesh",
    "country": "India",
    "lat": 27.6886,
    "lon": 78.3799,
    "timezone": "Asia/Kolkata",
}


def build_fallback_data(base_temp=20.0, condition_code=1, rain_prob=10, aqi=68):
    """Fallback dataset used when offline or API calls fail."""
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    hourly_times, hourly_temps, hourly_rain, hourly_codes = [], [], [], []
    for i in range(48):
        dt = now + timedelta(hours=i)
        hourly_times.append(dt.strftime("%Y-%m-%dT%H:00"))
        hourly_temps.append(round(base_temp + 4.5 * ((i % 24) - 10) / 10, 1))
        hourly_rain.append(rain_prob)
        hourly_codes.append(condition_code)

    daily_times, daily_max, daily_min, daily_codes = [], [], [], []
    daily_rain_prob, daily_rain_sum, daily_uv, daily_wind = [], [], [], []
    daily_sr, daily_ss = [], []
    for d in range(7):
        dt = now + timedelta(days=d)
        ds = dt.strftime("%Y-%m-%d")
        daily_times.append(ds)
        daily_max.append(round(base_temp + 5, 1))
        daily_min.append(round(base_temp - 5, 1))
        daily_codes.append(condition_code)
        daily_rain_prob.append(rain_prob)
        daily_rain_sum.append(0.0 if rain_prob < 40 else 18.0)
        daily_uv.append(5.2 if base_temp < 32 else 8.8)
        daily_wind.append(12.0)
        daily_sr.append(f"{ds}T07:02")
        daily_ss.append(f"{ds}T17:26")

    return (
        {
            "current": {
                "temperature_2m": base_temp,
                "apparent_temperature": round(base_temp - 0.5, 1),
                "relative_humidity_2m": 56,
                "wind_speed_10m": 11,
                "surface_pressure": 1015,
                "cloud_cover": 22,
                "weather_code": condition_code,
                "is_day": 1 if 6 <= now.hour < 18 else 0,
            },
            "hourly": {
                "time": hourly_times,
                "temperature_2m": hourly_temps,
                "precipitation_probability": hourly_rain,
                "weather_code": hourly_codes,
            },
            "daily": {
                "time": daily_times,
                "weather_code": daily_codes,
                "temperature_2m_max": daily_max,
                "temperature_2m_min": daily_min,
                "precipitation_probability_max": daily_rain_prob,
                "precipitation_sum": daily_rain_sum,
                "uv_index_max": daily_uv,
                "wind_speed_10m_max": daily_wind,
                "sunrise": daily_sr,
                "sunset": daily_ss,
            },
        },
        {"us_aqi": aqi, "pm2_5": round(aqi * 0.35, 1), "pm10": round(aqi * 0.65, 1)},
    )


def apply_simulation_scenario(weather, aqi, scenario):
    """Apply realistic hazardous scenarios for college project demos & testing."""
    scenario = (scenario or "").lower()
    if scenario == "heatwave":
        weather["current"]["temperature_2m"] = 43.2
        weather["current"]["apparent_temperature"] = 46.0
        weather["current"]["weather_code"] = 0
        weather["daily"]["temperature_2m_max"][0] = 43.5
        weather["daily"]["uv_index_max"][0] = 9.4
        weather["hourly"]["temperature_2m"] = [
            round(33 + 10.5 * (i % 24) / 14, 1) if (i % 24) <= 14 else round(43.5 - (i % 24 - 14) * 1.1, 1)
            for i in range(len(weather["hourly"]["temperature_2m"]))
        ]
    elif scenario == "storm":
        weather["current"]["temperature_2m"] = 24.5
        weather["current"]["weather_code"] = 95
        weather["current"]["wind_speed_10m"] = 58
        weather["daily"]["precipitation_sum"][0] = 48.5
        weather["daily"]["precipitation_probability_max"][0] = 95
        weather["daily"]["wind_speed_10m_max"][0] = 62
        if weather["hourly"]["weather_code"]:
            weather["hourly"]["weather_code"][2] = 95
        weather["hourly"]["precipitation_probability"][:12] = [90] * min(12, len(weather["hourly"]["precipitation_probability"]))
    elif scenario == "pollution":
        aqi["us_aqi"] = 235
        aqi["pm2_5"] = 142.0
        aqi["pm10"] = 215.0
        weather["current"]["weather_code"] = 45
    elif scenario == "rain":
        weather["current"]["temperature_2m"] = 22.0
        weather["current"]["relative_humidity_2m"] = 88
        weather["current"]["weather_code"] = 63
        weather["current"]["wind_speed_10m"] = 22
        weather["daily"]["precipitation_sum"][0] = 24.5
        weather["daily"]["precipitation_probability_max"][0] = 88
        weather["hourly"]["weather_code"] = [63] * len(weather["hourly"]["weather_code"])
        weather["hourly"]["precipitation_probability"] = [85] * len(weather["hourly"]["precipitation_probability"])
    elif scenario == "snowfall":
        weather["current"]["temperature_2m"] = -1.5
        weather["current"]["apparent_temperature"] = -5.0
        weather["current"]["relative_humidity_2m"] = 82
        weather["current"]["weather_code"] = 73
        weather["daily"]["temperature_2m_min"][0] = -4.0
        weather["daily"]["temperature_2m_max"][0] = 1.0
        weather["hourly"]["weather_code"] = [73] * len(weather["hourly"]["weather_code"])
        weather["hourly"]["temperature_2m"] = [
            round(-1.5 + (i % 12) * 0.15, 1) for i in range(len(weather["hourly"]["temperature_2m"]))
        ]
    elif scenario == "cold_drop":
        weather["current"]["temperature_2m"] = 18.0
        weather["daily"]["temperature_2m_min"][0] = 4.2
        weather["hourly"]["temperature_2m"] = [
            round(18.0 - (i * 1.4), 1) if i <= 9 else round(5.4 + (i - 9) * 0.5, 1)
            for i in range(len(weather["hourly"]["temperature_2m"]))
        ]
    return weather, aqi


@app.route("/")
def index():
    return render_template("index.html", default_city=DEFAULT_CITY)


@app.route("/sw.js")
def service_worker():
    return send_from_directory("static", "sw.js", mimetype="application/javascript")


@app.route("/favicon.ico")
def favicon():
    return send_from_directory("static", "favicon.png", mimetype="image/png")


@app.route("/api/map-points")
def get_map_points():
    """Return live weather + AQI markers for major nearby & global cities."""
    ref_cities = [
        {"name": "Sikandra Rao", "lat": 27.6886, "lon": 78.3799},
        {"name": "Aligarh", "lat": 27.8974, "lon": 78.0880},
        {"name": "Agra", "lat": 27.1767, "lon": 78.0081},
        {"name": "Mathura", "lat": 27.4924, "lon": 77.6737},
        {"name": "New Delhi", "lat": 28.6139, "lon": 77.2090},
        {"name": "Lucknow", "lat": 26.8467, "lon": 80.9462},
        {"name": "Jaipur", "lat": 26.9124, "lon": 75.7873},
        {"name": "Mumbai", "lat": 19.0760, "lon": 72.8777},
        {"name": "Bengaluru", "lat": 12.9716, "lon": 77.5946},
        {"name": "Kolkata", "lat": 22.5726, "lon": 88.3639},
    ]
    lats = ",".join(str(c["lat"]) for c in ref_cities)
    lons = ",".join(str(c["lon"]) for c in ref_cities)
    points = []
    try:
        w_resp = requests.get(
            FORECAST_URL,
            params={
                "latitude": lats,
                "longitude": lons,
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation,weather_code",
            },
            timeout=6,
        )
        w_resp.raise_for_status()
        w_list = w_resp.json()
        if isinstance(w_list, dict):
            w_list = [w_list]

        a_resp = requests.get(
            AQI_URL,
            params={"latitude": lats, "longitude": lons, "current": "us_aqi,pm2_5"},
            timeout=6,
        )
        a_list = a_resp.json() if a_resp.ok else []
        if isinstance(a_list, dict):
            a_list = [a_list]

        for idx, c in enumerate(ref_cities):
            wc = (w_list[idx].get("current", {}) if idx < len(w_list) else {})
            ac = (a_list[idx].get("current", {}) if idx < len(a_list) else {})
            points.append({
                "name": c["name"],
                "lat": c["lat"],
                "lon": c["lon"],
                "temp": wc.get("temperature_2m"),
                "humidity": wc.get("relative_humidity_2m"),
                "wind": wc.get("wind_speed_10m"),
                "precip": wc.get("precipitation", 0),
                "code": wc.get("weather_code", 0),
                "aqi": ac.get("us_aqi", 75),
                "pm25": ac.get("pm2_5", 22),
            })
        return jsonify({"points": points, "live": True})
    except requests.RequestException:
        fallback_aqi = [78, 92, 112, 85, 165, 98, 72, 64, 42, 108]
        for idx, c in enumerate(ref_cities):
            points.append({
                "name": c["name"],
                "lat": c["lat"],
                "lon": c["lon"],
                "temp": 18 + (idx % 5) * 2,
                "humidity": 55 + (idx % 4) * 5,
                "wind": 10 + idx,
                "precip": 0,
                "code": 1,
                "aqi": fallback_aqi[idx],
                "pm25": round(fallback_aqi[idx] * 0.35, 1),
            })
        return jsonify({"points": points, "live": False})


@app.route("/api/search")
def search_cities():
    q = request.args.get("q", "").strip()
    if len(q) < 2:
        return jsonify({"results": []})
    try:
        resp = requests.get(
            GEOCODE_URL,
            params={"name": q, "count": 6, "language": "en", "format": "json"},
            timeout=6,
        )
        resp.raise_for_status()
        data = resp.json()
        return jsonify({"results": data.get("results", [])})
    except requests.RequestException:
        return jsonify({"results": [], "error": "Geocoding service temporarily unavailable"}), 200


@app.route("/api/weather")
def get_weather():
    name = request.args.get("name", DEFAULT_CITY["name"])
    region = request.args.get("region", DEFAULT_CITY["region"])
    country = request.args.get("country", DEFAULT_CITY["country"])
    timezone = request.args.get("timezone", DEFAULT_CITY["timezone"])
    simulate = request.args.get("simulate", "").strip()

    try:
        lat = float(request.args.get("lat", DEFAULT_CITY["lat"]))
        lon = float(request.args.get("lon", DEFAULT_CITY["lon"]))
    except ValueError:
        return jsonify({"error": "Invalid coordinates"}), 400

    is_live = False
    try:
        w_resp = requests.get(
            FORECAST_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,weather_code,cloud_cover,surface_pressure,wind_speed_10m",
                "hourly": "temperature_2m,precipitation_probability,weather_code",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,uv_index_max,precipitation_sum,precipitation_probability_max,wind_speed_10m_max",
                "timezone": timezone,
                "forecast_days": 7,
            },
            timeout=8,
        )
        w_resp.raise_for_status()
        weather = w_resp.json()
        is_live = True
    except requests.RequestException:
        weather, _ = build_fallback_data()

    try:
        a_resp = requests.get(
            AQI_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "us_aqi,pm10,pm2_5",
                "timezone": timezone,
            },
            timeout=6,
        )
        a_resp.raise_for_status()
        aqi = a_resp.json().get("current", {})
    except requests.RequestException:
        _, aqi = build_fallback_data()

    if simulate:
        weather, aqi = apply_simulation_scenario(weather, aqi, simulate)
        is_live = False

    advisory = generate_advisory_report(
        weather.get("current", {}),
        weather.get("hourly", {}),
        weather.get("daily", {}),
        aqi,
    )

    return jsonify(
        {
            "city": {
                "name": name,
                "region": region,
                "country": country,
                "lat": lat,
                "lon": lon,
                "timezone": timezone,
            },
            "is_live": is_live,
            "simulated_scenario": simulate or None,
            "weather": weather,
            "aqi": aqi,
            "advisory": advisory,
        }
    )


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
