from fastapi import FastAPI, APIRouter, HTTPException, Query
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
try:
    from motor.motor_asyncio import AsyncIOMotorClient
except ImportError:
    AsyncIOMotorClient = None
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import httpx
import asyncio

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection (optional — not currently used by any endpoints)
client = None
db = None
try:
    mongo_url = os.environ.get('MONGO_URL')
    if mongo_url and AsyncIOMotorClient:
        client = AsyncIOMotorClient(mongo_url)
        db = client[os.environ.get('DB_NAME', 'mountain_wave')]
except Exception:
    pass

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Colorado Mountain Regions
COLORADO_REGIONS = {
    "front_range": {
        "name": "Front Range",
        "description": "Denver area peaks",
        "lat": 39.7392,
        "lon": -104.9903,
        "elevation_ft": 14000,
        "stations": [
            {"id": "DEN", "name": "Denver", "fb_station": "DEN"},
            {"id": "PUB", "name": "Pueblo", "fb_station": "PUB"}
        ]
    },
    "central_mountains": {
        "name": "Central Mountains",
        "description": "Leadville, Aspen, Vail",
        "lat": 39.1911,
        "lon": -106.3176,
        "elevation_ft": 14433,
        "stations": [
            {"id": "DEN", "name": "Denver", "fb_station": "DEN"},
            {"id": "GJT", "name": "Grand Junction", "fb_station": "GJT"}
        ]
    },
    "san_juan": {
        "name": "San Juan Mountains", 
        "description": "Telluride, Durango",
        "lat": 37.8714,
        "lon": -107.8111,
        "elevation_ft": 14309,
        "stations": [
            {"id": "ALS", "name": "Alamosa", "fb_station": "ALS"},
            {"id": "GJT", "name": "Grand Junction", "fb_station": "GJT"}
        ]
    }
}

# Altitude levels for winds aloft (in feet) - matches FB winds format
# Note: FB winds does NOT include 15000ft - only 9000, 12000, 18000, 24000, etc.
ALTITUDE_LEVELS = [9000, 12000, 18000]

# Mountain Wave Safety Parameters
# Mountain wave forms when wind at peak height (~14,000ft) is >25kts from the west
PEAK_ALTITUDE = 14000  # feet - typical Colorado peak height for interpolation
WEST_HEADING = 270  # degrees - true west

# Wind speed thresholds at 14,000ft
MW_SPEED_THRESHOLD = 25  # kts - mountain wave formation threshold
MW_SPEED_TOLERANCE = 5   # kts - tolerance for caution zone (25 ± 5 = 20-30 kts)
MW_HIGH_WIND_THRESHOLD = 40  # kts - high winds caution regardless of direction

# Direction thresholds (degrees from west)
MW_DIR_CAUTION = 30   # within 30° of west = caution zone
MW_DIR_DANGER = 15    # within 15° of west = danger zone


# Pydantic Models
class WindData(BaseModel):
    altitude_ft: int
    wind_speed_kts: int
    wind_direction_deg: int
    temperature_c: Optional[int] = None
    raw: Optional[str] = None  # Raw FB winds string for verification


class StationWinds(BaseModel):
    station_id: str
    station_name: str
    winds: List[WindData]
    raw_line: Optional[str] = None  # Full raw line from FB winds


class TodayForecast(BaseModel):
    date: str
    valid_time: str  # e.g. "1800Z"
    data_time: str   # e.g. "1200Z"  
    use_time: str    # e.g. "1400-2100Z"
    status: str  # "safe", "caution", "danger"
    status_reason: str
    avg_wind_speed: int  # Averaged from both stations at 14,000ft
    avg_wind_direction: int  # Averaged direction
    winds: List[WindData]  # Averaged winds for display
    station_winds: List[StationWinds]  # Individual station data
    mountain_wave: Optional[str] = None


class RegionForecast(BaseModel):
    region_id: str
    region_name: str
    region_description: str
    elevation_ft: int
    stations: List[Dict[str, str]]
    forecast: TodayForecast  # Single forecast for today
    raw_data: str  # Raw FB winds text for verification
    last_updated: str


