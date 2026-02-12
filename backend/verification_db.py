"""
PostgreSQL schema and DB operations for forecast verification tracking.

Tables:
  forecast_snapshots       — captured each time a fresh Open-Meteo fetch occurs
  pireps                   — raw PIREP reports from Aviation Weather API
  daily_verification       — computed comparison of forecast vs PIREPs
  forecast_lead_snapshots  — one snapshot per (forecast_date, lead_days) for lead-time accuracy
  lead_time_verification   — verification results broken down by lead time
"""
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

_verification_pool = None

CREATE_FORECAST_SNAPSHOTS = """
CREATE TABLE IF NOT EXISTS forecast_snapshots (
    id SERIAL PRIMARY KEY,
    forecast_date TEXT NOT NULL,
    status TEXT NOT NULL,
    peak_speed INTEGER NOT NULL,
    peak_direction INTEGER NOT NULL,
    danger_hours INTEGER NOT NULL DEFAULT 0,
    caution_hours INTEGER NOT NULL DEFAULT 0,
    safe_hours INTEGER NOT NULL DEFAULT 0,
    mountain_wave TEXT NOT NULL,
    snapshot_time TEXT NOT NULL,
    UNIQUE(forecast_date, snapshot_time)
);
"""

CREATE_PIREPS = """
CREATE TABLE IF NOT EXISTS pireps (
    id SERIAL PRIMARY KEY,
    receipt_time TEXT,
    obs_time TEXT,
    lat REAL,
    lon REAL,
    altitude INTEGER,
    turb_intensity TEXT,
    turb_type TEXT,
    turb_freq TEXT,
    turb_base INTEGER,
    turb_top INTEGER,
    aircraft_type TEXT,
    pirep_type TEXT,
    raw_text TEXT,
    fetched_at TEXT NOT NULL,
    UNIQUE(obs_time, lat, lon, raw_text)
);
"""

CREATE_DAILY_VERIFICATION = """
CREATE TABLE IF NOT EXISTS daily_verification (
    id SERIAL PRIMARY KEY,
    verification_date TEXT NOT NULL UNIQUE,
    forecast_status TEXT NOT NULL,
    had_turb_pireps INTEGER NOT NULL DEFAULT 0,
    pirep_count INTEGER NOT NULL DEFAULT 0,
    turb_pirep_count INTEGER NOT NULL DEFAULT 0,
    max_turb_intensity TEXT,
    had_mwave_pirep INTEGER NOT NULL DEFAULT 0,
    verification_result TEXT NOT NULL
);
"""

CREATE_FORECAST_LEAD_SNAPSHOTS = """
CREATE TABLE IF NOT EXISTS forecast_lead_snapshots (
    id SERIAL PRIMARY KEY,
    forecast_date TEXT NOT NULL,
    snapshot_date TEXT NOT NULL,
    lead_days INTEGER NOT NULL,
    status TEXT NOT NULL,
    peak_speed INTEGER NOT NULL,
    peak_direction INTEGER NOT NULL,
    danger_hours INTEGER NOT NULL DEFAULT 0,
    caution_hours INTEGER NOT NULL DEFAULT 0,
    safe_hours INTEGER NOT NULL DEFAULT 0,
    mountain_wave TEXT NOT NULL,
    snapshot_time TEXT NOT NULL,
    UNIQUE(forecast_date, lead_days)
);
"""

CREATE_LEAD_TIME_VERIFICATION = """
CREATE TABLE IF NOT EXISTS lead_time_verification (
    id SERIAL PRIMARY KEY,
    verification_date TEXT NOT NULL,
    lead_days INTEGER NOT NULL,
    forecast_status TEXT NOT NULL,
    had_turb_pireps INTEGER NOT NULL DEFAULT 0,
    pirep_count INTEGER NOT NULL DEFAULT 0,
    turb_pirep_count INTEGER NOT NULL DEFAULT 0,
    max_turb_intensity TEXT,
    had_mwave_pirep INTEGER NOT NULL DEFAULT 0,
    verification_result TEXT NOT NULL,
    UNIQUE(verification_date, lead_days)
);
"""


