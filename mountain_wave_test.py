"""
Unit tests for mountain wave status logic.

Tests the following rules (evaluated in order):
  Danger:   >=30kts AND within 15 deg of west — mountain wave likely
  Caution:  20-30kts AND within 30 deg of west — mountain wave possible
  Caution:  >=30kts AND within 30 deg of west but outside 15 deg (fallthrough)
  Caution:  >=40kts from any direction — high winds at mountaintop level
  Safe:     everything else
"""
import sys
import os
import math
from datetime import datetime, timezone, timedelta

# Add project root to path so we can import backend modules
sys.path.insert(0, os.path.dirname(__file__))

from backend.server import (
    calculate_mountain_wave_status,
    degrees_from_west,
    compute_daily_summaries,
    process_hourly_data,
    HourlyWind,
    PointWind,
    PEAK_ALTITUDE,
    MW_SPEED_THRESHOLD,
    MW_SPEED_TOLERANCE,
    MW_HIGH_WIND_THRESHOLD,
    MW_DIR_CAUTION,
    MW_DIR_DANGER,
    MOUNTAIN_TZ,
)


def check(label, speed, direction, expected_status):
    """Run calculate_mountain_wave_status and compare result to expected status."""
    status, reason, mw_status = calculate_mountain_wave_status(speed, direction)
    passed = status == expected_status
    mark = "PASS" if passed else "FAIL"
    print(f"  [{mark}] {label}")
    print(f"         {speed}kts @ {direction} deg  ({degrees_from_west(direction)} deg from west)")
    print(f"         status={status}  mw={mw_status}")
    if not passed:
        print(f"         EXPECTED {expected_status}, GOT {status}")
        print(f"         reason: {reason}")
    return passed


def test_danger_cases():
    """Danger: >=30kts AND within 15 deg of west"""
    print("\n--- DANGER cases (>=30kts AND within 15 deg of west) ---")
    results = []

    results.append(check("35kts due west (270)", 35, 270, "danger"))
    results.append(check("40kts at 260 deg (10 from west)", 40, 260, "danger"))
    results.append(check("30kts at 280 deg (10 from west, threshold)", 30, 280, "danger"))

    return results


def test_caution_mountain_wave_possible():
    """Caution: 20-30kts AND within 30 deg of west — mountain wave possible"""
    print("\n--- CAUTION cases (20-30kts AND within 30 deg of west) ---")
    results = []

    results.append(check("25kts due west (270)", 25, 270, "caution"))
    results.append(check("22kts at 255 deg (15 from west)", 22, 255, "caution"))
    results.append(check("28kts at 295 deg (25 from west)", 28, 295, "caution"))

    return results


def test_caution_fallthrough():
    """Caution fallthrough: >=30kts AND within 30 deg of west but outside 15 deg"""
    print("\n--- CAUTION fallthrough (>=30kts, 16-30 deg from west) ---")
    results = []

    results.append(check("35kts at 250 deg (20 from west)", 35, 250, "caution"))
    results.append(check("32kts at 295 deg (25 from west)", 32, 295, "caution"))
    results.append(check("45kts at 245 deg (25 from west, westerly takes precedence)", 45, 245, "caution"))

    return results


def test_caution_high_winds():
    """Caution: >=40kts from any direction — high winds at mountaintop level"""
    print("\n--- CAUTION high winds (>=40kts, non-westerly) ---")
    results = []

    results.append(check("45kts from north (360 deg)", 45, 360, "caution"))
    results.append(check("42kts from south (180 deg)", 42, 180, "caution"))
    results.append(check("50kts from east (90 deg)", 50, 90, "caution"))
    results.append(check("40kts at 230 deg (40 from west)", 40, 230, "caution"))

    return results


def test_safe_cases():
    """Safe: everything else"""
    print("\n--- SAFE cases ---")
    results = []

    results.append(check("10kts due west (too light)", 10, 270, "safe"))
    results.append(check("15kts due west (light)", 15, 270, "safe"))
    results.append(check("35kts from north (not westerly, under 40)", 35, 360, "safe"))
    results.append(check("25kts from east (not westerly)", 25, 90, "safe"))
    results.append(check("0kts calm", 0, 0, "safe"))
    results.append(check("19kts due west (just below caution threshold)", 19, 270, "safe"))
    results.append(check("30kts at 310 deg (outside 30 deg zone, under 40)", 30, 310, "safe"))

    return results


def test_boundary_conditions():
    """Edge cases at exact thresholds"""
    print("\n--- BOUNDARY cases ---")
    results = []

    results.append(check("20kts at 300 deg (exactly 30 from west, exactly 20kts)", 20, 300, "caution"))
    results.append(check("30kts at 285 deg (exactly 15 from west, exactly 30kts)", 30, 285, "danger"))
    results.append(check("40kts from north (exactly 40, non-westerly)", 40, 360, "caution"))
    results.append(check("39kts from north (just below 40, non-westerly)", 39, 360, "safe"))

    return results