def interpolate_wind_at_altitude(winds: List[WindData], target_altitude: int) -> tuple:
    """Interpolate wind speed and direction at a specific altitude"""
    # Sort winds by altitude
    sorted_winds = sorted(winds, key=lambda w: w.altitude_ft)
    
    # Find bracketing altitudes
    lower_wind = None
    upper_wind = None
    
    for w in sorted_winds:
        if w.altitude_ft <= target_altitude:
            lower_wind = w
        if w.altitude_ft >= target_altitude and upper_wind is None:
            upper_wind = w
    
    # If exact match found
    for w in sorted_winds:
        if w.altitude_ft == target_altitude:
            return w.wind_speed_kts, w.wind_direction_deg
    
    # If we have both bounds, interpolate
    if lower_wind and upper_wind and lower_wind.altitude_ft != upper_wind.altitude_ft:
        ratio = (target_altitude - lower_wind.altitude_ft) / (upper_wind.altitude_ft - lower_wind.altitude_ft)
        interp_speed = int(lower_wind.wind_speed_kts + ratio * (upper_wind.wind_speed_kts - lower_wind.wind_speed_kts))
        
        # Interpolate direction (handle wraparound)
        dir1 = lower_wind.wind_direction_deg
        dir2 = upper_wind.wind_direction_deg
        diff = dir2 - dir1
        if diff > 180:
            diff -= 360
        elif diff < -180:
            diff += 360
        interp_dir = int((dir1 + ratio * diff) % 360)
        
        return interp_speed, interp_dir
    
    # Fallback to nearest
    if lower_wind:
        return lower_wind.wind_speed_kts, lower_wind.wind_direction_deg
    if upper_wind:
        return upper_wind.wind_speed_kts, upper_wind.wind_direction_deg
    
    return 0, 0


def degrees_from_west(direction: int) -> int:
    """Calculate how many degrees a wind direction is from due west (270°)"""
    diff = abs(direction - WEST_HEADING)
    if diff > 180:
        diff = 360 - diff
    return diff


def calculate_mountain_wave_status(winds: List[WindData]) -> tuple:
    """
    Calculate mountain wave risk based on interpolated winds at 14,000ft.

    Status logic (evaluated in order):
    - DANGER: >=30kts AND within 15° of west — mountain wave likely
    - CAUTION: 20-30kts AND within 30° of west — mountain wave possible
    - CAUTION: >=30kts AND within 30° of west but outside 15° (fallthrough)
    - CAUTION: >=40kts from any direction — high winds at mountaintop level
    - SAFE: everything else
    """
    # Interpolate wind at 14,000ft (peak height)
    speed_14k, dir_14k = interpolate_wind_at_altitude(winds, PEAK_ALTITUDE)

    # Calculate degrees from west
    deg_from_west = degrees_from_west(dir_14k)

    # Determine if wind is from westerly direction
    is_westerly = deg_from_west <= MW_DIR_CAUTION  # Within 30° of west
    is_very_westerly = deg_from_west <= MW_DIR_DANGER  # Within 15° of west

    # Speed thresholds
    speed_low = MW_SPEED_THRESHOLD - MW_SPEED_TOLERANCE  # 20 kts
    speed_high = MW_SPEED_THRESHOLD + MW_SPEED_TOLERANCE  # 30 kts

    # Mountain wave status determination
    mw_status = "None expected"

    if speed_14k >= speed_high and is_very_westerly:
        # RED: Strong westerly winds - high mountain wave risk
        status = "danger"
        reason = f"Mountain wave likely: {speed_14k}kts from {dir_14k}° at 14,000ft"
        mw_status = "Strong - likely severe"
    elif speed_14k >= speed_low and is_westerly:
        # AMBER: Moderate westerly winds - possible mountain wave
        # Also catches >=30kts within 30° but outside 15° (fallthrough)
        status = "caution"
        reason = f"Mountain wave possible: {speed_14k}kts from {dir_14k}° at 14,000ft"
        mw_status = "Moderate - possible"
    elif speed_14k >= MW_HIGH_WIND_THRESHOLD:
        # AMBER: Very high winds from any direction at mountaintop level
        status = "caution"
        reason = f"High winds at mountaintop level: {speed_14k}kts from {dir_14k}° at 14,000ft"
        mw_status = "Unlikely - but high winds at mountaintop"
    else:
        # GREEN: Low/moderate winds, not westerly
        status = "safe"
        if speed_14k < speed_low:
            reason = f"Light winds ({speed_14k}kts at 14,000ft)"
            mw_status = "None expected"
        else:
            reason = f"Winds from {dir_14k}° (not westerly), {speed_14k}kts at 14,000ft"
            mw_status = "Unlikely - winds not westerly"

    return status, reason, speed_14k, dir_14k, mw_status


