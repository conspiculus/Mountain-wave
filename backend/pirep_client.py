"""
Aviation Weather API PIREP fetcher and parser.

Fetches PIREPs from https://aviationweather.gov/api/data/pirep
for the Colorado Front Range bounding box, filters to mountain-wave
relevant altitudes (10,000–20,000 ft), and extracts turbulence fields.
"""
import logging
from datetime import datetime, timezone

import httpx

logger = logging.getLogger(__name__)

# Station + radius approach (bbox returns 204 on this API)
PIREP_STATION = "KDEN"
PIREP_DISTANCE = 100  # nautical miles

# Altitude filter range (feet MSL) — mountain wave affects all altitudes
ALT_MIN = 5000
ALT_MAX = 45000

PIREP_API_URL = "https://aviationweather.gov/api/data/pirep"

USER_AGENT = "MountainWaveApp/1.0 (forecast-verification; contact@mountainwave.app)"

# Turbulence intensity ranking for comparison
TURB_INTENSITY_RANK = {
    "NEG": 0,    # Negative (none)
    "SMTH": 0,   # Smooth (same as NEG)
    "LGT": 1,    # Light
    "LGT-MOD": 2,
    "MOD": 3,    # Moderate
    "MOD-SEV": 4,
    "SEV": 5,    # Severe
    "SEV-EXTM": 6,
    "EXTM": 7,   # Extreme
}


def is_significant_turbulence(intensity: str | None) -> bool:
    """Return True if turbulence is MOD or higher."""
    if not intensity:
        return False
    return TURB_INTENSITY_RANK.get(intensity.upper(), 0) >= TURB_INTENSITY_RANK["MOD"]


def max_turb_intensity(intensities: list[str]) -> str | None:
    """Return the highest turbulence intensity from a list."""
    if not intensities:
        return None
    valid = [i for i in intensities if i and i.upper() in TURB_INTENSITY_RANK]
    if not valid:
        return None
    return max(valid, key=lambda x: TURB_INTENSITY_RANK.get(x.upper(), 0))


def parse_pirep(raw: dict, fetched_at: str) -> dict | None:
    """Parse a single PIREP JSON object from Aviation Weather API.

    Returns a dict ready for DB insertion, or None if it should be filtered out.
    """
    # Extract altitude — API returns fltLvl in hundreds of feet (e.g. 260 = FL260 = 26,000 ft)
    altitude = None
    if raw.get("fltLvl") is not None:
        try:
            altitude = int(raw["fltLvl"]) * 100
        except (ValueError, TypeError):
            pass
    elif raw.get("altI") is not None:
        altitude = raw["altI"]
    elif raw.get("alt"):
        try:
            altitude = int(raw["alt"])
        except (ValueError, TypeError):
            pass

    # Altitude filter: skip PIREPs outside our altitude range
    if altitude is not None and (altitude < ALT_MIN or altitude > ALT_MAX):
        return None

    # Convert obs_time from Unix timestamp to ISO string for date-based queries
    obs_time = raw.get("obsTime")
    if isinstance(obs_time, (int, float)):
        obs_time = datetime.fromtimestamp(obs_time, tz=timezone.utc).isoformat()

    # Extract turbulence fields
    turb_intensity = raw.get("tbInt1") or raw.get("tbInt")
    turb_type = raw.get("tbType1") or raw.get("tbType")
    turb_freq = raw.get("tbFreq1") or raw.get("tbFreq")
    turb_base = None
    turb_top = None

    if raw.get("tbBase1"):
        try:
            turb_base = int(raw["tbBase1"])
        except (ValueError, TypeError):
            pass
    if raw.get("tbTop1"):
        try:
            turb_top = int(raw["tbTop1"])
        except (ValueError, TypeError):
            pass

    return {
        "receipt_time": raw.get("receiptTime"),
        "obs_time": obs_time,
        "lat": raw.get("lat"),
        "lon": raw.get("lon"),
        "altitude": altitude,
        "turb_intensity": turb_intensity,
        "turb_type": turb_type,
        "turb_freq": turb_freq,
        "turb_base": turb_base,
        "turb_top": turb_top,
        "aircraft_type": raw.get("acType"),
        "pirep_type": raw.get("pirepType"),
        "raw_text": raw.get("rawOb"),
        "fetched_at": fetched_at,
    }


async def fetch_pireps() -> list[dict]:
    """Fetch PIREPs from Aviation Weather API for the Colorado Front Range.

    Returns a list of parsed PIREP dicts ready for DB insertion.
    """
    fetched_at = datetime.now(timezone.utc).isoformat()

    params = {
        "format": "json",
        "id": PIREP_STATION,
        "distance": PIREP_DISTANCE,
        "hours": 24,
    }

    headers = {
        "User-Agent": USER_AGENT,
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(PIREP_API_URL, params=params, headers=headers)
            resp.raise_for_status()
            # API returns 204 No Content when there are no PIREPs
            if resp.status_code == 204 or not resp.text.strip():
                logger.info("PIREP API returned no data (204 or empty body)")
                return []
            data = resp.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"PIREP API HTTP error: {e.response.status_code}")
        return []
    except Exception as e:
        logger.error(f"PIREP API fetch error: {e}")
        return []

    if not isinstance(data, list):
        logger.warning(f"Unexpected PIREP API response type: {type(data)}")
        return []

    pireps = []
    for raw in data:
        parsed = parse_pirep(raw, fetched_at)
        if parsed is not None:
            pireps.append(parsed)

    logger.info(f"Fetched {len(data)} PIREPs, {len(pireps)} in altitude range")
    return pireps