def test_degrees_from_west():
    """Verify degrees_from_west helper"""
    print("\n--- DEGREES FROM WEST checks ---")
    results = []

    cases = [
        (270, 0, "due west"),
        (285, 15, "285 deg"),
        (255, 15, "255 deg"),
        (300, 30, "300 deg"),
        (240, 30, "240 deg"),
        (360, 90, "north"),
        (180, 90, "south"),
        (90, 180, "east"),
    ]
    for direction, expected, label in cases:
        result = degrees_from_west(direction)
        passed = result == expected
        mark = "PASS" if passed else "FAIL"
        print(f"  [{mark}] {label} ({direction} deg) -> {result} deg from west (expected {expected})")
        results.append(passed)

    return results


def _make_day_hourly(base_utc, hour_specs):
    """Helper: build 24 HourlyWind entries for one local day.

    base_utc  – datetime at midnight MST expressed in UTC (e.g. 7:00 UTC for MST)
    hour_specs – dict mapping local-hour index (0-23) to (speed, direction) tuples.
                 Hours not in the dict default to safe (10kts, 180 deg).
    """
    hours = []
    for i in range(24):
        t = base_utc + timedelta(hours=i)
        spd, d = hour_specs.get(i, (10, 180))
        status, reason, mw = calculate_mountain_wave_status(spd, d)
        hours.append(HourlyWind(
            time_utc=t.isoformat(),
            time_local=f"Hour {i}",
            points=[],
            avg_speed=spd,
            avg_direction=d,
            avg_temp=-10,
            status=status,
            status_reason=reason,
            mountain_wave=mw,
        ))
    return hours


def test_compute_daily_summaries():
    """Verify compute_daily_summaries uses hour-count thresholds."""
    print("\n--- COMPUTE DAILY SUMMARIES (hour-count logic) ---")
    results = []

    # Base time: midnight MST Feb 7 = 7 AM UTC Feb 7
    day1_base = datetime(2026, 2, 7, 7, 0, 0, tzinfo=timezone.utc)
    day2_base = day1_base + timedelta(days=1)
    day3_base = day1_base + timedelta(days=2)
    day4_base = day1_base + timedelta(days=3)
    day5_base = day1_base + timedelta(days=4)

    # ── Case 1: 5+ danger hours -> DANGER ──
    specs_danger = {i: (35, 270) for i in range(6)}  # hours 0-5 danger
    h1 = _make_day_hourly(day1_base, specs_danger)

    # ── Case 2: 1-4 danger hours -> CAUTION ──
    specs_few_danger = {10: (35, 270), 11: (35, 270)}  # 2 danger hours
    h2 = _make_day_hourly(day2_base, specs_few_danger)

    # ── Case 3: 0 danger, 3+ caution -> CAUTION ──
    specs_caution = {8: (25, 270), 9: (25, 265), 10: (25, 260), 11: (25, 270)}  # 4 caution hours
    h3 = _make_day_hourly(day3_base, specs_caution)

    # ── Case 4: 0 danger, <3 caution -> SAFE ──
    specs_few_caution = {14: (25, 270)}  # 1 caution hour
    h4 = _make_day_hourly(day4_base, specs_few_caution)

    # ── Case 5: All safe -> SAFE ──
    h5 = _make_day_hourly(day5_base, {})  # no overrides, all 10kts/180

    hourly = h1 + h2 + h3 + h4 + h5
    summaries = compute_daily_summaries(hourly)

    passed = len(summaries) >= 5
    mark = "PASS" if passed else "FAIL"
    print(f"  [{mark}] Got >= 5 daily summaries (got {len(summaries)})")
    results.append(passed)

    # Find each day by date string
    by_date = {s.date: s for s in summaries}

    # Day 1: 6 danger hours -> danger
    d1 = by_date.get("2026-02-07")
    passed = d1 is not None and d1.status == "danger"
    mark = "PASS" if passed else "FAIL"
    label = d1.status if d1 else "missing"
    print(f"  [{mark}] 6 danger hours -> danger (got {label})")
    results.append(passed)

    passed = d1 is not None and d1.day_name == "Saturday"
    mark = "PASS" if passed else "FAIL"
    print(f"  [{mark}] Day 1 day_name is Saturday (got {d1.day_name if d1 else 'missing'})")
    results.append(passed)

    # Day 2: 2 danger hours -> caution
    d2 = by_date.get("2026-02-08")
    passed = d2 is not None and d2.status == "caution"
    mark = "PASS" if passed else "FAIL"
    label = d2.status if d2 else "missing"
    print(f"  [{mark}] 2 danger hours -> caution (got {label})")
    results.append(passed)

    # Day 3: 0 danger, 4 caution -> caution
    d3 = by_date.get("2026-02-09")
    passed = d3 is not None and d3.status == "caution"
    mark = "PASS" if passed else "FAIL"
    label = d3.status if d3 else "missing"
    print(f"  [{mark}] 0 danger + 4 caution -> caution (got {label})")
    results.append(passed)

    # Day 4: 0 danger, 1 caution -> safe
    d4 = by_date.get("2026-02-10")
    passed = d4 is not None and d4.status == "safe"
    mark = "PASS" if passed else "FAIL"
    label = d4.status if d4 else "missing"
    print(f"  [{mark}] 0 danger + 1 caution -> safe (got {label})")
    results.append(passed)

    # Day 5: all safe -> safe
    d5 = by_date.get("2026-02-11")
    passed = d5 is not None and d5.status == "safe"
    mark = "PASS" if passed else "FAIL"
    label = d5.status if d5 else "missing"
    print(f"  [{mark}] All safe hours -> safe (got {label})")
    results.append(passed)

    # Peak hour still identified correctly: Day 2 peak should be 35kts/270
    passed = d2 is not None and d2.peak_speed == 35 and d2.peak_direction == 270
    mark = "PASS" if passed else "FAIL"
    ps = d2.peak_speed if d2 else "?"
    pd = d2.peak_direction if d2 else "?"
    print(f"  [{mark}] Day 2 peak hour: 35kts/270 (got {ps}kts/{pd})")
    results.append(passed)

    return results