async def init_db(pool=None):
    """Initialize verification tables using the shared asyncpg pool."""
    global _verification_pool
    if pool is None:
        logger.info("No PostgreSQL pool provided — verification DB disabled")
        return
    _verification_pool = pool
    async with _verification_pool.acquire() as conn:
        await conn.execute(CREATE_FORECAST_SNAPSHOTS)
        await conn.execute(CREATE_PIREPS)
        await conn.execute(CREATE_DAILY_VERIFICATION)
        await conn.execute(CREATE_FORECAST_LEAD_SNAPSHOTS)
        await conn.execute(CREATE_LEAD_TIME_VERIFICATION)
        # Migration: add had_turb_airmet column to verification tables
        await conn.execute(
            "ALTER TABLE daily_verification ADD COLUMN IF NOT EXISTS had_turb_airmet INTEGER NOT NULL DEFAULT 0"
        )
        await conn.execute(
            "ALTER TABLE lead_time_verification ADD COLUMN IF NOT EXISTS had_turb_airmet INTEGER NOT NULL DEFAULT 0"
        )
    logger.info("Verification tables initialized in PostgreSQL")


async def save_forecast_snapshot(daily_summaries: list, hourly_data: list, snapshot_time: str):
    """Save a snapshot of forecast data for each day."""
    if _verification_pool is None:
        logger.warning("Verification DB not available — skipping forecast snapshot")
        return

    from datetime import datetime
    from zoneinfo import ZoneInfo

    mountain_tz = ZoneInfo("America/Denver")

    # Count hours per status per day from hourly data
    day_hour_counts: dict[str, dict[str, int]] = {}
    for h in hourly_data:
        dt = datetime.fromisoformat(h.time_utc.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            from datetime import timezone
            dt = dt.replace(tzinfo=timezone.utc)
        local_date = dt.astimezone(mountain_tz).strftime("%Y-%m-%d")
        if local_date not in day_hour_counts:
            day_hour_counts[local_date] = {"danger": 0, "caution": 0, "safe": 0}
        status = h.status if hasattr(h, "status") else h.get("status", "safe")
        if status in day_hour_counts[local_date]:
            day_hour_counts[local_date][status] += 1

    async with _verification_pool.acquire() as conn:
        for day in daily_summaries:
            date = day.date if hasattr(day, "date") else day["date"]
            status = day.status if hasattr(day, "status") else day["status"]
            peak_speed = day.peak_speed if hasattr(day, "peak_speed") else day["peak_speed"]
            peak_dir = day.peak_direction if hasattr(day, "peak_direction") else day["peak_direction"]
            mw = day.mountain_wave if hasattr(day, "mountain_wave") else day["mountain_wave"]

            counts = day_hour_counts.get(date, {"danger": 0, "caution": 0, "safe": 0})

            await conn.execute(
                """INSERT INTO forecast_snapshots
                   (forecast_date, status, peak_speed, peak_direction,
                    danger_hours, caution_hours, safe_hours,
                    mountain_wave, snapshot_time)
                   VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                   ON CONFLICT (forecast_date, snapshot_time)
                   DO UPDATE SET status = $2, peak_speed = $3, peak_direction = $4,
                                 danger_hours = $5, caution_hours = $6, safe_hours = $7,
                                 mountain_wave = $8""",
                date, status, peak_speed, peak_dir,
                counts["danger"], counts["caution"], counts["safe"],
                mw, snapshot_time,
            )
    logger.info(f"Saved {len(daily_summaries)} forecast snapshots")


async def save_pireps(pireps: list):
    """Save parsed PIREPs to the database. Skips duplicates via UNIQUE constraint."""
    if _verification_pool is None:
        logger.warning("Verification DB not available — skipping PIREP save")
        return 0
    if not pireps:
        return 0
    inserted = 0
    async with _verification_pool.acquire() as conn:
        for p in pireps:
            try:
                result = await conn.execute(
                    """INSERT INTO pireps
                       (receipt_time, obs_time, lat, lon, altitude,
                        turb_intensity, turb_type, turb_freq,
                        turb_base, turb_top,
                        aircraft_type, pirep_type, raw_text, fetched_at)
                       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
                       ON CONFLICT DO NOTHING""",
                    p["receipt_time"], p["obs_time"], p["lat"], p["lon"],
                    p["altitude"], p["turb_intensity"], p["turb_type"],
                    p["turb_freq"], p["turb_base"], p["turb_top"],
                    p["aircraft_type"], p["pirep_type"], p["raw_text"],
                    p["fetched_at"],
                )
                # asyncpg returns e.g. "INSERT 0 1" or "INSERT 0 0"
                if result and result.endswith("1"):
                    inserted += 1
            except Exception as e:
                logger.debug(f"PIREP insert skipped: {e}")
    logger.info(f"Saved {inserted} new PIREPs (of {len(pireps)} total)")
    return inserted


async def get_pireps_for_date(date_str: str) -> list:
    """Get all PIREPs with obs_time on a given date (YYYY-MM-DD)."""
    if _verification_pool is None:
        logger.warning("Verification DB not available — returning empty PIREPs")
        return []
    async with _verification_pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM pireps WHERE obs_time LIKE $1 ORDER BY obs_time",
            f"{date_str}%",
        )
        return [dict(r) for r in rows]


