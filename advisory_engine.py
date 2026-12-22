"""
SkyPulse Advisory & Early-Warning Engine
----------------------------------------
Core differentiating module for the 2nd-year college Weather App project.
Analyzes live (or fallback) hourly/daily weather + Air Quality data to produce:
  1. Proactive early warnings for drastic temperature swings & hazardous weather
  2. Personalized adjustment guides (clothing, hydration, commute, outdoor timing)
  3. Specific preparation tips for Pollution, Rain, Heat, Cold, and High Wind
"""

from datetime import datetime


def _safe_float(val, default=0.0):
    try:
        return float(val) if val is not None else default
    except (ValueError, TypeError):
        return default


def detect_drastic_temp_changes(hourly_times, hourly_temps, current_temp, window_hours=24):
    """Detect sudden temperature drops or spikes inside the next window_hours."""
    alerts = []
    if not hourly_temps or len(hourly_temps) < 4:
        return alerts

    slice_temps = [_safe_float(t, current_temp) for t in hourly_temps[:window_hours]]
    slice_times = hourly_times[:window_hours]

    max_temp = max(slice_temps)
    min_temp = min(slice_temps)
    swing = max_temp - min_temp

    # Check 6-hour rolling sharp change (sudden cold front / heat spike)
    sharp_drop_found = False
    sharp_rise_found = False
    for i in range(len(slice_temps) - 6):
        delta = slice_temps[i + 6] - slice_temps[i]
        t_start = slice_times[i][11:16] if i < len(slice_times) and len(slice_times[i]) >= 16 else f"+{i}h"
        t_end = slice_times[i + 6][11:16] if i + 6 < len(slice_times) and len(slice_times[i + 6]) >= 16 else f"+{i+6}h"

        if delta <= -6.0 and not sharp_drop_found:
            sharp_drop_found = True
            alerts.append({
                "id": "sharp_temp_drop",
                "severity": "warning",
                "category": "Temperature Swing",
                "title": f"Sudden Temperature Drop ({abs(delta):.1f}°C in 6 hrs)",
                "when": f"Between {t_start} and {t_end}",
                "message": f"Temperature drops from {slice_temps[i]:.1f}°C to {slice_temps[i+6]:.1f}°C rapidly.",
                "action": "Carry a warm jacket/layer if returning late. Close windows before evening to retain indoor warmth."
            })
        elif delta >= 6.0 and not sharp_rise_found:
            sharp_rise_found = True
            alerts.append({
                "id": "sharp_temp_rise",
                "severity": "warning",
                "category": "Temperature Swing",
                "title": f"Rapid Temperature Surge (+{delta:.1f}°C in 6 hrs)",
                "when": f"Between {t_start} and {t_end}",
                "message": f"Temperature climbs sharply from {slice_temps[i]:.1f}°C to {slice_temps[i+6]:.1f}°C.",
                "action": "Switch to light cotton clothing, carry water early, and schedule heavy outdoor tasks before midday."
            })

    if swing >= 12.0:
        alerts.append({
            "id": "large_diurnal_swing",
            "severity": "advisory",
            "category": "Temperature Swing",
            "title": f"Wide Day-to-Night Swing ({swing:.1f}°C)",
            "when": "Next 24 hours",
            "message": f"Expected high of {max_temp:.1f}°C and low of {min_temp:.1f}°C.",
            "action": "Dress in removable layers so you can stay comfortable from cool mornings through warm afternoons."
        })

    return alerts