def calculate_safety_status(winds: List[WindData], max_gust: Optional[int] = None) -> tuple:
    """Calculate safety status based on mountain wave criteria"""
    status, reason, speed_14k, dir_14k, mw_status = calculate_mountain_wave_status(winds)
    return status, reason, mw_status


async def fetch_winds_aloft(stations: List[str], fcst: str = "06") -> Dict[str, Any]:
    """Fetch winds aloft forecast from Aviation Weather Center"""
    result = {
        "raw_text": "",
        "data_time": "",
        "valid_time": "",
        "use_time": "",
        "stations": {}
    }
    
    async with httpx.AsyncClient(timeout=30.0) as http_client:
        try:
            url = "https://aviationweather.gov/api/data/windtemp"
            headers = {"User-Agent": "ColoradoMountainForecast/1.0"}
            params = {
                "region": "all",
                "level": "low",
                "fcst": fcst
            }
            
            response = await http_client.get(url, params=params, headers=headers)
            if response.status_code == 200:
                raw_text = response.text
                result["raw_text"] = raw_text
                
                # Parse header info
                for line in raw_text.split('\n'):
                    if 'DATA BASED ON' in line:
                        # Extract data time: "DATA BASED ON 041200Z"
                        parts = line.split()
                        for p in parts:
                            if p.endswith('Z') and len(p) == 7:
                                result["data_time"] = p
                    if 'VALID' in line:
                        # Extract valid time: "VALID 041800Z   FOR USE 1400-2100Z"
                        parts = line.split()
                        for i, p in enumerate(parts):
                            if p == 'VALID' and i+1 < len(parts):
                                result["valid_time"] = parts[i+1]
                            if p == 'USE' and i+1 < len(parts):
                                result["use_time"] = parts[i+1]
                
                # Parse station data
                result["stations"] = parse_winds_aloft_text(raw_text, stations)
                logger.info(f"Fetched {fcst}hr winds aloft: {list(result['stations'].keys())}")
            else:
                logger.warning(f"Winds aloft API returned status {response.status_code}")
                    
        except Exception as e:
            logger.warning(f"Aviation Weather API error: {e}")
    
    return result


def parse_winds_aloft_text(raw_text: str, target_stations: List[str]) -> Dict[str, Dict]:
    """
    Parse FB Winds text format.
    
    FB winds format: Station data may skip lower altitudes for high-elevation stations.
    The altitudes in order are: 3000, 6000, 9000, 12000, 18000, 24000, 30000, 34000, 39000
    
    For DEN (5430ft elevation): skips 3000, starts at 6000
    For stations above 3000ft: may skip 3000
    
    We need to figure out which altitude each data column represents.
    """
    parsed_data = {}
    
    lines = raw_text.strip().split('\n')
    
    # All possible altitudes in FB winds (in order)
    ALL_ALTITUDES = [3000, 6000, 9000, 12000, 18000, 24000, 30000, 34000, 39000]
    
    # Station elevations (approximate) to determine which altitudes to skip
    STATION_ELEVATIONS = {
        'DEN': 5430,  # Denver - skip 3000
        'PUB': 4720,  # Pueblo - skip 3000
        'GJT': 4858,  # Grand Junction - skip 3000
        'ALS': 7539,  # Alamosa - skip 3000, 6000
        'COS': 6184,  # Colorado Springs - skip 3000, 6000
    }
    
    for line in lines:
        original_line = line.strip()
        
        # Skip header lines
        if not original_line:
            continue
        if original_line.startswith(('FT', '000', 'FB', 'DATA', 'VALID', 'TEMPS')):
            continue
        
        parts = original_line.split()
        if len(parts) < 2:
            continue
        
        station_id = parts[0]
        
        if station_id not in target_stations:
            continue
        
        wind_values = parts[1:]  # All the wind data values
        
        # Determine starting altitude based on station elevation
        station_elev = STATION_ELEVATIONS.get(station_id, 0)
        
        # Skip altitudes below station elevation + buffer
        skip_count = 0
        for alt in ALL_ALTITUDES:
            if alt < station_elev + 1500:  # Need ~1500ft AGL minimum
                skip_count += 1
            else:
                break
        
        # Map wind values to altitudes
        available_altitudes = ALL_ALTITUDES[skip_count:]
        
        winds = {}
        raw_winds = {}
        
        for idx, wind_str in enumerate(wind_values):
            if idx >= len(available_altitudes):
                break
            
            altitude = available_altitudes[idx]
            raw_winds[altitude] = wind_str
            
            # Only process altitudes we care about
            if altitude not in ALTITUDE_LEVELS:
                continue
            
            wind_info = decode_wind_temp(wind_str, altitude)
            if wind_info:
                winds[altitude] = wind_info
        
        if winds:
            parsed_data[station_id] = {
                "winds": winds,
                "raw_line": original_line,
                "raw_winds": raw_winds
            }
            
    return parsed_data


