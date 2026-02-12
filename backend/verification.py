"""
Forecast verification logic — compares forecast predictions against PIREP reality.

Pure functions: no I/O, no DB access. Takes data in, returns results out.
"""
from pirep_client import is_significant_turbulence, max_turb_intensity


def compute_verification(forecast: dict, pireps: list, had_turb_airmet: bool = False) -> dict:
    """Compare a forecast snapshot against PIREPs for the same date.

    Args:
        forecast: dict with at least 'forecast_date' and 'status' keys
        pireps: list of PIREP dicts for that date
        had_turb_airmet: whether a turbulence AIRMET was active for Denver on this date

    Returns:
        dict ready for save_verification()
    """
    date = forecast["forecast_date"]
    forecast_status = forecast["status"]

    pirep_count = len(pireps)
    turb_intensities = [p["turb_intensity"] for p in pireps if p.get("turb_intensity")]
    turb_pirep_count = sum(1 for i in turb_intensities if is_significant_turbulence(i))
    max_intensity = max_turb_intensity(turb_intensities)
    had_turb = turb_pirep_count > 0

    # Determine verification result
    if pirep_count == 0:
        result = "insufficient_data"
    elif forecast_status == "danger":
        if had_turb:
            result = "correct"
        else:
            result = "over_predicted"
    elif forecast_status == "caution":
        if had_turb or had_turb_airmet:
            result = "correct"
        else:
            # Had PIREPs but no significant turbulence
            has_any_turb = any(
                i for i in turb_intensities
                if i and i.upper() not in ("NEG", "SMTH")
            )
            if has_any_turb:
                # Had light turbulence — borderline, call it correct for caution
                result = "correct"
            else:
                result = "over_predicted"
    elif forecast_status == "safe":
        if had_turb:
            result = "under_predicted"
        else:
            result = "correct"
    else:
        result = "insufficient_data"

    return {
        "verification_date": date,
        "forecast_status": forecast_status,
        "had_turb_pireps": 1 if had_turb else 0,
        "pirep_count": pirep_count,
        "turb_pirep_count": turb_pirep_count,
        "max_turb_intensity": max_intensity,
        "had_mwave_pirep": 0,
        "had_turb_airmet": 1 if had_turb_airmet else 0,
        "verification_result": result,
    }


def compute_accuracy(history: list) -> dict:
    """Compute accuracy stats from a list of verification result dicts.

    Args:
        history: list of daily_verification dicts

    Returns:
        dict with accuracy summary
    """
    total = len(history)
    by_result = {}
    for h in history:
        r = h.get("verification_result", "unknown")
        by_result[r] = by_result.get(r, 0) + 1

    correct = by_result.get("correct", 0)
    insufficient = by_result.get("insufficient_data", 0)
    over_predicted = by_result.get("over_predicted", 0)
    under_predicted = by_result.get("under_predicted", 0)

    verified = total - insufficient
    accuracy_pct = round(correct / verified * 100, 1) if verified > 0 else None

    return {
        "total_days": total,
        "verified_days": verified,
        "correct": correct,
        "over_predicted": over_predicted,
        "under_predicted": under_predicted,
        "insufficient_data": insufficient,
        "accuracy_pct": accuracy_pct,
    }