def test_point_averaging():
    """Verify that process_hourly_data correctly averages point winds"""
    print("\n--- POINT AVERAGING checks ---")
    results = []

    # Build a minimal Open-Meteo-like response for 2 points, 1 hour
    raw = [
        {
            "latitude": 40.25,
            "longitude": -105.62,
            "hourly": {
                "time": ["2025-01-15T12:00"],
                "wind_speed_600hPa": [30.0],
                "wind_direction_600hPa": [270.0],
                "temperature_600hPa": [-10.0],
            }
        },
        {
            "latitude": 39.80,
            "longitude": -105.78,
            "hourly": {
                "time": ["2025-01-15T12:00"],
                "wind_speed_600hPa": [20.0],
                "wind_direction_600hPa": [270.0],
                "temperature_600hPa": [-12.0],
            }
        },
    ]

    hourly = process_hourly_data(raw)

    passed = len(hourly) == 1
    mark = "PASS" if passed else "FAIL"
    print(f"  [{mark}] Got 1 hourly entry (got {len(hourly)})")
    results.append(passed)

    if hourly:
        h = hourly[0]
        # Average of 30 and 20 = 25
        passed = h.avg_speed == 25
        mark = "PASS" if passed else "FAIL"
        print(f"  [{mark}] Avg speed = 25 (got {h.avg_speed})")
        results.append(passed)

        # Both 270 deg, so vector avg = 270
        passed = h.avg_direction == 270
        mark = "PASS" if passed else "FAIL"
        print(f"  [{mark}] Avg direction = 270 (got {h.avg_direction})")
        results.append(passed)

        # 2 points in data
        passed = len(h.points) == 2
        mark = "PASS" if passed else "FAIL"
        print(f"  [{mark}] 2 points in hourly entry (got {len(h.points)})")
        results.append(passed)

    return results


def main():
    print("Mountain Wave Status Logic — Unit Tests")
    print("=" * 60)
    print(f"Thresholds: speed={MW_SPEED_THRESHOLD}kts +/-{MW_SPEED_TOLERANCE}, "
          f"high_wind={MW_HIGH_WIND_THRESHOLD}kts, "
          f"dir_caution={MW_DIR_CAUTION} deg, dir_danger={MW_DIR_DANGER} deg")

    all_results = []
    all_results.extend(test_degrees_from_west())
    all_results.extend(test_danger_cases())
    all_results.extend(test_caution_mountain_wave_possible())
    all_results.extend(test_caution_fallthrough())
    all_results.extend(test_caution_high_winds())
    all_results.extend(test_safe_cases())
    all_results.extend(test_boundary_conditions())
    all_results.extend(test_compute_daily_summaries())
    all_results.extend(test_point_averaging())

    total = len(all_results)
    passed = sum(1 for r in all_results if r)
    failed = total - passed

    print("\n" + "=" * 60)
    print(f"RESULTS: {passed}/{total} passed, {failed} failed")

    if failed == 0:
        print("ALL TESTS PASSED")
        return 0
    else:
        print("SOME TESTS FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