def detect_weather_hazards(current, hourly, daily, aqi_data):
    """Scan current conditions and upcoming 48h forecast for dangerous situations."""
    alerts = []

    temp = _safe_float(current.get("temperature_2m"))
    wind = _safe_float(current.get("wind_speed_10m"))
    wmo = int(_safe_float(current.get("weather_code")))

    hourly_times = hourly.get("time", [])
    hourly_temps = hourly.get("temperature_2m", [])
    hourly_rain_prob = hourly.get("precipitation_probability", [])
    hourly_codes = hourly.get("weather_code", [])

    daily_max_list = daily.get("temperature_2m_max", [])
    daily_min_list = daily.get("temperature_2m_min", [])
    daily_uv_list = daily.get("uv_index_max", [])
    daily_wind_list = daily.get("wind_speed_10m_max", [])
    daily_rain_sum = daily.get("precipitation_sum", [])

    # 1. Drastic temperature changes
    alerts.extend(detect_drastic_temp_changes(hourly_times, hourly_temps, temp))

    # 2. Thunderstorm / Lightning risk (WMO 95, 96, 99)
    storm_idx = next((i for i, c in enumerate(hourly_codes[:24]) if int(_safe_float(c)) in (95, 96, 99)), None)
    if wmo in (95, 96, 99) or storm_idx is not None:
        when_txt = "Happening now" if wmo in (95, 96, 99) else f"Expected around {hourly_times[storm_idx][11:16]}"
        alerts.append({
            "id": "thunderstorm",
            "severity": "critical",
            "category": "Storm Hazard",
            "title": "Thunderstorm & Lightning Alert",
            "when": when_txt,
            "message": "Convective storm activity detected in the forecast window.",
            "action": "Stay indoors away from windows, unplug sensitive electronics, avoid open fields and tall trees."
        })

    # 3. Heavy Rain / Flooding risk
    today_rain = _safe_float(daily_rain_sum[0] if daily_rain_sum else 0)
    peak_rain_prob = max((_safe_float(p) for p in hourly_rain_prob[:12]), default=0)
    if today_rain >= 20.0 or peak_rain_prob >= 75.0:
        alerts.append({
            "id": "heavy_rain",
            "severity": "warning" if today_rain < 40 else "critical",
            "category": "Rain Hazard",
            "title": f"Heavy Rain Risk ({today_rain:.1f} mm expected)" if today_rain >= 20 else f"High Rain Probability ({int(peak_rain_prob)}%)",
            "when": "Next 12–24 hours",
            "message": "Wet roads, waterlogging in low-lying areas, and reduced visibility are likely.",
            "action": "Carry an umbrella/raincoat, protect bags and electronics, and avoid flooded streets or fast-flowing drains."
        })

    # 4. Heatwave / Extreme Heat
    today_max = _safe_float(daily_max_list[0] if daily_max_list else temp)
    if today_max >= 38.0:
        alerts.append({
            "id": "heatwave",
            "severity": "critical" if today_max >= 42 else "warning",
            "category": "Heat Hazard",
            "title": f"Extreme Heat Alert (High {today_max:.1f}°C)",
            "when": "Afternoon peak (12:00 – 16:00)",
            "message": "Prolonged sun exposure increases dehydration and heat-exhaustion risk.",
            "action": "Stay indoors during peak heat, drink water/ORS regularly, wear a cap and sunscreen, and never leave pets/children in parked vehicles."
        })

    # 5. Cold Wave / Fog
    today_min = _safe_float(daily_min_list[0] if daily_min_list else temp)
    if today_min <= 6.0:
        alerts.append({
            "id": "cold_wave",
            "severity": "warning" if today_min > 2 else "critical",
            "category": "Cold Hazard",
            "title": f"Cold Wave Warning (Low {today_min:.1f}°C)",
            "when": "Late night & early morning",
            "message": "Chilly conditions can cause discomfort and early-morning fog.",
            "action": "Wear thermal innerwear, gloves, and a scarf. Check fog visibility before morning travel."
        })

    if wmo in (45, 48):
        alerts.append({
            "id": "dense_fog",
            "severity": "advisory",
            "category": "Visibility Hazard",
            "title": "Fog & Low Visibility Advisory",
            "when": "Current / early hours",
            "message": "Fog is reducing outdoor and road visibility.",
            "action": "Use low-beam fog lights while driving, maintain extra braking distance, and allow extra commute time."
        })

    # 6. High Wind Alert
    max_wind = max(wind, _safe_float(daily_wind_list[0] if daily_wind_list else 0))
    if max_wind >= 35.0:
        alerts.append({
            "id": "high_wind",
            "severity": "warning" if max_wind < 55 else "critical",
            "category": "Wind Hazard",
            "title": f"Strong Wind Gusts ({max_wind:.0f} km/h)",
            "when": "Today",
            "message": "Gusty winds can blow dust, loose rooftop items, and small tree branches.",
            "action": "Secure loose balcony items, avoid parking under weak trees, and wear dust protection outdoors."
        })

    # 7. High UV Index
    uv_max = _safe_float(daily_uv_list[0] if daily_uv_list else 0)
    if uv_max >= 7.0:
        alerts.append({
            "id": "high_uv",
            "severity": "advisory",
            "category": "UV Hazard",
            "title": f"High UV Index ({uv_max:.1f})",
            "when": "10:00 – 15:00",
            "message": "Unprotected skin can burn quickly under strong sunlight.",
            "action": "Apply SPF 30+ sunscreen, wear UV sunglasses, and seek shade around midday."
        })

    # 8. Air Pollution Alert
    us_aqi = _safe_float(aqi_data.get("us_aqi")) if aqi_data else 0
    pm25 = _safe_float(aqi_data.get("pm2_5")) if aqi_data else 0
    if us_aqi >= 101 or pm25 >= 35.0:
        severity = "critical" if us_aqi >= 200 else "warning" if us_aqi >= 150 else "advisory"
        alerts.append({
            "id": "air_pollution",
            "severity": severity,
            "category": "Air Quality",
            "title": f"Poor Air Quality (US AQI {int(us_aqi)})",
            "when": "Ongoing",
            "message": f"PM2.5 level is {pm25:.1f} µg/m³, which may irritate airways.",
            "action": "Wear an N95/KN95 mask outdoors, avoid strenuous morning runs, keep windows closed, and run an air purifier if available."
        })

    # Sort alerts: critical first, then warning, then advisory
    rank = {"critical": 0, "warning": 1, "advisory": 2}
    alerts.sort(key=lambda a: rank.get(a["severity"], 3))
    return alerts


