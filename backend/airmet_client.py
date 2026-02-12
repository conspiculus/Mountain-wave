"""
Aviation Weather G-AIRMET fetcher for turbulence AIRMETs.

Fetches G-AIRMETs (graphical AIRMETs) from https://aviationweather.gov/api/data/gairmet
and checks whether a low-level turbulence AIRMET covers the Denver area.
"""
import logging
from datetime import datetime, timezone

import httpx

logger = logging.getLogger(__name__)

GAIRMET_API_URL = "https://aviationweather.gov/api/data/gairmet"
USER_AGENT = "MountainWaveApp/1.0 (forecast-verification; contact@mountainwave.app)"

# Denver coordinates for point-in-polygon check
DENVER_LAT = 39.7
DENVER_LON = -104.9


def point_in_polygon(lat: float, lon: float, coords: list[list[float]]) -> bool:
    """Ray-casting algorithm to check if a point is inside a polygon.

    Args:
        lat: latitude of the test point
        lon: longitude of the test point
        coords: list of [lon, lat] coordinate pairs forming the polygon
    """
    n = len(coords)
    inside = False
    j = n - 1
    for i in range(n):
        yi, xi = coords[i][1], coords[i][0]  # [lon, lat] -> lat, lon
        yj, xj = coords[j][1], coords[j][0]
        if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def parse_gairmet(raw: list) -> list[dict]:
    """Filter G-AIRMET records for low-level turbulence covering Denver.

    Args:
        raw: list of G-AIRMET feature dicts from the API

    Returns:
        list of matching AIRMET records with hazard, valid times, and coords
    """
    matches = []
    for feature in raw:
        props = feature.get("properties", {})
        hazard = props.get("hazard", "")

        # Accept TURB-LO (SFC-FL180) or TURB-HI with base at or below FL180
        is_turb_lo = hazard == "TURB-LO"
        is_turb_hi_low = False
        if hazard == "TURB-HI":
            base = props.get("base")
            if base is not None:
                try:
                    if int(base) <= 180:  # FL180 = 18,000 ft
                        is_turb_hi_low = True
                except (ValueError, TypeError):
                    pass

        if not (is_turb_lo or is_turb_hi_low):
            continue

        # Check polygon covers Denver
        geometry = feature.get("geometry", {})
        geo_type = geometry.get("type", "")
        coord_sets = []

        if geo_type == "Polygon":
            coord_sets = geometry.get("coordinates", [])
        elif geo_type == "MultiPolygon":
            for poly in geometry.get("coordinates", []):
                coord_sets.extend(poly)

        covers_denver = False
        for ring in coord_sets:
            if point_in_polygon(DENVER_LAT, DENVER_LON, ring):
                covers_denver = True
                break

        if not covers_denver:
            continue

        matches.append({
            "hazard": hazard,
            "valid_time_from": props.get("validTimeFrom"),
            "valid_time_to": props.get("validTimeTo"),
            "issue_time": props.get("issueTime"),
            "severity": props.get("severity"),
        })

    return matches


def check_airmet_for_date(records: list[dict], date_str: str) -> bool:
    """Check if any parsed AIRMET records were valid for the given date.

    Args:
        records: list of parsed AIRMET dicts from parse_gairmet()
        date_str: date string "YYYY-MM-DD"

    Returns:
        True if any AIRMET was valid during the given date
    """
    if not records:
        return False

    for rec in records:
        valid_from = rec.get("valid_time_from")
        valid_to = rec.get("valid_time_to")

        if not valid_from or not valid_to:
            # If we can't determine validity times, count it as a match
            # (conservative: assume it covers the date)
            return True

        try:
            dt_from = datetime.fromisoformat(valid_from.replace("Z", "+00:00"))
            dt_to = datetime.fromisoformat(valid_to.replace("Z", "+00:00"))
        except (ValueError, TypeError):
            continue

        # Check if the AIRMET validity period overlaps with the date
        # Date spans 00:00 UTC to 23:59 UTC
        date_start = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        date_end = date_start.replace(hour=23, minute=59, second=59)

        if dt_from <= date_end and dt_to >= date_start:
            return True

    return False


async def fetch_turb_airmets() -> list[dict]:
    """Fetch G-AIRMETs from Aviation Weather API, filtered for Denver turbulence.

    Returns:
        list of parsed AIRMET dicts covering Denver with turbulence
    """
    params = {
        "product": "tango",
        "format": "json",
    }
    headers = {
        "User-Agent": USER_AGENT,
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(GAIRMET_API_URL, params=params, headers=headers)
            resp.raise_for_status()
            if resp.status_code == 204 or not resp.text.strip():
                logger.info("G-AIRMET API returned no data")
                return []
            data = resp.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"G-AIRMET API HTTP error: {e.response.status_code}")
        return []
    except Exception as e:
        logger.error(f"G-AIRMET API fetch error: {e}")
        return []

    # Handle GeoJSON FeatureCollection or raw list
    if isinstance(data, dict) and "features" in data:
        features = data["features"]
    elif isinstance(data, list):
        features = data
    else:
        logger.warning(f"Unexpected G-AIRMET response type: {type(data)}")
        return []

    records = parse_gairmet(features)
    logger.info(f"G-AIRMET: {len(features)} features, {len(records)} turbulence AIRMETs covering Denver")
    return records