async def get_forecast_for_date(date_str: str) -> dict | None:
    """Get the most recent forecast snapshot for a given date."""
    if _verification_pool is None:
        logger.warning("Verification DB not available — returning no forecast")
        return None
    async with _verification_pool.acquire() as conn:
        row = await conn.fetchrow(
            """SELECT * FROM forecast_snapshots
               WHERE forecast_date = $1
               ORDER BY snapshot_time DESC LIMIT 1""",
            date_str,
        )
        return dict(row) if row else None


async def save_verification(result: dict):
    """Save or update a daily verification result."""
    if _verification_pool is None:
        logger.warning("Verification DB not available — skipping verification save")
        return
    async with _verification_pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO daily_verification
               (verification_date, forecast_status,
                had_turb_pireps, pirep_count, turb_pirep_count,
                max_turb_intensity, had_mwave_pirep, had_turb_airmet, verification_result)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
               ON CONFLICT (verification_date)
               DO UPDATE SET forecast_status = $2,
                             had_turb_pireps = $3, pirep_count = $4,
                             turb_pirep_count = $5, max_turb_intensity = $6,
                             had_mwave_pirep = $7, had_turb_airmet = $8,
                             verification_result = $9""",
            result["verification_date"], result["forecast_status"],
            result["had_turb_pireps"], result["pirep_count"],
            result["turb_pirep_count"], result["max_turb_intensity"],
            result["had_mwave_pirep"], result.get("had_turb_airmet", 0),
            result["verification_result"],
        )
    logger.info(f"Saved verification for {result['verification_date']}: {result['verification_result']}")


async def get_verification_history(days: int = 30) -> list:
    """Get recent verification results."""
    if _verification_pool is None:
        logger.warning("Verification DB not available — returning empty history")
        return []
    async with _verification_pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT * FROM daily_verification
               ORDER BY verification_date DESC LIMIT $1""",
            days,
        )
        return [dict(r) for r in rows]


async def get_accuracy_stats() -> dict:
    """Compute aggregate accuracy statistics."""
    if _verification_pool is None:
        logger.warning("Verification DB not available — returning empty stats")
        return {
            "total_days": 0, "verified_days": 0, "correct": 0,
            "over_predicted": 0, "under_predicted": 0,
            "insufficient_data": 0, "accuracy_pct": None,
        }
    async with _verification_pool.acquire() as conn:
        # Total days
        row = await conn.fetchrow("SELECT COUNT(*) as total FROM daily_verification")
        total = row["total"]

        # By result
        rows = await conn.fetch(
            """SELECT verification_result, COUNT(*) as cnt
               FROM daily_verification GROUP BY verification_result"""
        )
        by_result = {r["verification_result"]: r["cnt"] for r in rows}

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


