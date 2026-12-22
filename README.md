# SkyPulse Advisor — Python Weather & Safety Advisory App

A second-year college mini-project built with **Python (Flask)** that goes beyond displaying weather numbers. It analyzes live forecast and air-quality data to generate:

- **Proactive Early-Warning Alerts:** Detects drastic 6-hour temperature drops/spikes (≥ 6°C), wide day-night swings (≥ 12°C), thunderstorms, heavy rain, heatwaves, cold waves, high wind gusts, high UV, fog, and poor air quality.
- **Browser Notifications:** Sends desktop alerts for warning/critical conditions when enabled.
- **Personal Adjustment Guide:** Comfort score (0–100), what to wear, hydration targets, and commute timing advice.
- **Hazard Preparation Cards:** Specific, practical tips for **Pollution**, **Rain**, **Hot Weather/UV**, and **Cold/Wind**.
- **Built-in Demo Simulator:** One-click buttons (`Heatwave`, `Thunderstorm`, `Severe Pollution`, `Sudden Cold Drop`) so you can reliably demonstrate alerts during your college viva.

## How to Run Locally

1. Install Python 3.9+ and open this folder in a terminal.
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # macOS/Linux:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Start the Flask server:
   ```bash
   python app.py
   ```
5. Open `http://127.0.0.1:5000` in your browser.

## Project Structure

- `app.py` — Flask server, Open-Meteo REST API integration, offline fallback, and demo simulator.
- `advisory_engine.py` — Rule-based hazard detection, temperature-swing scanner, comfort score, and clothing/prep guide engine.
- `templates/index.html` — Responsive Tailwind + Chart.js dashboard with Web Notification API integration.
- `requirements.txt` — Python package list.
