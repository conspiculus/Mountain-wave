"""
Integration tests for the Colorado Mountain Flying Forecast API.

Tests the live API endpoints against the current response schema:
- 3 regions (front_range, central_mountains, san_juan)
- Single forecast per region (not 5-day)
- 3 altitude levels (9000, 12000, 18000)
- fcst query param (06, 12, 24)
"""
import requests
import sys


BASE_URL = "http://localhost:8000"
EXPECTED_REGIONS = ["front_range", "central_mountains", "san_juan"]
EXPECTED_ALTITUDES = [9000, 12000, 18000]
FORECAST_PERIODS = ["06", "12", "24"]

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


def test_regions():
    print("\n--- Regions endpoint ---")
    r = requests.get(f"{BASE_URL}/api/regions", timeout=10)
    run("GET /api/regions returns 200", r.status_code == 200)
    data = r.json()
    run("Response has 'regions' key", "regions" in data)

    regions = data.get("regions", [])
    run(f"Returns {len(EXPECTED_REGIONS)} regions", len(regions) == len(EXPECTED_REGIONS))

    ids = [reg["id"] for reg in regions]
    for rid in EXPECTED_REGIONS:
        run(f"Region '{rid}' present", rid in ids)

    for reg in regions:
        for field in ["id", "name", "description", "elevation_ft", "lat", "lon", "stations"]:
            run(f"Region '{reg['id']}' has '{field}'", field in reg)


def test_forecast_schema(region_id, fcst="06"):
    """Validate a single forecast response."""
    label = f"{region_id} fcst={fcst}"
    r = requests.get(f"{BASE_URL}/api/forecast/{region_id}?fcst={fcst}", timeout=30)
    run(f"GET /api/forecast/{label} returns 200", r.status_code == 200)
    data = r.json()

    run(f"{label}: region_id matches", data.get("region_id") == region_id)
    run(f"{label}: has 'forecast' key", "forecast" in data)
    run(f"{label}: has 'raw_data'", "raw_data" in data)
    run(f"{label}: has 'last_updated'", "last_updated" in data)

    fc = data.get("forecast", {})
    for field in ["date", "valid_time", "data_time", "use_time", "status",
                   "status_reason", "avg_wind_speed", "avg_wind_direction",
                   "winds", "station_winds", "mountain_wave"]:
        run(f"{label}: forecast has '{field}'", field in fc)

    run(f"{label}: status is valid", fc.get("status") in ["safe", "caution", "danger"])

    winds = fc.get("winds", [])
    run(f"{label}: has {len(EXPECTED_ALTITUDES)} altitude levels", len(winds) == len(EXPECTED_ALTITUDES))

    alts = [w["altitude_ft"] for w in winds]
    for alt in EXPECTED_ALTITUDES:
        run(f"{label}: has {alt}ft data", alt in alts)

    for w in winds:
        for field in ["altitude_ft", "wind_speed_kts", "wind_direction_deg"]:
            run(f"{label}: wind at {w.get('altitude_ft', '?')}ft has '{field}'", field in w)

    run(f"{label}: status_reason mentions 14,000ft", "14,000ft" in fc.get("status_reason", ""))

    return data


def test_all_region_forecasts():
    print("\n--- Region forecasts (6hr) ---")
    for rid in EXPECTED_REGIONS:
        test_forecast_schema(rid, "06")


def test_forecast_periods():
    print("\n--- Forecast periods (06, 12, 24) ---")
    valid_times = {}
    for fcst in FORECAST_PERIODS:
        data = test_forecast_schema("front_range", fcst)
        vt = data.get("forecast", {}).get("valid_time", "")
        valid_times[fcst] = vt

    # 06, 12, 24 should return different valid_time values
    unique = len(set(valid_times.values()))
    run(f"Three periods have distinct valid_times ({valid_times})", unique == 3)


def test_invalid_region():
    print("\n--- Invalid region ---")
    r = requests.get(f"{BASE_URL}/api/forecast/does_not_exist", timeout=10)
    run("Invalid region returns 404", r.status_code == 404)


def test_invalid_fcst():
    print("\n--- Invalid fcst parameter ---")
    r = requests.get(f"{BASE_URL}/api/forecast/front_range?fcst=99", timeout=10)
    run("Invalid fcst=99 returns 422", r.status_code == 422)


def test_thresholds():
    print("\n--- Thresholds endpoint ---")
    r = requests.get(f"{BASE_URL}/api/thresholds", timeout=10)
    run("GET /api/thresholds returns 200", r.status_code == 200)
    data = r.json()

    run("Has 'mountain_wave_criteria'", "mountain_wave_criteria" in data)
    criteria = data.get("mountain_wave_criteria", {})
    run("interpolation_altitude is 14000", criteria.get("interpolation_altitude") == 14000)
    run("wind_speed_threshold is 25", criteria.get("wind_speed_threshold") == 25)
    run("speed_tolerance is 5", criteria.get("speed_tolerance") == 5)
    run("west_heading is 270", criteria.get("west_heading") == 270)
    run("direction_caution_range is 30", criteria.get("direction_caution_range") == 30)
    run("direction_danger_range is 15", criteria.get("direction_danger_range") == 15)

    run("Has 'altitude_levels'", "altitude_levels" in data)
    run("altitude_levels matches", data.get("altitude_levels") == EXPECTED_ALTITUDES)

    run("Has 'description' with safe/caution/danger", all(
        s in data.get("description", {}) for s in ["safe", "caution", "danger"]))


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
    test_regions()
    test_all_region_forecasts()
    test_forecast_periods()
    test_invalid_region()
    test_invalid_fcst()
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
