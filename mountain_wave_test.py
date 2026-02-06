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

# Add project root to path so we can import backend modules
sys.path.insert(0, os.path.dirname(__file__))

from backend.server import (
    WindData,
    calculate_mountain_wave_status,
    interpolate_wind_at_altitude,
    degrees_from_west,
    ALTITUDE_LEVELS,
    PEAK_ALTITUDE,
    MW_SPEED_THRESHOLD,
    MW_SPEED_TOLERANCE,
    MW_HIGH_WIND_THRESHOLD,
    MW_DIR_CAUTION,
    MW_DIR_DANGER,
)


def make_winds(target_speed_14k, direction):
    """Helper: create WindData list at 9000, 12000, 18000 that interpolates to
    exactly target_speed_14k at 14,000ft.  Interpolation ratio = 1/3.
    We set 12k = target - 3, 18k = target + 6 so int(12k + 1/3 * 9) = target."""
    speed_12k = max(0, target_speed_14k - 3)
    speed_18k = target_speed_14k + 6
    return [
        WindData(altitude_ft=9000,  wind_speed_kts=max(0, speed_12k - 5), wind_direction_deg=direction),
        WindData(altitude_ft=12000, wind_speed_kts=speed_12k, wind_direction_deg=direction),
        WindData(altitude_ft=18000, wind_speed_kts=speed_18k, wind_direction_deg=direction),
    ]


def check(label, winds, expected_status):
    """Run calculate_mountain_wave_status and compare result to expected status."""
    status, reason, speed_14k, dir_14k, mw_status = calculate_mountain_wave_status(winds)
    passed = status == expected_status
    mark = "PASS" if passed else "FAIL"
    print(f"  [{mark}] {label}")
    print(f"         14k: {speed_14k}kts @ {dir_14k} deg  ({degrees_from_west(dir_14k)} deg from west)")
    print(f"         status={status}  mw={mw_status}")
    if not passed:
        print(f"         EXPECTED {expected_status}, GOT {status}")
        print(f"         reason: {reason}")
    return passed


def test_danger_cases():
    """Danger: >=30kts AND within 15 deg of west"""
    print("\n--- DANGER cases (>=30kts AND within 15 deg of west) ---")
    results = []

    results.append(check(
        "35kts due west (270)",
        make_winds(35, 270), "danger"))

    results.append(check(
        "40kts at 260 deg (10 from west)",
        make_winds(40, 260), "danger"))

    results.append(check(
        "30kts at 280 deg (10 from west, threshold)",
        make_winds(30, 280), "danger"))

    return results


def test_caution_mountain_wave_possible():
    """Caution: 20-30kts AND within 30 deg of west — mountain wave possible"""
    print("\n--- CAUTION cases (20-30kts AND within 30 deg of west) ---")
    results = []

    results.append(check(
        "25kts due west (270)",
        make_winds(25, 270), "caution"))

    results.append(check(
        "22kts at 255 deg (15 from west)",
        make_winds(22, 255), "caution"))

    results.append(check(
        "28kts at 295 deg (25 from west)",
        make_winds(28, 295), "caution"))

    return results


def test_caution_fallthrough():
    """Caution fallthrough: >=30kts AND within 30 deg of west but outside 15 deg"""
    print("\n--- CAUTION fallthrough (>=30kts, 16-30 deg from west) ---")
    results = []

    results.append(check(
        "35kts at 250 deg (20 from west)",
        make_winds(35, 250), "caution"))

    results.append(check(
        "32kts at 295 deg (25 from west)",
        make_winds(32, 295), "caution"))

    # also >=40 but westerly rule takes precedence
    results.append(check(
        "45kts at 245 deg (25 from west, westerly takes precedence)",
        make_winds(45, 245), "caution"))

    return results


def test_caution_high_winds():
    """Caution: >=40kts from any direction — high winds at mountaintop level"""
    print("\n--- CAUTION high winds (>=40kts, non-westerly) ---")
    results = []

    results.append(check(
        "45kts from north (360 deg)",
        make_winds(45, 360), "caution"))

    results.append(check(
        "42kts from south (180 deg)",
        make_winds(42, 180), "caution"))

    results.append(check(
        "50kts from east (90 deg)",
        make_winds(50, 90), "caution"))

    results.append(check(
        "40kts at 230 deg (40 from west)",
        make_winds(40, 230), "caution"))

    return results