async def save_lead_snapshots(daily_summaries: list, hourly_data: list, snapshot_time: str):
    """Save a lead-time snapshot for each forecast day.

    For each day in the forecast, compute lead_days = forecast_date - today (UTC).
    Uses ON CONFLICT DO NOTHING to keep the earliest snapshot per lead time.
    """
    if _verification_pool is None:
        return

    mountain_tz = ZoneInfo("America/Denver")
    now_utc = datetime.fromisoformat(snapshot_time.replace("Z", "+00:00"))
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    today_str = now_utc.strftime("%Y-%m-%d")

    # Count hours per status per day from hourly data
    day_hour_counts: dict[str, dict[str, int]] = {}
    for h in hourly_data:
        time_utc = h.time_utc if hasattr(h, "time_utc") else h.get("time_utc", "")
        dt = datetime.fromisoformat(time_utc.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        local_date = dt.astimezone(mountain_tz).strftime("%Y-%m-%d")
        if local_date not in day_hour_counts:
            day_hour_counts[local_date] = {"danger": 0, "caution": 0, "safe": 0}
        status = h.status if hasattr(h, "status") else h.get("status", "safe")
        if status in day_hour_counts[local_date]:
            day_hour_counts[local_date][status] += 1

    async with _verification_pool.acquire() as conn:
        saved = 0
        for day in daily_summaries:
            date = day.date if hasattr(day, "date") else day["date"]
            status = day.status if hasattr(day, "status") else day["status"]
            peak_speed = day.peak_speed if hasattr(day, "peak_speed") else day["peak_speed"]
            peak_dir = day.peak_direction if hasattr(day, "peak_direction") else day["peak_direction"]
            mw = day.mountain_wave if hasattr(day, "mountain_wave") else day["mountain_wave"]

            # Compute lead days
            forecast_date = datetime.strptime(date, "%Y-%m-%d").date()
            snapshot_date = datetime.strptime(today_str, "%Y-%m-%d").date()
            lead_days = (forecast_date - snapshot_date).days
            if lead_days < 0:
                continue  # skip past dates

            counts = day_hour_counts.get(date, {"danger": 0, "caution": 0, "safe": 0})

            result = await conn.execute(
                """INSERT INTO forecast_lead_snapshots
                   (forecast_date, snapshot_date, lead_days, status, peak_speed, peak_direction,
                    danger_hours, caution_hours, safe_hours, mountain_wave, snapshot_time)
                   VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                   ON CONFLICT (forecast_date, lead_days) DO NOTHING""",
                date, today_str, lead_days, status, peak_speed, peak_dir,
                counts["danger"], counts["caution"], counts["safe"],
                mw, snapshot_time,
            )
            if result and result.endswith("1"):
                saved += 1
    if saved:
        logger.info(f"Saved {saved} lead-time snapshots (snapshot date: {today_str})")


async def get_lead_snapshots_for_date(date_str: str) -> list:
    """Get all lead-time snapshots for a given forecast date, ordered by lead_days."""
    if _verification_pool is None:
        return []
    async with _verification_pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT * FROM forecast_lead_snapshots
               WHERE forecast_date = $1
               ORDER BY lead_days""",
            date_str,
        )
        return [dict(r) for r in rows]


async def save_lead_verification(result: dict):
    """Save or update a lead-time verification result."""
    if _verification_pool is None:
        return
    async with _verification_pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO lead_time_verification
               (verification_date, lead_days, forecast_status,
                had_turb_pireps, pirep_count, turb_pirep_count,
                max_turb_intensity, had_mwave_pirep, had_turb_airmet, verification_result)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
               ON CONFLICT (verification_date, lead_days)
               DO UPDATE SET forecast_status = $3,
                             had_turb_pireps = $4, pirep_count = $5,
                             turb_pirep_count = $6, max_turb_intensity = $7,
                             had_mwave_pirep = $8, had_turb_airmet = $9,
                             verification_result = $10""",
            result["verification_date"], result["lead_days"],
            result["forecast_status"],
            result["had_turb_pireps"], result["pirep_count"],
            result["turb_pirep_count"], result["max_turb_intensity"],
            result["had_mwave_pirep"], result.get("had_turb_airmet", 0),
            result["verification_result"],
        )
    logger.info(f"Saved lead-time verification for {result['verification_date']} "
                f"(lead={result['lead_days']}d): {result['verification_result']}")


async def get_lead_accuracy_stats() -> list:
    """Get accuracy statistics broken down by lead time (0-6 days out).

    Returns a list of dicts, one per lead_days value, with counts and accuracy.
    """
    if _verification_pool is None:
        return []
    async with _verification_pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT lead_days, verification_result, COUNT(*) as cnt
               FROM lead_time_verification
               GROUP BY lead_days, verification_result
               ORDER BY lead_days"""
        )

    # Aggregate by lead_days
    by_lead: dict[int, dict[str, int]] = {}
    for r in rows:
        ld = r["lead_days"]
        vr = r["verification_result"]
        if ld not in by_lead:
            by_lead[ld] = {}
        by_lead[ld][vr] = r["cnt"]

    results = []
    for ld in sorted(by_lead.keys()):
        counts = by_lead[ld]
        total = sum(counts.values())
        correct = counts.get("correct", 0)
        insufficient = counts.get("insufficient_data", 0)
        over_pred = counts.get("over_predicted", 0)
        under_pred = counts.get("under_predicted", 0)
        verified = total - insufficient
        accuracy_pct = round(correct / verified * 100, 1) if verified > 0 else None

        results.append({
            "lead_days": ld,
            "total_days": total,
            "verified_days": verified,
            "correct": correct,
            "over_predicted": over_pred,
            "under_predicted": under_pred,
            "insufficient_data": insufficient,
            "accuracy_pct": accuracy_pct,
        })

    return results


async def get_lead_verification_history(days: int = 30) -> list:
    """Get recent lead-time verification results."""
    if _verification_pool is None:
        return []
    async with _verification_pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT * FROM lead_time_verification
               ORDER BY verification_date DESC, lead_days
               LIMIT $1""",
            days * 7,  # multiple rows per date
        )
        return [dict(r) for r in rows]
