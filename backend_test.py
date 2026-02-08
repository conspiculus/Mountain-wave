"""
Integration tests for the Colorado Mountain Flying Forecast API.

Tests the Open-Meteo-based endpoints:
- GET /api/forecast — 7-day daily forecast + hourly data
- GET /api/day/{date} — hourly data for a single day
- GET /api/points — 5 mountain reference points
- GET /api/thresholds — safety thresholds
"""
import requests
import sys
from datetime import datetime


BASE_URL = "http://localhost:8000"
EXPECTED_POINTS = ["longs", "berthoud", "evans", "midpoint", "pikes"]

tests_run = 0
tests_passed = 0


def run(name, passed):
    global tests_run, tests_passed
    tests_run += 1
    if passed:
        tests_passed += 1
        print(f"  [PASS] {name}")
    else:
        print(f"  [FAIL] {name}")


def test_api_root():
    print("\n--- API root ---")
    r = requests.get(f"{BASE_URL}/api/", timeout=10)
    run("GET /api/ returns 200", r.status_code == 200)
    data = r.json()
    run("Response has message field", "message" in data)


def test_points():
    print("\n--- Points endpoint ---")
    r = requests.get(f"{BASE_URL}/api/points", timeout=10)
    run("GET /api/points returns 200", r.status_code == 200)
    data = r.json()
    run("Response has 'points' key", "points" in data)

    points = data.get("points", [])
    run(f"Returns {len(EXPECTED_POINTS)} points", len(points) == len(EXPECTED_POINTS))

    ids = [p["id"] for p in points]
    for pid in EXPECTED_POINTS:
        run(f"Point '{pid}' present", pid in ids)

    for p in points:
        for field in ["id", "name", "lat", "lon"]:
            run(f"Point '{p['id']}' has '{field}'", field in p)


def test_forecast():
    print("\n--- Forecast endpoint ---")
    r = requests.get(f"{BASE_URL}/api/forecast", timeout=30)
    run("GET /api/forecast returns 200", r.status_code == 200)
    data = r.json()

    run("Has 'generated_at'", "generated_at" in data)
    run("Has 'generated_at_local'", "generated_at_local" in data)
    run("Has 'daily_forecasts'", "daily_forecasts" in data)
    run("Has 'hourly_data'", "hourly_data" in data)
    run("Has 'points'", "points" in data)

    # daily_forecasts
    daily = data.get("daily_forecasts", [])
    run("Has 7 daily forecasts", len(daily) == 7)

    for d in daily:
        for field in ["date", "day_name", "status", "status_reason", "mountain_wave",
                       "peak_speed", "peak_direction", "peak_time_utc", "peak_time_local"]:
            run(f"Day '{d['date']}' has '{field}'", field in d)
        run(f"Day '{d['date']}' status is valid", d.get("status") in ["safe", "caution", "danger"])

    # Verify dates are in order
    if len(daily) >= 2:
        dates = [d["date"] for d in daily]
        run("Daily forecasts are in date order", dates == sorted(dates))

    # hourly_data
    hourly = data.get("hourly_data", [])
    run("Has hourly data (>0 entries)", len(hourly) > 0)

    if hourly:
        h0 = hourly[0]
        for field in ["time_utc", "time_local", "points", "avg_speed",
                       "avg_direction", "status", "status_reason", "mountain_wave"]:
            run(f"Hourly entry has '{field}'", field in h0)

        pts = h0.get("points", [])
        run(f"Hourly entry has {len(EXPECTED_POINTS)} point entries", len(pts) == len(EXPECTED_POINTS))

        if pts:
            for field in ["point_id", "name", "speed", "direction"]:
                run(f"Point wind has '{field}'", field in pts[0])

    # points metadata
    points = data.get("points", [])
    run(f"Response points has {len(EXPECTED_POINTS)} entries", len(points) == len(EXPECTED_POINTS))

    return data


def test_day_detail():
    print("\n--- Day detail endpoint ---")
    today = datetime.now().strftime("%Y-%m-%d")
    r = requests.get(f"{BASE_URL}/api/day/{today}", timeout=30)
    run(f"GET /api/day/{today} returns 200", r.status_code == 200)
    data = r.json()

    run("Has 'date' field", "date" in data)
    run("Has 'hours' field", "hours" in data)
    run("Has 'points' field", "points" in data)
    run(f"Date matches requested date", data.get("date") == today)

    hours = data.get("hours", [])
    run("Has hourly data for the day (>0 entries)", len(hours) > 0)
    run("Has <= 24 hours of data", len(hours) <= 24)

    if hours:
        h0 = hours[0]
        for field in ["time_utc", "time_local", "points", "avg_speed",
                       "avg_direction", "status", "status_reason", "mountain_wave"]:
            run(f"Hour entry has '{field}'", field in h0)

    points = data.get("points", [])
    run(f"Points has {len(EXPECTED_POINTS)} entries", len(points) == len(EXPECTED_POINTS))


def test_old_endpoints_removed():
    print("\n--- Old endpoints removed ---")
    r = requests.get(f"{BASE_URL}/api/regions", timeout=10)
    run("GET /api/regions returns 404 or 405", r.status_code in [404, 405, 422])

    r = requests.get(f"{BASE_URL}/api/forecast/front_range", timeout=10)
    run("GET /api/forecast/front_range returns 404 or 405", r.status_code in [404, 405, 422])


def test_thresholds():
    print("\n--- Thresholds endpoint ---")
    r = requests.get(f"{BASE_URL}/api/thresholds", timeout=10)
    run("GET /api/thresholds returns 200", r.status_code == 200)
    data = r.json()

    run("Has 'mountain_wave_criteria'", "mountain_wave_criteria" in data)
    criteria = data.get("mountain_wave_criteria", {})
    run("Has 'pressure_level' field", "pressure_level" in criteria)
    run("wind_speed_threshold is 25", criteria.get("wind_speed_threshold") == 25)
    run("speed_tolerance is 5", criteria.get("speed_tolerance") == 5)
    run("west_heading is 270", criteria.get("west_heading") == 270)
    run("direction_caution_range is 30", criteria.get("direction_caution_range") == 30)
    run("direction_danger_range is 15", criteria.get("direction_danger_range") == 15)

    run("Has 'description' with safe/caution/danger", all(
        s in data.get("description", {}) for s in ["safe", "caution", "danger"]))

    run("Has 'explanation'", "explanation" in data)
    run("Explanation mentions 600 hPa", "600 hPa" in data.get("explanation", ""))


def main():
    print("Colorado Mountain Flying Forecast — API Integration Tests")
    print("=" * 60)
    print(f"Target: {BASE_URL}")

    try:
        requests.get(f"{BASE_URL}/api/", timeout=5)
    except Exception as e:
        print(f"\nCannot reach server at {BASE_URL}: {e}")
        print("Start the backend first: python -m uvicorn backend.server:app --reload --port 8000")
        return 1

    test_api_root()
    test_points()
    test_forecast()
    test_day_detail()
    test_old_endpoints_removed()
    test_thresholds()

    print("\n" + "=" * 60)
    print(f"RESULTS: {tests_passed}/{tests_run} passed, {tests_run - tests_passed} failed")

    if tests_passed == tests_run:
        print("ALL TESTS PASSED")
        return 0
    else:
        print("SOME TESTS FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