def test_safe_cases():
    """Safe: everything else"""
    print("\n--- SAFE cases ---")
    results = []

    results.append(check(
        "10kts due west (too light)",
        make_winds(10, 270), "safe"))

    results.append(check(
        "15kts due west (light)",
        make_winds(15, 270), "safe"))

    results.append(check(
        "35kts from north (not westerly, under 40)",
        make_winds(35, 360), "safe"))

    results.append(check(
        "25kts from east (not westerly)",
        make_winds(25, 90), "safe"))

    results.append(check(
        "0kts calm",
        make_winds(0, 0), "safe"))

    results.append(check(
        "19kts due west (just below caution threshold)",
        make_winds(19, 270), "safe"))

    results.append(check(
        "30kts at 310 deg (outside 30 deg zone, under 40)",
        make_winds(30, 310), "safe"))

    return results


def test_boundary_conditions():
    """Edge cases at exact thresholds"""
    print("\n--- BOUNDARY cases ---")
    results = []

    results.append(check(
        "20kts at 300 deg (exactly 30 from west, exactly 20kts)",
        make_winds(20, 300), "caution"))

    results.append(check(
        "30kts at 285 deg (exactly 15 from west, exactly 30kts)",
        make_winds(30, 285), "danger"))

    results.append(check(
        "40kts from north (exactly 40, non-westerly)",
        make_winds(40, 360), "caution"))

    results.append(check(
        "39kts from north (just below 40, non-westerly)",
        make_winds(39, 360), "safe"))

    return results


def test_interpolation():
    """Verify interpolation at 14,000ft between 12,000 and 18,000"""
    print("\n--- INTERPOLATION checks ---")
    results = []

    # make_winds(30, 270) -> 12k=27, 18k=36 -> 14k = 27 + (1/3)*9 = 30
    winds = make_winds(30, 270)
    speed, direction = interpolate_wind_at_altitude(winds, PEAK_ALTITUDE)
    passed = speed == 30
    mark = "PASS" if passed else "FAIL"
    print(f"  [{mark}] Speed interpolation: 12k=27, 18k=36 -> 14k={speed} (expected 30)")
    results.append(passed)

    # Direction interpolation with raw WindData: 12k=260, 18k=280 -> 14k ~266
    winds = [
        WindData(altitude_ft=9000,  wind_speed_kts=20, wind_direction_deg=250),
        WindData(altitude_ft=12000, wind_speed_kts=25, wind_direction_deg=260),
        WindData(altitude_ft=18000, wind_speed_kts=25, wind_direction_deg=280),
    ]
    speed, direction = interpolate_wind_at_altitude(winds, PEAK_ALTITUDE)
    expected_dir = 260 + (14000 - 12000) / (18000 - 12000) * (280 - 260)  # 266.67
    passed = abs(direction - int(expected_dir)) <= 1
    mark = "PASS" if passed else "FAIL"
    print(f"  [{mark}] Direction interpolation: 12k=260, 18k=280 -> 14k={direction} (expected ~{int(expected_dir)})")
    results.append(passed)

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


def main():
    print("Mountain Wave Status Logic — Unit Tests")
    print("=" * 60)
    print(f"Thresholds: speed={MW_SPEED_THRESHOLD}kts ±{MW_SPEED_TOLERANCE}, "
          f"high_wind={MW_HIGH_WIND_THRESHOLD}kts, "
          f"dir_caution={MW_DIR_CAUTION} deg, dir_danger={MW_DIR_DANGER} deg")

    all_results = []
    all_results.extend(test_degrees_from_west())
    all_results.extend(test_interpolation())
    all_results.extend(test_danger_cases())
    all_results.extend(test_caution_mountain_wave_possible())
    all_results.extend(test_caution_fallthrough())
    all_results.extend(test_caution_high_winds())
    all_results.extend(test_safe_cases())
    all_results.extend(test_boundary_conditions())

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