def decode_wind_temp(wind_str: str, altitude: int) -> Optional[Dict]:
    """
    Decode a single wind/temp string from FB winds format.
    
    Format: DDSS or DDSSTT or DDSS+TT or DDSS-TT
    - DD = direction in tens of degrees (00-36)
    - SS = speed in knots
    - TT = temperature (+ or - prefix, or negative assumed above 24000)
    
    Special cases:
    - 9900 = Light and variable
    - Speeds >99kts: DD shows direction+50, SS shows speed-100
      e.g., 7545 = (75-50)*10 = 250°, speed = 45+100 = 145kts
    
    Examples from real data:
    - 3418-04 = 340° at 18kts, -4°C
    - 3629-08 = 360° at 29kts, -8°C  
    - 0158-28 = 010° at 58kts, -28°C (NOT >99kts because 01 < 51)
    - 017943 = 010° at 79kts, -43°C (high altitude format)
    """
    if not wind_str or wind_str == '':
        return None
        
    try:
        # Handle light/variable winds
        if wind_str.startswith('9900'):
            temp = None
            if len(wind_str) > 4:
                temp_str = wind_str[4:]
                if temp_str.startswith('+'):
                    temp = int(temp_str[1:])
                elif temp_str.startswith('-'):
                    temp = -int(temp_str[1:])
            return {"direction": 0, "speed": 0, "temp": temp, "variable": True, "raw": wind_str}
        
        if len(wind_str) < 4:
            return None
            
        dir_code = int(wind_str[0:2])
        speed_code = int(wind_str[2:4])
        
        # Check if speed > 99 knots (direction code >= 51)
        if dir_code >= 51:
            direction = (dir_code - 50) * 10
            speed = speed_code + 100
        else:
            direction = dir_code * 10
            speed = speed_code
            
        # Handle 360 vs 0 (360 = north, 0 = calm/variable)
        if direction == 0 and speed > 0:
            direction = 360
            
        # Parse temperature
        temp = None
        if len(wind_str) > 4:
            temp_str = wind_str[4:]
            if temp_str.startswith('+'):
                temp = int(temp_str[1:])
            elif temp_str.startswith('-'):
                temp = -int(temp_str[1:])
            elif len(temp_str) >= 2:
                # High altitude format: last 2 digits are temp (always negative above 24000)
                temp = -int(temp_str[:2])
                
        return {"direction": direction, "speed": speed, "temp": temp, "variable": False, "raw": wind_str}
        
    except (ValueError, IndexError) as e:
        logger.debug(f"Could not decode wind string '{wind_str}': {e}")
        return None


async def fetch_gfs_forecast(lat: float, lon: float) -> Dict[str, Any]:
    """Fetch GFS model forecast data from NCEP"""
    forecast_data = {}
    
    async with httpx.AsyncClient(timeout=30.0) as http_client:
        try:
            # NOAA National Digital Forecast Database API
            url = f"https://api.weather.gov/points/{lat},{lon}"
            headers = {"User-Agent": "MountainFlyingForecast/1.0"}
            
            response = await http_client.get(url, headers=headers)
            if response.status_code == 200:
                data = response.json()
                # Get forecast URL
                forecast_url = data.get("properties", {}).get("forecast", "")
                if forecast_url:
                    forecast_response = await http_client.get(forecast_url, headers=headers)
                    if forecast_response.status_code == 200:
                        forecast_data = forecast_response.json()
        except Exception as e:
            logger.warning(f"NOAA API error: {e}")
    
    return forecast_data