def build_adjustment_guide(current, daily, aqi_data):
    """Build actionable clothing, hydration, commute, and category-specific prep guides."""
    temp = _safe_float(current.get("temperature_2m"))
    humidity = _safe_float(current.get("relative_humidity_2m"))
    wind = _safe_float(current.get("wind_speed_10m"))
    rain_prob = _safe_float((daily.get("precipitation_probability_max") or [0])[0])
    rain_sum = _safe_float((daily.get("precipitation_sum") or [0])[0])
    uv_max = _safe_float((daily.get("uv_index_max") or [0])[0])
    us_aqi = _safe_float(aqi_data.get("us_aqi")) if aqi_data else 0

    # Clothing recommendation
    if temp >= 32:
        clothing = "Loose, light-colored breathable cotton or linen. Carry sunglasses and a wide-brim cap."
    elif temp >= 24:
        clothing = "Light t-shirt or casual shirt with breathable trousers. Bring a thin layer for AC rooms."
    elif temp >= 16:
        clothing = "Comfortable full-sleeve shirt or light jacket; ideal weather for outdoor campus activities."
    elif temp >= 10:
        clothing = "Sweater, hoodie, or light coat layered over a t-shirt—especially for morning and evening commutes."
    else:
        clothing = "Warm layered jacket, thermal innerwear, woollen cap, and closed warm footwear."

    # Hydration recommendation
    if temp >= 35:
        hydration = "High priority: 3.5–4.0 L water today plus ORS/electrolytes; avoid excessive caffeine in peak sun."
    elif temp >= 26 or humidity >= 75:
        hydration = "Target 2.5–3.5 L water. Carry a refillable bottle during classes or travel."
    else:
        hydration = "Stay steady at 2.0–2.5 L water; warm herbal tea or soup helps on chilly evenings."

    # Commute & Outdoor Timing
    if rain_prob >= 55 or rain_sum >= 5:
        commute = "Leave 15–20 minutes early, keep waterproof shoes/bag cover handy, and watch for slippery turns."
    elif us_aqi >= 150:
        commute = "Keep car windows rolled up with recirculate mode on; wear an N95 mask on two-wheelers or walks."
    elif temp >= 38:
        commute = "Plan errands before 11:00 AM or after 5:00 PM to avoid peak heat stress."
    elif wind >= 30:
        commute = "Expect crosswinds on open roads and dust; wear eye protection if riding a bike."
    else:
        commute = "Good commuting conditions overall. Keep a light backup layer if staying out past sunset."

    # Category-specific Preparation Cards
    categories = [
        {
            "key": "pollution",
            "title": "Pollution & Air Safety",
            "status": "Action Needed" if us_aqi >= 101 else "Moderate" if us_aqi >= 51 else "Safe",
            "tips": [
                "Wear a properly fitted N95/KN95 mask outdoors when AQI exceeds 100." if us_aqi >= 101 else "Air is generally safe for normal outdoor routines today.",
                "Prefer indoor workouts or wait until mid-afternoon when trapped morning smog clears." if us_aqi >= 101 else "Open windows briefly during breezy hours for natural cross-ventilation.",
                "Rinse your face and eyes after dusty commutes and drink plenty of warm water."
            ]
        },
        {
            "key": "rain",
            "title": "Rain & Wet Weather",
            "status": "Pack Rain Gear" if rain_prob >= 40 else "Low Chance",
            "tips": [
                "Carry a compact umbrella or raincoat and seal laptop/notes in a waterproof sleeve." if rain_prob >= 40 else "Low rain risk today—no heavy rain gear needed.",
                "Avoid wading through standing water where hidden potholes or live wires may exist.",
                "Wear shoes with good rubber grip to prevent slips on wet stairs and tiles."
            ]
        },
        {
            "key": "heat",
            "title": "Hot Weather & UV",
            "status": "High Heat/UV" if (temp >= 34 or uv_max >= 7) else "Comfortable",
            "tips": [
                "Use SPF 30+ sunscreen and sunglasses between 10:00 AM and 3:30 PM." if uv_max >= 6 else "Moderate UV—basic shade is helpful during midday.",
                "Include hydrating foods like cucumber, buttermilk, coconut water, and citrus fruit.",
                "Take a 5-minute shade break if you feel dizzy, fatigued, or notice heavy sweating."
            ]
        },
        {
            "key": "cold",
            "title": "Cold, Wind & Swings",
            "status": "Bundle Up" if (temp <= 14 or wind >= 25) else "Mild",
            "tips": [
                "Layer clothing (base + sweater + windbreaker) instead of relying on one heavy coat.",
                "Keep ears, neck, and hands covered during early morning or late evening travel.",
                "If temperatures drop sharply tonight, check room ventilation and stay dry indoors."
            ]
        }
    ]

    # Compute an overall Comfort Score (0–100) for quick glance
    score = 100
    if temp > 30:
        score -= (temp - 30) * 3.0
    elif temp < 18:
        score -= (18 - temp) * 2.5
    if us_aqi > 50:
        score -= (us_aqi - 50) * 0.22
    if rain_prob > 30:
        score -= (rain_prob - 30) * 0.35
    if wind > 25:
        score -= (wind - 25) * 0.6
    score = int(max(10, min(100, round(score))))

    summary = (
        "Ideal conditions — enjoy your day outdoors!" if score >= 80
        else "Mostly comfortable with minor adjustments needed." if score >= 60
        else "Moderate discomfort — follow the advisory tips before heading out." if score >= 40
        else "Unsuitable weather — limit outdoor exposure and review active alerts."
    )

    return {
        "comfort_score": score,
        "summary": summary,
        "quick_guide": [
            {"label": "What to Wear", "icon": "shirt", "text": clothing},
            {"label": "Hydration", "icon": "droplets", "text": hydration},
            {"label": "Commute & Timing", "icon": "navigation", "text": commute},
        ],
        "categories": categories,
    }


def generate_advisory_report(current, hourly, daily, aqi_data):
    """Main entry point used by Flask API routes."""
    alerts = detect_weather_hazards(current, hourly, daily, aqi_data)
    guide = build_adjustment_guide(current, daily, aqi_data)
    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "alert_count": len(alerts),
        "has_critical": any(a["severity"] == "critical" for a in alerts),
        "alerts": alerts,
        "guide": guide,
    }
