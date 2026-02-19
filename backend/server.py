from fastapi import FastAPI, APIRouter
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import os
import logging
import math
import time
from pathlib import Path
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import asyncio
import httpx

try:
    import asyncpg
except ImportError:
    asyncpg = None

from verification_db import (
    init_db as init_verification_db,
    save_forecast_snapshot,
    save_pireps,
    get_pireps_for_date,
    get_forecast_for_date,
    save_verification,
    get_verification_history,
    get_accuracy_stats,
    save_lead_snapshots,
    get_lead_snapshots_for_date,
    save_lead_verification,
    get_lead_accuracy_stats,
    get_lead_verification_history,
)
from pirep_client import fetch_pireps
from airmet_client import fetch_turb_airmets, check_airmet_for_date
from verification import compute_verification, compute_accuracy

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Create the main app
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ── Mountain Points ──────────────────────────────────────────────────────────
MOUNTAIN_POINTS = [
    {"id": "longs",    "name": "Longs Peak",     "lat": 40.2549, "lon": -105.6155},
    {"id": "berthoud", "name": "Berthoud Pass",   "lat": 39.7983, "lon": -105.7774},
    {"id": "evans",    "name": "Mt. Evans",       "lat": 39.5883, "lon": -105.6438},
    {"id": "midpoint", "name": "Evans-Pikes Mid", "lat": 39.2146, "lon": -105.3431},
    {"id": "pikes",    "name": "Pikes Peak",      "lat": 38.8409, "lon": -105.0423},
]

# ── Mountain Wave Safety Parameters ─────────────────────────────────────────
PEAK_ALTITUDE = 14000   # feet - typical Colorado peak height
WEST_HEADING = 270      # degrees - true west

# Wind speed thresholds at 14,000ft
MW_SPEED_THRESHOLD = 25  # kts - mountain wave formation threshold
MW_SPEED_TOLERANCE = 5   # kts - tolerance for caution zone (25 +/- 5 = 20-30 kts)
MW_HIGH_WIND_THRESHOLD = 40  # kts - high winds caution regardless of direction

# Direction thresholds (degrees from west)
MW_DIR_CAUTION = 30   # within 30 deg of west = caution zone
MW_DIR_DANGER = 15    # within 15 deg of west = danger zone

# ── Pydantic Models ──────────────────────────────────────────────────────────

class PointWind(BaseModel):
    point_id: str
    name: str
    speed: int          # knots
    direction: int      # degrees
    temp: Optional[int] = None  # Celsius


class HourlyWind(BaseModel):
    time_utc: str       # ISO 8601
    time_local: str     # formatted local time string
    points: List[PointWind]
    avg_speed: int      # knots, scalar average
    avg_direction: int  # degrees, vector average
    avg_temp: Optional[int] = None
    status: str         # safe / caution / danger
    status_reason: str
    mountain_wave: str


class PeriodSummary(BaseModel):
    period: str            # "AM" or "PM"
    period_label: str      # "Morning" or "Afternoon/Evening"
    status: str            # safe / caution / danger
    status_reason: str
    mountain_wave: str
    peak_speed: int        # knots
    peak_direction: int    # degrees
    peak_time_utc: str
    peak_time_local: str
    hour_count: int


class DaySummary(BaseModel):
    date: str              # "2026-02-07"
    day_name: str          # "Friday"
    status: str            # safe / caution / danger
    status_reason: str
    mountain_wave: str
    peak_speed: int        # knots (avg across 5 points at peak hour)
    peak_direction: int    # degrees
    peak_time_utc: str
    peak_time_local: str   # "2 PM MST"
    am_period: Optional[PeriodSummary] = None
    pm_period: Optional[PeriodSummary] = None


class ForecastResponse(BaseModel):
    generated_at: str
    generated_at_local: str
    daily_forecasts: List[DaySummary]
    hourly_data: List[HourlyWind]
    points: List[dict]


# ── Pure functions ───────────────────────────────────────────────────────────

def degrees_from_west(direction: int) -> int:
    """Calculate how many degrees a wind direction is from due west (270 deg)"""
    diff = abs(direction - WEST_HEADING)
    if diff > 180:
        diff = 360 - diff
    return diff