def generate_realistic_winds(day_offset: int, region_elevation: int, seed_value: int) -> List[WindData]:
    """Generate realistic wind data based on typical Colorado patterns"""
    import random
    random.seed(seed_value + day_offset)
    
    winds = []
    base_wind = random.randint(8, 25) + (day_offset * 3)
    
    # Vary wind direction - sometimes westerly (mountain wave risk), sometimes not
    base_direction = random.choice([240, 250, 260, 270, 280, 290, 300, 320, 340, 360, 20, 40])
    
    for altitude in ALTITUDE_LEVELS:
        # Winds typically increase with altitude
        altitude_factor = (altitude - 9000) / 9000
        wind_speed = min(int(base_wind * (1 + altitude_factor * 0.6) + random.randint(-3, 8)), 60)
        
        # Direction varies slightly with altitude
        direction = (base_direction + random.randint(-15, 15)) % 360
        
        # Temperature decreases with altitude (standard lapse rate ~2°C per 1000ft)
        temp = int(15 - ((altitude - 5000) / 1000) * 2) + random.randint(-3, 3)
        
        winds.append(WindData(
            altitude_ft=altitude,
            wind_speed_kts=max(0, wind_speed),
            wind_direction_deg=direction if direction > 0 else 360,
            temperature_c=temp
        ))
    
    return winds


def generate_station_winds(station_id: str, station_name: str, day_offset: int, region_elevation: int, seed_value: int) -> StationWinds:
    """Generate winds for a specific station"""
    # Use station_id hash to create unique but consistent data per station
    station_seed = seed_value + hash(station_id) % 1000
    winds = generate_realistic_winds(day_offset, region_elevation, station_seed)
    return StationWinds(
        station_id=station_id,
        station_name=station_name,
        winds=winds
    )


def average_winds(station_winds_list: List[StationWinds]) -> List[WindData]:
    """Average winds from multiple stations"""
    import math
    
    if not station_winds_list:
        return []
    
    # Get all altitudes from first station
    altitudes = [w.altitude_ft for w in station_winds_list[0].winds]
    averaged_winds = []
    
    for alt in altitudes:
        speeds = []
        dirs_x = []  # For vector averaging direction
        dirs_y = []
        temps = []
        
        for sw in station_winds_list:
            for w in sw.winds:
                if w.altitude_ft == alt:
                    speeds.append(w.wind_speed_kts)
                    # Convert to radians for vector averaging
                    rad = math.radians(w.wind_direction_deg)
                    dirs_x.append(math.cos(rad))
                    dirs_y.append(math.sin(rad))
                    if w.temperature_c is not None:
                        temps.append(w.temperature_c)
        
        avg_speed = int(sum(speeds) / len(speeds)) if speeds else 0
        
        # Vector average for direction
        avg_x = sum(dirs_x) / len(dirs_x) if dirs_x else 0
        avg_y = sum(dirs_y) / len(dirs_y) if dirs_y else 0
        avg_dir = int(math.degrees(math.atan2(avg_y, avg_x))) % 360
        if avg_dir <= 0:
            avg_dir = 360
        
        avg_temp = int(sum(temps) / len(temps)) if temps else None
        
        averaged_winds.append(WindData(
            altitude_ft=alt,
            wind_speed_kts=avg_speed,
            wind_direction_deg=avg_dir,
            temperature_c=avg_temp
        ))
    
    return averaged_winds


