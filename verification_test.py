"""
Unit tests for forecast verification logic and PIREP parsing.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

from backend.pirep_client import (
    parse_pirep,
    is_significant_turbulence,
    max_turb_intensity,
    TURB_INTENSITY_RANK,
    ALT_MIN,
    ALT_MAX,
)
from backend.verification import compute_verification, compute_accuracy
from backend.airmet_client import point_in_polygon, parse_gairmet, check_airmet_for_date


def check(label, actual, expected):
    passed = actual == expected
    mark = "PASS" if passed else "FAIL"
    print(f"  [{mark}] {label}")
    if not passed:
        print(f"         expected {expected!r}, got {actual!r}")
    return passed


# ── PIREP Parsing Tests ──────────────────────────────────────────────────────

def test_pirep_parsing_basic():
    """Test parsing a typical PIREP from Aviation Weather API."""
    print("\n--- PIREP PARSING: basic ---")
    results = []

    raw = {
        "receiptTime": "2026-02-07T12:00:00Z",
        "obsTime": "2026-02-07T11:45:00Z",
        "lat": 39.5,
        "lon": -105.5,
        "altI": 14000,
        "tbInt1": "MOD",
        "tbType1": "MWAVE",
        "tbFreq1": "OCNL",
        "tbBase1": "12000",
        "tbTop1": "16000",
        "acType": "C172",
        "pirepType": "PIREP",
        "rawOb": "UA /OV DEN /TM 1145 /FL140 /TP C172 /TB MOD MWAVE",
    }

    p = parse_pirep(raw, "2026-02-07T12:05:00Z")
    results.append(check("parsed not None", p is not None, True))
    results.append(check("obs_time", p["obs_time"], "2026-02-07T11:45:00Z"))
    results.append(check("altitude", p["altitude"], 14000))
    results.append(check("turb_intensity", p["turb_intensity"], "MOD"))
    results.append(check("turb_type MWAVE", p["turb_type"], "MWAVE"))
    results.append(check("turb_base", p["turb_base"], 12000))
    results.append(check("turb_top", p["turb_top"], 16000))
    results.append(check("aircraft_type", p["aircraft_type"], "C172"))
    return results


def test_pirep_altitude_filter():
    """PIREPs outside 10,000-20,000 ft should be filtered out."""
    print("\n--- PIREP PARSING: altitude filter ---")
    results = []

    low = {"altI": 5000, "obsTime": "t1", "lat": 39, "lon": -105, "rawOb": "low"}
    high = {"altI": 25000, "obsTime": "t2", "lat": 39, "lon": -105, "rawOb": "high"}
    in_range = {"altI": 14000, "obsTime": "t3", "lat": 39, "lon": -105, "rawOb": "mid"}
    no_alt = {"obsTime": "t4", "lat": 39, "lon": -105, "rawOb": "noalt"}

    results.append(check("low altitude filtered", parse_pirep(low, "now"), None))
    results.append(check("high altitude filtered", parse_pirep(high, "now"), None))
    results.append(check("in-range kept", parse_pirep(in_range, "now") is not None, True))
    results.append(check("no altitude kept", parse_pirep(no_alt, "now") is not None, True))
    return results


def test_pirep_alt_field_fallback():
    """Test that 'alt' field is used when 'altI' is not present."""
    print("\n--- PIREP PARSING: alt field fallback ---")
    results = []

    raw = {"alt": "15000", "obsTime": "t1", "lat": 39, "lon": -105, "rawOb": "fb"}
    p = parse_pirep(raw, "now")
    results.append(check("alt string parsed", p is not None, True))
    results.append(check("altitude from alt field", p["altitude"], 15000))
    return results


# ── Turbulence Intensity Tests ───────────────────────────────────────────────

def test_is_significant_turbulence():
    """Test turbulence significance classification."""
    print("\n--- TURBULENCE INTENSITY: significance ---")
    results = []

    results.append(check("NEG not significant", is_significant_turbulence("NEG"), False))
    results.append(check("SMTH not significant", is_significant_turbulence("SMTH"), False))
    results.append(check("LGT not significant", is_significant_turbulence("LGT"), False))
    results.append(check("LGT-MOD not significant", is_significant_turbulence("LGT-MOD"), False))
    results.append(check("MOD is significant", is_significant_turbulence("MOD"), True))
    results.append(check("MOD-SEV is significant", is_significant_turbulence("MOD-SEV"), True))
    results.append(check("SEV is significant", is_significant_turbulence("SEV"), True))
    results.append(check("EXTM is significant", is_significant_turbulence("EXTM"), True))
    results.append(check("None not significant", is_significant_turbulence(None), False))
    results.append(check("empty not significant", is_significant_turbulence(""), False))
    return results


def test_max_turb_intensity():
    """Test max turbulence intensity selection."""
    print("\n--- TURBULENCE INTENSITY: max selection ---")
    results = []

    results.append(check("empty list", max_turb_intensity([]), None))
    results.append(check("single MOD", max_turb_intensity(["MOD"]), "MOD"))
    results.append(check("LGT vs MOD", max_turb_intensity(["LGT", "MOD"]), "MOD"))
    results.append(check("SEV vs MOD vs LGT", max_turb_intensity(["LGT", "SEV", "MOD"]), "SEV"))
    results.append(check("with None values", max_turb_intensity([None, "LGT", None]), "LGT"))
    return results


# ── Verification Logic Tests ─────────────────────────────────────────────────

def _make_pirep(turb_intensity=None, turb_type=None):
    """Helper to create a minimal PIREP dict for testing."""
    return {
        "obs_time": "2026-02-07T12:00:00Z",
        "lat": 39.5, "lon": -105.5, "altitude": 14000,
        "turb_intensity": turb_intensity,
        "turb_type": turb_type,
        "turb_freq": None, "turb_base": None, "turb_top": None,
        "aircraft_type": "C172", "pirep_type": "PIREP",
        "raw_text": "test", "receipt_time": None, "fetched_at": "now",
    }


def test_verification_danger_correct():
    """Danger forecast + MOD+ turbulence = correct."""
    print("\n--- VERIFICATION: danger scenarios ---")
    results = []

    forecast = {"forecast_date": "2026-02-07", "status": "danger"}

    # Danger + MOD turb = correct
    pireps = [_make_pirep("MOD"), _make_pirep("LGT")]
    v = compute_verification(forecast, pireps)
    results.append(check("danger + MOD turb = correct", v["verification_result"], "correct"))
    results.append(check("turb_pirep_count = 1", v["turb_pirep_count"], 1))
    results.append(check("had_turb = 1", v["had_turb_pireps"], 1))

    # Danger + SEV turb = correct
    pireps = [_make_pirep("SEV")]
    v = compute_verification(forecast, pireps)
    results.append(check("danger + SEV turb = correct", v["verification_result"], "correct"))

    # Danger + no PIREPs = insufficient
    v = compute_verification(forecast, [])
    results.append(check("danger + no PIREPs = insufficient", v["verification_result"], "insufficient_data"))

    # Danger + only LGT = over_predicted
    pireps = [_make_pirep("LGT"), _make_pirep("NEG")]
    v = compute_verification(forecast, pireps)
    results.append(check("danger + LGT only = over_predicted", v["verification_result"], "over_predicted"))

    return results


def test_verification_caution_correct():
    """Caution forecast verification scenarios."""
    print("\n--- VERIFICATION: caution scenarios ---")
    results = []

    forecast = {"forecast_date": "2026-02-07", "status": "caution"}

    # Caution + MOD turb = correct
    pireps = [_make_pirep("MOD")]
    v = compute_verification(forecast, pireps)
    results.append(check("caution + MOD turb = correct", v["verification_result"], "correct"))

    # Caution + turb AIRMET = correct (even with only NEG PIREPs)
    pireps = [_make_pirep("NEG")]
    v = compute_verification(forecast, pireps, had_turb_airmet=True)
    results.append(check("caution + AIRMET + NEG = correct", v["verification_result"], "correct"))
    results.append(check("had_turb_airmet = 1", v["had_turb_airmet"], 1))

    # Caution + light turb = correct (borderline)
    pireps = [_make_pirep("LGT")]
    v = compute_verification(forecast, pireps)
    results.append(check("caution + LGT = correct (borderline)", v["verification_result"], "correct"))

    # Caution + NEG only, no AIRMET = over_predicted
    pireps = [_make_pirep("NEG"), _make_pirep("SMTH")]
    v = compute_verification(forecast, pireps)
    results.append(check("caution + NEG/SMTH = over_predicted", v["verification_result"], "over_predicted"))

    # Caution + no PIREPs = insufficient
    v = compute_verification(forecast, [])
    results.append(check("caution + no PIREPs = insufficient", v["verification_result"], "insufficient_data"))

    return results


def test_verification_safe():
    """Safe forecast verification scenarios."""
    print("\n--- VERIFICATION: safe scenarios ---")
    results = []

    forecast = {"forecast_date": "2026-02-07", "status": "safe"}

    # Safe + no significant turb = correct
    pireps = [_make_pirep("LGT"), _make_pirep("NEG")]
    v = compute_verification(forecast, pireps)
    results.append(check("safe + LGT/NEG = correct", v["verification_result"], "correct"))

    # Safe + MOD turb = under_predicted
    pireps = [_make_pirep("MOD")]
    v = compute_verification(forecast, pireps)
    results.append(check("safe + MOD = under_predicted", v["verification_result"], "under_predicted"))

    # Safe + no PIREPs = insufficient
    v = compute_verification(forecast, [])
    results.append(check("safe + no PIREPs = insufficient", v["verification_result"], "insufficient_data"))

    # Safe + no turb info = correct (PIREPs exist but no turb reported)
    pireps = [_make_pirep(None)]
    v = compute_verification(forecast, pireps)
    results.append(check("safe + no turb info = correct", v["verification_result"], "correct"))

    return results


def test_verification_airmet_field():
    """Test that had_turb_airmet and had_mwave_pirep fields are set correctly."""
    print("\n--- VERIFICATION: AIRMET field ---")
    results = []

    forecast = {"forecast_date": "2026-02-07", "status": "caution"}

    # With AIRMET
    pireps = [_make_pirep("LGT")]
    v = compute_verification(forecast, pireps, had_turb_airmet=True)
    results.append(check("had_turb_airmet = 1 when True", v["had_turb_airmet"], 1))
    results.append(check("had_mwave_pirep always 0", v["had_mwave_pirep"], 0))

    # Without AIRMET (default)
    v = compute_verification(forecast, pireps)
    results.append(check("had_turb_airmet = 0 by default", v["had_turb_airmet"], 0))

    return results


# ── AIRMET Client Tests ────────────────────────────────────────────────────

def test_point_in_polygon():
    """Test ray-casting point-in-polygon algorithm."""
    print("\n--- AIRMET: point in polygon ---")
    results = []

    # Simple square polygon around Denver: [lon, lat] pairs
    # Denver is at 39.7, -104.9
    square = [
        [-106.0, 38.0],  # SW
        [-103.0, 38.0],  # SE
        [-103.0, 41.0],  # NE
        [-106.0, 41.0],  # NW
        [-106.0, 38.0],  # close
    ]

    results.append(check("Denver inside square", point_in_polygon(39.7, -104.9, square), True))
    results.append(check("LA outside square", point_in_polygon(34.0, -118.0, square), False))
    results.append(check("North of square", point_in_polygon(42.0, -104.9, square), False))
    results.append(check("South of square", point_in_polygon(37.0, -104.9, square), False))

    # Triangle
    triangle = [
        [-106.0, 38.0],
        [-103.0, 38.0],
        [-104.5, 41.0],
        [-106.0, 38.0],
    ]
    results.append(check("Denver inside triangle", point_in_polygon(39.7, -104.9, triangle), True))
    results.append(check("far east outside triangle", point_in_polygon(39.0, -103.2, triangle), False))

    return results


def test_parse_gairmet():
    """Test G-AIRMET parsing and filtering."""
    print("\n--- AIRMET: parse_gairmet ---")
    results = []

    # TURB-LO covering Denver
    turb_lo_denver = {
        "properties": {
            "hazard": "TURB-LO",
            "validTimeFrom": "2026-02-07T06:00:00Z",
            "validTimeTo": "2026-02-07T12:00:00Z",
            "issueTime": "2026-02-07T05:00:00Z",
            "severity": "MOD",
        },
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [-110.0, 37.0], [-100.0, 37.0], [-100.0, 42.0],
                [-110.0, 42.0], [-110.0, 37.0],
            ]],
        },
    }

    # TURB-LO NOT covering Denver (Alaska polygon)
    turb_lo_alaska = {
        "properties": {
            "hazard": "TURB-LO",
            "validTimeFrom": "2026-02-07T06:00:00Z",
            "validTimeTo": "2026-02-07T12:00:00Z",
        },
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [-160.0, 60.0], [-150.0, 60.0], [-150.0, 65.0],
                [-160.0, 65.0], [-160.0, 60.0],
            ]],
        },
    }

    # IFR hazard (not turbulence) — should be filtered out
    ifr = {
        "properties": {"hazard": "IFR"},
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [-110.0, 37.0], [-100.0, 37.0], [-100.0, 42.0],
                [-110.0, 42.0], [-110.0, 37.0],
            ]],
        },
    }

    # TURB-HI with base at FL180 (should be included)
    turb_hi_low_base = {
        "properties": {
            "hazard": "TURB-HI",
            "base": 180,
            "validTimeFrom": "2026-02-07T06:00:00Z",
            "validTimeTo": "2026-02-07T12:00:00Z",
        },
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [-110.0, 37.0], [-100.0, 37.0], [-100.0, 42.0],
                [-110.0, 42.0], [-110.0, 37.0],
            ]],
        },
    }

    # TURB-HI with base above FL180 (should be excluded)
    turb_hi_high_base = {
        "properties": {
            "hazard": "TURB-HI",
            "base": 250,
            "validTimeFrom": "2026-02-07T06:00:00Z",
            "validTimeTo": "2026-02-07T12:00:00Z",
        },
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [-110.0, 37.0], [-100.0, 37.0], [-100.0, 42.0],
                [-110.0, 42.0], [-110.0, 37.0],
            ]],
        },
    }

    features = [turb_lo_denver, turb_lo_alaska, ifr, turb_hi_low_base, turb_hi_high_base]
    parsed = parse_gairmet(features)
    results.append(check("2 matches (TURB-LO Denver + TURB-HI low base)", len(parsed), 2))
    results.append(check("first is TURB-LO", parsed[0]["hazard"], "TURB-LO"))
    results.append(check("second is TURB-HI", parsed[1]["hazard"], "TURB-HI"))

    # Empty list
    results.append(check("empty features", len(parse_gairmet([])), 0))

    return results


def test_check_airmet_for_date():
    """Test date matching for AIRMET records."""
    print("\n--- AIRMET: check_airmet_for_date ---")
    results = []

    records = [
        {
            "hazard": "TURB-LO",
            "valid_time_from": "2026-02-07T06:00:00Z",
            "valid_time_to": "2026-02-07T12:00:00Z",
            "issue_time": "2026-02-07T05:00:00Z",
            "severity": "MOD",
        },
    ]

    results.append(check("matching date", check_airmet_for_date(records, "2026-02-07"), True))
    results.append(check("wrong date", check_airmet_for_date(records, "2026-02-08"), False))
    results.append(check("day before", check_airmet_for_date(records, "2026-02-06"), False))
    results.append(check("empty records", check_airmet_for_date([], "2026-02-07"), False))

    # AIRMET spanning midnight
    overnight = [
        {
            "hazard": "TURB-LO",
            "valid_time_from": "2026-02-07T22:00:00Z",
            "valid_time_to": "2026-02-08T04:00:00Z",
        },
    ]
    results.append(check("overnight: first date", check_airmet_for_date(overnight, "2026-02-07"), True))
    results.append(check("overnight: second date", check_airmet_for_date(overnight, "2026-02-08"), True))
    results.append(check("overnight: unrelated date", check_airmet_for_date(overnight, "2026-02-09"), False))

    return results


# ── Accuracy Stats Tests ─────────────────────────────────────────────────────

def test_compute_accuracy():
    """Test accuracy computation from history."""
    print("\n--- ACCURACY STATS ---")
    results = []

    history = [
        {"verification_result": "correct"},
        {"verification_result": "correct"},
        {"verification_result": "correct"},
        {"verification_result": "over_predicted"},
        {"verification_result": "insufficient_data"},
    ]

    stats = compute_accuracy(history)
    results.append(check("total_days = 5", stats["total_days"], 5))
    results.append(check("verified = 4", stats["verified_days"], 4))
    results.append(check("correct = 3", stats["correct"], 3))
    results.append(check("accuracy = 75%", stats["accuracy_pct"], 75.0))
    results.append(check("over_predicted = 1", stats["over_predicted"], 1))
    results.append(check("insufficient = 1", stats["insufficient_data"], 1))

    # All insufficient
    stats2 = compute_accuracy([{"verification_result": "insufficient_data"}])
    results.append(check("all insufficient -> accuracy None", stats2["accuracy_pct"], None))

    # Empty history
    stats3 = compute_accuracy([])
    results.append(check("empty history -> 0 days", stats3["total_days"], 0))
    results.append(check("empty history -> accuracy None", stats3["accuracy_pct"], None))

    return results


def main():
    print("Forecast Verification — Unit Tests")
    print("=" * 60)

    all_results = []
    all_results.extend(test_pirep_parsing_basic())
    all_results.extend(test_pirep_altitude_filter())
    all_results.extend(test_pirep_alt_field_fallback())
    all_results.extend(test_is_significant_turbulence())
    all_results.extend(test_max_turb_intensity())
    all_results.extend(test_verification_danger_correct())
    all_results.extend(test_verification_caution_correct())
    all_results.extend(test_verification_safe())
    all_results.extend(test_verification_airmet_field())
    all_results.extend(test_point_in_polygon())
    all_results.extend(test_parse_gairmet())
    all_results.extend(test_check_airmet_for_date())
    all_results.extend(test_compute_accuracy())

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