def calculate_mountain_wave_status(speed: int, direction: int) -> tuple:
    """
    Calculate mountain wave risk based on wind speed and direction at ~14,000ft.

    Status logic (evaluated in order):
    - DANGER: >=30kts AND within 15 deg of west
    - CAUTION: 20-30kts AND within 30 deg of west
    - CAUTION: >=30kts AND within 30 deg of west but outside 15 deg
    - CAUTION: >=40kts from any direction
    - SAFE: everything else
    """
    deg_from_west = degrees_from_west(direction)

    is_westerly = deg_from_west <= MW_DIR_CAUTION       # within 30 deg
    is_very_westerly = deg_from_west <= MW_DIR_DANGER    # within 15 deg

    speed_low = MW_SPEED_THRESHOLD - MW_SPEED_TOLERANCE  # 20 kts
    speed_high = MW_SPEED_THRESHOLD + MW_SPEED_TOLERANCE # 30 kts

    mw_status = "None expected"

    if speed >= speed_high and is_very_westerly:
        status = "danger"
        reason = f"Mountain wave likely: {speed}kts from {direction} deg at 14,000ft"
        mw_status = "Strong - likely severe"
    elif speed >= speed_low and is_westerly:
        status = "caution"
        reason = f"Mountain wave possible: {speed}kts from {direction} deg at 14,000ft"
        mw_status = "Moderate - possible"
    elif speed >= MW_HIGH_WIND_THRESHOLD:
        status = "caution"
        reason = f"High winds at mountaintop level: {speed}kts from {direction} deg at 14,000ft"
        mw_status = "Unlikely - but high winds at mountaintop"
    else:
        status = "safe"
        if speed < speed_low:
            reason = f"Light winds ({speed}kts at 14,000ft)"
            mw_status = "None expected"
        else:
            reason = f"Winds from {direction} deg (not westerly), {speed}kts at 14,000ft"
            mw_status = "Unlikely - winds not westerly"

    return status, reason, mw_status


# ── Time helpers ─────────────────────────────────────────────────────────────

MOUNTAIN_TZ = ZoneInfo("America/Denver")


def _format_hour_12(dt_obj) -> str:
    """Format hour as 12-hour without leading zero, cross-platform."""
    h = dt_obj.hour % 12 or 12
    return str(h)


def utc_to_mountain(iso_str: str) -> str:
    """Convert an ISO 8601 UTC string to a formatted Mountain Time string."""
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(MOUNTAIN_TZ)
    tz_abbr = "MDT" if local.dst() else "MST"
    ampm = "AM" if local.hour < 12 else "PM"
    return f"{_format_hour_12(local)}:{local.strftime('%M')} {ampm} {tz_abbr}"


def utc_to_mountain_short(iso_str: str) -> str:
    """Shorter format for hourly table: '3 PM' style."""
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(MOUNTAIN_TZ)
    tz_abbr = "MDT" if local.dst() else "MST"
    ampm = "AM" if local.hour < 12 else "PM"
    now_local = datetime.now(MOUNTAIN_TZ)
    if local.date() == now_local.date():
        return f"{_format_hour_12(local)} {ampm}"
    return f"{local.strftime('%a')} {_format_hour_12(local)} {ampm}"


# ── Open-Meteo fetch with cache ─────────────────────────────────────────────

_cache = {"data": None, "ts": 0}
CACHE_TTL = 300  # 5 minutes