def generate_forecast_for_region(region_id: str, region_data: dict) -> RegionForecast:
    """Generate a 5-day forecast for a region with SIMULATED data (fallback)"""
    import random
    
    today = datetime.now(timezone.utc)
    forecasts = []
    stations = region_data["stations"]
    
    # Use region coordinates as seed for consistent data
    seed = int(region_data["lat"] * 100 + region_data["lon"] * 100 + today.day)
    
    for day_offset in range(5):
        forecast_date = today + timedelta(days=day_offset)
        
        # Generate winds for each station
        station_winds_list = []
        for station in stations:
            sw = generate_station_winds(
                station["id"], 
                station["name"], 
                day_offset, 
                region_data["elevation_ft"], 
                seed + day_offset
            )
            station_winds_list.append(sw)
        
        # Calculate averaged winds
        avg_winds = average_winds(station_winds_list)
        
        # Get interpolated average wind at 14,000ft
        avg_speed_14k, avg_dir_14k = interpolate_wind_at_altitude(avg_winds, PEAK_ALTITUDE)
        
        # Calculate safety status using averaged mountain wave criteria
        status, reason, mw_status = calculate_safety_status(avg_winds, None)
        
        # Generate other conditions based on mountain wave risk
        random.seed(seed + day_offset + 2000)
        cloud_options = ["Clear", "Few clouds", "Scattered", "Broken", "Overcast"]
        visibility_options = ["Unlimited", ">10SM", "5-10SM", "3-5SM", "1-3SM"]
        
        # Turbulence correlates with mountain wave activity
        if status == "danger":
            turbulence = "Moderate-Severe"
        elif status == "caution":
            turbulence = "Light-Moderate"
        else:
            turbulence = "None" if avg_speed_14k < 15 else "Light"
        
        forecasts.append(DayForecast(
            date=forecast_date.strftime("%Y-%m-%d"),
            day_name=forecast_date.strftime("%A"),
            status=status,
            status_reason=reason,
            avg_wind_speed=avg_speed_14k,
            avg_wind_direction=avg_dir_14k,
            winds=avg_winds,
            station_winds=[sw.model_dump() for sw in station_winds_list],
            cloud_cover=random.choice(cloud_options[:3]) if status != "danger" else random.choice(cloud_options[2:]),
            visibility=random.choice(visibility_options[:3]) if status != "danger" else random.choice(visibility_options[2:]),
            turbulence=turbulence,
            mountain_wave=mw_status
        ))
    
    return RegionForecast(
        region_id=region_id,
        region_name=region_data["name"],
        region_description=region_data["description"],
        elevation_ft=region_data["elevation_ft"],
        stations=region_data["stations"],
        forecasts=forecasts,
        last_updated=datetime.now(timezone.utc).isoformat()
    )


def create_winds_from_live_data(station_data: Dict, station_id: str) -> tuple:
    """Create WindData list from parsed live FB winds data"""
    winds = []
    winds_dict = station_data.get("winds", {})
    raw_line = station_data.get("raw_line", "")
    
    for altitude in ALTITUDE_LEVELS:
        wind_info = winds_dict.get(altitude)
        if wind_info:
            winds.append(WindData(
                altitude_ft=altitude,
                wind_speed_kts=wind_info.get("speed", 0),
                wind_direction_deg=wind_info.get("direction", 0),
                temperature_c=wind_info.get("temp"),
                raw=wind_info.get("raw")
            ))
        else:
            # Missing altitude data
            winds.append(WindData(
                altitude_ft=altitude,
                wind_speed_kts=0,
                wind_direction_deg=0,
                temperature_c=None,
                raw="N/A"
            ))
    
    return winds, raw_line


async def generate_today_forecast(region_id: str, region_data: dict, fcst: str = "06") -> RegionForecast:
    """Generate TODAY's forecast using LIVE winds aloft data from Aviation Weather Center"""
    
    today = datetime.now(timezone.utc)
    stations = region_data["stations"]
    
    # Get list of FB stations to fetch - include ALL stations used across regions
    ALL_FB_STATIONS = ["DEN", "PUB", "GJT", "ALS"]
    fb_stations = list(set([s.get("fb_station", s["id"]) for s in stations]))
    
    # Fetch live 6hr winds aloft data for ALL stations
    live_data = await fetch_winds_aloft(ALL_FB_STATIONS, fcst=fcst)
    
    raw_text = live_data.get("raw_text", "No data received")
    data_time = live_data.get("data_time", "Unknown")
    valid_time = live_data.get("valid_time", "Unknown")
    use_time = live_data.get("use_time", "Unknown")
    stations_data = live_data.get("stations", {})
    
    # Build station winds from live data
    station_winds_list = []
    for station in stations:
        fb_station = station.get("fb_station", station["id"])
        
        if fb_station in stations_data:
            winds, raw_line = create_winds_from_live_data(stations_data[fb_station], fb_station)
            station_winds_list.append(StationWinds(
                station_id=station["id"],
                station_name=station["name"],
                winds=winds,
                raw_line=raw_line
            ))
        else:
            # No data for this station
            station_winds_list.append(StationWinds(
                station_id=station["id"],
                station_name=station["name"],
                winds=[WindData(altitude_ft=alt, wind_speed_kts=0, wind_direction_deg=0, temperature_c=None, raw="NO DATA") for alt in ALTITUDE_LEVELS],
                raw_line="Station not found in FB winds"
            ))
    
    # Calculate averaged winds
    avg_winds = average_winds(station_winds_list)
    
    # Get interpolated average wind at 14,000ft
    avg_speed_14k, avg_dir_14k = interpolate_wind_at_altitude(avg_winds, PEAK_ALTITUDE)
    
    # Calculate safety status
    status, reason, mw_status = calculate_safety_status(avg_winds, None)
    
    # Build raw data summary for verification - include ALL stations
    raw_summary_lines = [
        f"DATA BASED ON {data_time}",
        f"VALID {valid_time} FOR USE {use_time}",
        "",
        "FT       9000   12000   18000",
    ]
    for fb_station in ["DEN", "PUB", "GJT", "ALS"]:
        if fb_station in stations_data:
            sd = stations_data[fb_station]
            rw = sd.get("raw_winds", {})
            raw_summary_lines.append(f"{fb_station}      {rw.get(9000, 'N/A'):8} {rw.get(12000, 'N/A'):8} {rw.get(18000, 'N/A'):8}")
    
    raw_summary = "\n".join(raw_summary_lines)
    
    forecast = TodayForecast(
        date=today.strftime("%Y-%m-%d"),
        valid_time=valid_time,
        data_time=data_time,
        use_time=use_time,
        status=status,
        status_reason=reason,
        avg_wind_speed=avg_speed_14k,
        avg_wind_direction=avg_dir_14k,
        winds=avg_winds,
        station_winds=[sw.model_dump() for sw in station_winds_list],
        mountain_wave=mw_status
    )
    
    return RegionForecast(
        region_id=region_id,
        region_name=region_data["name"],
        region_description=region_data["description"],
        elevation_ft=region_data["elevation_ft"],
        stations=region_data["stations"],
        forecast=forecast,
        raw_data=raw_summary,
        last_updated=datetime.now(timezone.utc).isoformat()
    )


# API Routes
@api_router.get("/")
async def root():
    return {"message": "Colorado Mountain Flying Forecast API"}


@api_router.get("/regions")
async def get_regions():
    """Get all available Colorado mountain regions"""
    return {
        "regions": [
            {
                "id": region_id,
                "name": data["name"],
                "description": data["description"],
                "elevation_ft": data["elevation_ft"],
                "lat": data["lat"],
                "lon": data["lon"],
                "stations": data["stations"]
            }
            for region_id, data in COLORADO_REGIONS.items()
        ]
    }


@api_router.get("/forecast/{region_id}")
async def get_region_forecast(
    region_id: str,
    fcst: str = Query(default="06", pattern="^(06|12|24)$")
):
    """Get forecast for a specific region using LIVE winds aloft data"""
    if region_id not in COLORADO_REGIONS:
        raise HTTPException(status_code=404, detail=f"Region {region_id} not found")

    region_data = COLORADO_REGIONS[region_id]

    # Generate forecast using live data for requested period
    forecast = await generate_today_forecast(region_id, region_data, fcst=fcst)
    
    return forecast.model_dump()


@api_router.get("/thresholds")
async def get_thresholds():
    """Get current mountain wave safety thresholds"""
    return {
        "mountain_wave_criteria": {
            "interpolation_altitude": PEAK_ALTITUDE,
            "wind_speed_threshold": MW_SPEED_THRESHOLD,
            "speed_tolerance": MW_SPEED_TOLERANCE,
            "west_heading": WEST_HEADING,
            "direction_caution_range": MW_DIR_CAUTION,
            "direction_danger_range": MW_DIR_DANGER
        },
        "altitude_levels": ALTITUDE_LEVELS,
        "description": {
            "safe": "Green - Winds <25kts at 14,000ft OR winds from north/south (not westerly)",
            "caution": "Orange - Winds 20-30kts at 14,000ft AND from near west (within 30°)",
            "danger": "Red - Winds >30kts at 14,000ft AND from west (within 15°)"
        },
        "explanation": "Mountain wave turbulence forms when winds at peak height (~14,000ft) exceed 25kts from the west. Status is determined by interpolating wind data at 14,000ft from surrounding altitude levels."
    }


# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    if client:
        client.close()