async def fetch_open_meteo() -> dict:
    """Fetch 600 hPa wind data for all mountain points. Returns raw JSON dict.
    Results are cached in memory for 5 minutes."""
    now = time.time()
    if _cache["data"] is not None and (now - _cache["ts"]) < CACHE_TTL:
        return _cache["data"]

    lats = ",".join(str(p["lat"]) for p in MOUNTAIN_POINTS)
    lons = ",".join(str(p["lon"]) for p in MOUNTAIN_POINTS)

    params = {
        "latitude": lats,
        "longitude": lons,
        "hourly": "wind_speed_600hPa,wind_direction_600hPa,temperature_600hPa",
        "wind_speed_unit": "kn",
        "forecast_days": 7,
        "timezone": "UTC",
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get("https://api.open-meteo.com/v1/forecast", params=params)
        resp.raise_for_status()
        raw = resp.json()

    _cache["data"] = raw
    _cache["ts"] = now
    _cache["is_fresh"] = True  # flag for logging
    return raw


def _is_cache_fresh() -> bool:
    """Return True if the last fetch_open_meteo call actually hit the API."""
    fresh = _cache.get("is_fresh", False)
    _cache["is_fresh"] = False
    return fresh


# ── Data processing ──────────────────────────────────────────────────────────

def process_hourly_data(raw: dict) -> List[HourlyWind]:
    """Process raw Open-Meteo response into structured hourly data."""
    # Open-Meteo returns a list when multiple lat/lon are provided
    if isinstance(raw, list):
        point_data = raw
    elif isinstance(raw, dict):
        # Single point returns a dict; multiple points return a list
        # Check if it has a top-level "hourly" key (single) or is wrapped
        if "hourly" in raw and isinstance(raw.get("latitude"), float):
            point_data = [raw]
        else:
            # Multiple points: Open-Meteo returns a list at the top level
            point_data = raw if isinstance(raw, list) else [raw]
    else:
        point_data = []

    if not point_data or len(point_data) == 0:
        return []

    # Get the time array from the first point (all points share the same times)
    times = point_data[0].get("hourly", {}).get("time", [])
    num_hours = len(times)

    hourly_results = []

    for h in range(num_hours):
        time_str = times[h]
        # Open-Meteo returns times like "2025-01-15T00:00" in UTC
        if not time_str.endswith("+00:00") and not time_str.endswith("Z"):
            time_utc = time_str + "+00:00"
        else:
            time_utc = time_str

        points = []
        speeds = []
        dirs_x = []
        dirs_y = []
        temps = []

        for i, pt_cfg in enumerate(MOUNTAIN_POINTS):
            if i >= len(point_data):
                break
            hourly = point_data[i].get("hourly", {})
            spd_arr = hourly.get("wind_speed_600hPa", [])
            dir_arr = hourly.get("wind_direction_600hPa", [])
            tmp_arr = hourly.get("temperature_600hPa", [])

            spd = int(round(spd_arr[h])) if h < len(spd_arr) and spd_arr[h] is not None else 0
            d = int(round(dir_arr[h])) if h < len(dir_arr) and dir_arr[h] is not None else 0
            tmp = int(round(tmp_arr[h])) if h < len(tmp_arr) and tmp_arr[h] is not None else None

            points.append(PointWind(
                point_id=pt_cfg["id"],
                name=pt_cfg["name"],
                speed=spd,
                direction=d,
                temp=tmp,
            ))
            speeds.append(spd)
            rad = math.radians(d)
            dirs_x.append(math.cos(rad))
            dirs_y.append(math.sin(rad))
            if tmp is not None:
                temps.append(tmp)

        # Compute averages
        n = len(speeds)
        avg_speed = int(round(sum(speeds) / n)) if n else 0
        avg_x = sum(dirs_x) / n if n else 0
        avg_y = sum(dirs_y) / n if n else 0
        avg_dir = int(round(math.degrees(math.atan2(avg_y, avg_x)))) % 360
        if avg_dir <= 0:
            avg_dir = 360
        avg_temp = int(round(sum(temps) / len(temps))) if temps else None

        status, reason, mw = calculate_mountain_wave_status(avg_speed, avg_dir)

        try:
            local_str = utc_to_mountain_short(time_utc)
        except Exception:
            local_str = time_str

        hourly_results.append(HourlyWind(
            time_utc=time_utc,
            time_local=local_str,
            points=points,
            avg_speed=avg_speed,
            avg_direction=avg_dir,
            avg_temp=avg_temp,
            status=status,
            status_reason=reason,
            mountain_wave=mw,
        ))

    return hourly_results


_STATUS_RANK = {"safe": 0, "caution": 1, "danger": 2}


def _compute_period_summary(
    candidates: List[HourlyWind], period: str, period_label: str
) -> Optional[PeriodSummary]:
    """Compute status summary for an AM or PM period from a list of hourly entries.
    Returns None if no hours in the period."""
    if not candidates:
        return None

    danger_count = sum(1 for h in candidates if h.status == "danger")
    caution_count = sum(1 for h in candidates if h.status == "caution")

    if danger_count >= 5:
        status = "danger"
        reason = f"{danger_count} hours of danger-level winds"
        mw = "Strong - likely severe"
    elif danger_count >= 1 or caution_count >= 3:
        status = "caution"
        parts = []
        if danger_count:
            parts.append(f"{danger_count} danger hr{'s' if danger_count != 1 else ''}")
        if caution_count:
            parts.append(f"{caution_count} caution hr{'s' if caution_count != 1 else ''}")
        reason = ", ".join(parts) + f" out of {len(candidates)}"
        mw = "Moderate - possible"
    else:
        status = "safe"
        reason = f"Light/non-westerly winds ({len(candidates)} hours checked)"
        mw = "None expected"

    worst = max(candidates, key=lambda h: (_STATUS_RANK.get(h.status, 0), h.avg_speed))

    return PeriodSummary(
        period=period,
        period_label=period_label,
        status=status,
        status_reason=reason,
        mountain_wave=mw,
        peak_speed=worst.avg_speed,
        peak_direction=worst.avg_direction,
        peak_time_utc=worst.time_utc,
        peak_time_local=worst.time_local,
        hour_count=len(candidates),
    )


def compute_daily_summaries(hourly: List[HourlyWind]) -> List[DaySummary]:
    """Group hourly data by local date (Mountain Time) and find peak conditions per day."""
    # Group hours by local date
    days: dict[str, List[HourlyWind]] = {}
    for h in hourly:
        dt = _parse_utc(h.time_utc).astimezone(MOUNTAIN_TZ)
        date_str = dt.strftime("%Y-%m-%d")
        if date_str not in days:
            days[date_str] = []
        days[date_str].append(h)

    today_str = datetime.now(MOUNTAIN_TZ).strftime("%Y-%m-%d")

    summaries = []
    for date_str in sorted(days.keys()):
        if date_str < today_str:
            continue
        candidates = days[date_str]

        # Split into AM (local hour 0-11) and PM (local hour 12-23)
        am_hours = []
        pm_hours = []
        for h in candidates:
            local_hour = _parse_utc(h.time_utc).astimezone(MOUNTAIN_TZ).hour
            if local_hour < 12:
                am_hours.append(h)
            else:
                pm_hours.append(h)

        am_period = _compute_period_summary(am_hours, "AM", "Morning")
        pm_period = _compute_period_summary(pm_hours, "PM", "Afternoon/Evening")

        # Day-level status from ALL hours (unchanged logic — preserves verification)
        danger_count = sum(1 for h in candidates if h.status == "danger")
        caution_count = sum(1 for h in candidates if h.status == "caution")

        if danger_count >= 5:
            day_status = "danger"
            day_reason = f"{danger_count} hours of danger-level winds"
            day_mw = "Strong - likely severe"
        elif danger_count >= 1 or caution_count >= 3:
            day_status = "caution"
            parts = []
            if danger_count:
                parts.append(f"{danger_count} danger hr{'s' if danger_count != 1 else ''}")
            if caution_count:
                parts.append(f"{caution_count} caution hr{'s' if caution_count != 1 else ''}")
            day_reason = ", ".join(parts) + f" out of {len(candidates)}"
            day_mw = "Moderate - possible"
        else:
            day_status = "safe"
            day_reason = f"Light/non-westerly winds ({len(candidates)} hours checked)"
            day_mw = "None expected"

        # Still find the peak hour for display values
        worst = max(candidates, key=lambda h: (_STATUS_RANK.get(h.status, 0), h.avg_speed))

        dt_date = datetime.strptime(date_str, "%Y-%m-%d")
        day_name = dt_date.strftime("%A")

        summaries.append(DaySummary(
            date=date_str,
            day_name=day_name,
            status=day_status,
            status_reason=day_reason,
            mountain_wave=day_mw,
            peak_speed=worst.avg_speed,
            peak_direction=worst.avg_direction,
            peak_time_utc=worst.time_utc,
            peak_time_local=worst.time_local,
            am_period=am_period,
            pm_period=pm_period,
        ))

    return summaries[:7]


def _parse_utc(iso_str: str) -> datetime:
    """Parse an ISO time string into a timezone-aware UTC datetime."""
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


# ── PostgreSQL logging ───────────────────────────────────────────────────────

_pg_pool = None

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS daily_forecast_log (
    id SERIAL PRIMARY KEY,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    forecast_date DATE NOT NULL,
    status TEXT NOT NULL,
    peak_speed REAL NOT NULL,
    peak_direction INTEGER NOT NULL,
    peak_time_utc TIMESTAMPTZ,
    mountain_wave TEXT NOT NULL
);
"""


async def init_pg():
    """Initialize PostgreSQL connection pool and create table."""
    global _pg_pool
    if asyncpg is None:
        logger.info("asyncpg not installed — database logging disabled")
        return
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        logger.info("DATABASE_URL not set — database logging disabled")
        return
    try:
        _pg_pool = await asyncpg.create_pool(db_url, min_size=1, max_size=3)
        async with _pg_pool.acquire() as conn:
            await conn.execute(CREATE_TABLE_SQL)
        logger.info("PostgreSQL pool ready, daily_forecast_log table ensured")
    except Exception as e:
        logger.warning(f"Could not connect to PostgreSQL: {e}")
        _pg_pool = None


async def close_pg():
    global _pg_pool
    if _pg_pool:
        await _pg_pool.close()
        _pg_pool = None


async def log_forecast(forecast: ForecastResponse):
    """Insert one row per forecast day into daily_forecast_log. Fire-and-forget."""
    if _pg_pool is None:
        return
    try:
        async with _pg_pool.acquire() as conn:
            for day in forecast.daily_forecasts:
                peak_utc = None
                if day.peak_time_utc:
                    try:
                        peak_utc = datetime.fromisoformat(
                            day.peak_time_utc.replace("Z", "+00:00")
                        )
                    except Exception:
                        pass
                await conn.execute("""
                    INSERT INTO daily_forecast_log (
                        forecast_date, status, peak_speed,
                        peak_direction, peak_time_utc, mountain_wave
                    ) VALUES ($1,$2,$3,$4,$5,$6)
                """,
                    datetime.strptime(day.date, "%Y-%m-%d").date(),
                    day.status, float(day.peak_speed),
                    day.peak_direction, peak_utc, day.mountain_wave,
                )
        logger.info(f"Logged {len(forecast.daily_forecasts)} daily forecasts")
    except Exception as e:
        logger.warning(f"Failed to log forecast: {e}")


# ── API Routes ───────────────────────────────────────────────────────────────

@api_router.get("/")
async def root():
    return {"message": "Colorado Mountain Flying Forecast API"}


@api_router.get("/health")
async def health():
    """Health check endpoint for Railway auto-restart."""
    status = {"status": "ok"}
    if _pg_pool:
        try:
            async with _pg_pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            status["database"] = "connected"
        except Exception:
            status["database"] = "error"
    return status


@api_router.get("/forecast")
async def get_forecast():
    """Return 7-day daily forecast + hourly detail for all 5 points."""
    raw = await fetch_open_meteo()
    is_fresh = _is_cache_fresh()

    hourly = process_hourly_data(raw)
    daily = compute_daily_summaries(hourly)

    now_local = datetime.now(MOUNTAIN_TZ)
    tz_abbr = "MDT" if now_local.dst() else "MST"
    ampm = "AM" if now_local.hour < 12 else "PM"

    response = ForecastResponse(
        generated_at=datetime.now(timezone.utc).isoformat(),
        generated_at_local=f"{_format_hour_12(now_local)}:{now_local.strftime('%M')} {ampm} {tz_abbr}",
        daily_forecasts=daily,
        hourly_data=hourly,
        points=[{"id": p["id"], "name": p["name"], "lat": p["lat"], "lon": p["lon"]}
                for p in MOUNTAIN_POINTS],
    )

    # Log to DB only on fresh API fetches
    if is_fresh:
        try:
            await log_forecast(response)
        except Exception as e:
            logger.warning(f"Forecast log error: {e}")

        # Save forecast snapshot for verification
        try:
            snapshot_time = datetime.now(timezone.utc).isoformat()
            await save_forecast_snapshot(daily, hourly, snapshot_time)
        except Exception as e:
            logger.warning(f"Forecast snapshot error: {e}")

        # Save lead-time snapshots (one per forecast_date + lead_days)
        try:
            await save_lead_snapshots(daily, hourly, snapshot_time)
        except Exception as e:
            logger.warning(f"Lead snapshot error: {e}")

    return response.model_dump()


@api_router.get("/day/{date}")
async def get_day_detail(date: str):
    """Return hourly data for a single day (YYYY-MM-DD), filtered from the full forecast."""
    raw = await fetch_open_meteo()
    hourly = process_hourly_data(raw)

    # Filter hours to the requested local date
    day_hours = []
    for h in hourly:
        dt = _parse_utc(h.time_utc).astimezone(MOUNTAIN_TZ)
        if dt.strftime("%Y-%m-%d") == date:
            day_hours.append(h)

    return {
        "date": date,
        "hours": [h.model_dump() for h in day_hours],
        "points": [{"id": p["id"], "name": p["name"], "lat": p["lat"], "lon": p["lon"]}
                    for p in MOUNTAIN_POINTS],
    }


@api_router.get("/points")
async def get_points():
    """Return the list of mountain reference points."""
    return {"points": MOUNTAIN_POINTS}


@api_router.get("/thresholds")
async def get_thresholds():
    """Get current mountain wave safety thresholds."""
    return {
        "mountain_wave_criteria": {
            "altitude": PEAK_ALTITUDE,
            "pressure_level": "600 hPa (~14,250 ft)",
            "wind_speed_threshold": MW_SPEED_THRESHOLD,
            "speed_tolerance": MW_SPEED_TOLERANCE,
            "west_heading": WEST_HEADING,
            "direction_caution_range": MW_DIR_CAUTION,
            "direction_danger_range": MW_DIR_DANGER,
        },
        "description": {
            "safe": "Green - Winds <20kts at 14,000ft OR winds not from the west",
            "caution": "Orange - Winds 20-30kts from near west (within 30 deg), OR >=40kts any direction",
            "danger": "Red - Winds >=30kts from west (within 15 deg)",
        },
        "explanation": (
            "Mountain wave turbulence forms when winds at peak height (~14,000ft / 600 hPa) "
            "exceed 25kts from the west. Data sourced from Open-Meteo forecast model at 600 hPa, "
            "updated hourly."
        ),
    }


# ── Verification API Routes ──────────────────────────────────────────────────

@api_router.post("/pireps/fetch")
async def trigger_pirep_fetch():
    """Fetch PIREPs from Aviation Weather API and save to DB."""
    pireps = await fetch_pireps()
    saved = await save_pireps(pireps)
    return {"fetched": len(pireps), "saved": saved}


@api_router.post("/verification/compute")
async def trigger_verification(date: str):
    """Compute verification for a specific date (YYYY-MM-DD)."""
    forecast = await get_forecast_for_date(date)
    if not forecast:
        return {"error": f"No forecast snapshot found for {date}"}

    pireps = await get_pireps_for_date(date)

    # Fetch AIRMET data
    try:
        airmet_records = await fetch_turb_airmets()
        had_turb_airmet = check_airmet_for_date(airmet_records, date)
    except Exception as e:
        logger.warning(f"AIRMET fetch failed, defaulting to False: {e}")
        had_turb_airmet = False

    result = compute_verification(forecast, pireps, had_turb_airmet=had_turb_airmet)
    await save_verification(result)
    return result


@api_router.get("/verification/history")
async def verification_history(days: int = 30):
    """Get verification results and accuracy stats."""
    history = await get_verification_history(days)
    stats = compute_accuracy(history)
    return {"history": history, "stats": stats}


@api_router.get("/verification/accuracy")
async def verification_accuracy():
    """Get aggregate accuracy summary."""
    return await get_accuracy_stats()


@api_router.get("/verification/lead-accuracy")
async def lead_accuracy():
    """Get accuracy breakdown by lead time (0-6 days out)."""
    stats = await get_lead_accuracy_stats()
    history = await get_lead_verification_history(days=90)
    return {"lead_stats": stats, "lead_history": history}


@api_router.post("/verification/compute-lead")
async def trigger_lead_verification(date: str):
    """Compute lead-time verification for a specific date against all saved lead snapshots."""
    snapshots = await get_lead_snapshots_for_date(date)
    if not snapshots:
        return {"error": f"No lead-time snapshots found for {date}"}

    pireps = await get_pireps_for_date(date)

    # Fetch AIRMET data
    try:
        airmet_records = await fetch_turb_airmets()
        had_turb_airmet = check_airmet_for_date(airmet_records, date)
    except Exception as e:
        logger.warning(f"AIRMET fetch failed, defaulting to False: {e}")
        had_turb_airmet = False

    results = []
    for snap in snapshots:
        result = compute_verification(snap, pireps, had_turb_airmet=had_turb_airmet)
        result["verification_date"] = date
        result["lead_days"] = snap["lead_days"]
        await save_lead_verification(result)
        results.append(result)
    return {"date": date, "results": results}


# ── Background Task ─────────────────────────────────────────────────────────

async def _verification_background_loop():
    """Background task: every 6 hours, fetch PIREPs and compute yesterday's verification."""
    while True:
        await asyncio.sleep(6 * 3600)  # 6 hours
        try:
            # Fetch PIREPs (covers last 24h from API)
            pireps = await fetch_pireps()
            await save_pireps(pireps)
            logger.info(f"Background PIREP fetch: {len(pireps)} reports")

            # Fetch AIRMET data for verification
            try:
                airmet_records = await fetch_turb_airmets()
            except Exception as e:
                logger.warning(f"Background AIRMET fetch failed: {e}")
                airmet_records = []

            # Compute verification for yesterday (complete day)
            yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
            had_turb_airmet = check_airmet_for_date(airmet_records, yesterday)

            forecast = await get_forecast_for_date(yesterday)
            if forecast:
                day_pireps = await get_pireps_for_date(yesterday)
                result = compute_verification(forecast, day_pireps, had_turb_airmet=had_turb_airmet)
                await save_verification(result)
                logger.info(f"Background verification for {yesterday}: {result['verification_result']}")
            else:
                logger.info(f"No forecast snapshot for {yesterday}, skipping verification")

            # Compute lead-time verification for yesterday
            lead_snapshots = await get_lead_snapshots_for_date(yesterday)
            if lead_snapshots:
                day_pireps = await get_pireps_for_date(yesterday)
                for snap in lead_snapshots:
                    result = compute_verification(snap, day_pireps, had_turb_airmet=had_turb_airmet)
                    result["verification_date"] = yesterday
                    result["lead_days"] = snap["lead_days"]
                    await save_lead_verification(result)
                logger.info(f"Lead-time verification for {yesterday}: {len(lead_snapshots)} lead times")
        except Exception as e:
            logger.error(f"Background verification error: {e}")


async def _daily_snapshot_loop():
    """Background task: capture a forecast snapshot at ~0000 UTC daily.

    Ensures we have a consistent daily baseline for lead-time tracking.
    """
    while True:
        # Calculate seconds until next 0000 UTC
        now = datetime.now(timezone.utc)
        next_midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        wait_seconds = (next_midnight - now).total_seconds()
        logger.info(f"Daily snapshot: next capture in {wait_seconds/3600:.1f} hours (at {next_midnight.isoformat()})")
        await asyncio.sleep(wait_seconds)

        try:
            # Force a fresh fetch by clearing cache
            _cache["data"] = None
            _cache["ts"] = 0

            raw = await fetch_open_meteo()
            hourly = process_hourly_data(raw)
            daily = compute_daily_summaries(hourly)

            snapshot_time = datetime.now(timezone.utc).isoformat()
            await save_forecast_snapshot(daily, hourly, snapshot_time)
            await save_lead_snapshots(daily, hourly, snapshot_time)
            logger.info(f"Daily 0000 UTC snapshot captured: {len(daily)} days")
        except Exception as e:
            logger.error(f"Daily snapshot error: {e}")


# ── App setup ────────────────────────────────────────────────────────────────

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=False,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await init_pg()
    await init_verification_db(_pg_pool)
    asyncio.create_task(_verification_background_loop())
    asyncio.create_task(_daily_snapshot_loop())


@app.on_event("shutdown")
async def shutdown():
    await close_pg()
