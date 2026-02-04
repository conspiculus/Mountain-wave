from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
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

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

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

# Colorado Mountain Regions - Front Range only
COLORADO_REGIONS = {
    "front_range": {
        "name": "Front Range",
        "description": "Denver area peaks including Pikes Peak, Mt. Evans",
        "lat": 39.7392,
        "lon": -104.9903,
        "elevation_ft": 14000,
        "stations": [
            {"id": "DEN", "name": "Denver", "fb_station": "DEN"},
            {"id": "PUB", "name": "Pueblo", "fb_station": "PUB"}
        ]
    }
}

# Altitude levels for winds aloft (in feet)
ALTITUDE_LEVELS = [9000, 12000, 15000, 18000]

# Mountain Wave Safety Parameters
# Mountain wave forms when wind at peak height (~14,000ft) is >25kts from the west
PEAK_ALTITUDE = 14000  # feet - typical Colorado peak height for interpolation
WEST_HEADING = 270  # degrees - true west

# Wind speed thresholds at 14,000ft
MW_SPEED_THRESHOLD = 25  # kts - mountain wave formation threshold
MW_SPEED_TOLERANCE = 5   # kts - tolerance for caution zone (25 ± 5 = 20-30 kts)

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
    
    Mountain wave forms when:
    - Wind speed at peak height (14,000ft) is >25kts
    - Wind is from the west (270°)
    
    Status logic:
    - GREEN (safe): <25kts OR winds from north/south (far from west)
    - AMBER (caution): 20-30kts (25±5) AND near-west heading (within 30°)
    - RED (danger): >30kts AND close to west heading (within 15°)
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
        status = "caution"
        reason = f"Mountain wave possible: {speed_14k}kts from {dir_14k}° at 14,000ft"
        mw_status = "Moderate - possible"
    else:
        # GREEN: Either low winds or not westerly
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


async def fetch_winds_aloft_6hr(stations: List[str]) -> Dict[str, Any]:
    """Fetch 6-hour winds aloft forecast from Aviation Weather Center"""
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
                "fcst": "06"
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
                logger.info(f"Fetched 6hr winds aloft: {list(result['stations'].keys())}")
            else:
                logger.warning(f"Winds aloft API returned status {response.status_code}")
                    
        except Exception as e:
            logger.warning(f"Aviation Weather API error: {e}")
    
    return result


def parse_winds_aloft_text(raw_text: str, target_stations: List[str]) -> Dict[str, Dict]:
    """
    Parse FB Winds text format.
    
    Column positions (0-indexed after station ID):
    FT  3000    6000    9000   12000   18000   24000  30000  34000  39000
        col0    col1    col2   col3    col4    col5   col6   col7   col8
    """
    parsed_data = {}
    
    lines = raw_text.strip().split('\n')
    
    # Column index to altitude mapping
    altitude_map = {
        0: 3000,
        1: 6000, 
        2: 9000,
        3: 12000,
        4: 18000,
        5: 24000,
        6: 30000,
        7: 34000,
        8: 39000
    }
    
    for line in lines:
        original_line = line
        line = line.strip()
        if not line:
            continue
        if line.startswith(('FT', '000', 'FB', 'DATA', 'VALID')):
            continue
            
        parts = line.split()
        if len(parts) < 2:
            continue
            
        station_id = parts[0]
        if station_id not in target_stations:
            continue
            
        winds = {}
        raw_winds = {}
        wind_parts = parts[1:]
        
        for idx, wind_str in enumerate(wind_parts):
            if idx >= len(altitude_map):
                break
                
            altitude = altitude_map[idx]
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
                "raw_line": original_line.strip(),
                "raw_winds": raw_winds
            }
            if wind_info:
                winds[altitude] = wind_info
        
        if winds:
            parsed_data[station_id] = winds
            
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


def create_winds_from_live_data(live_data: Dict, station_id: str) -> List[WindData]:
    """Create WindData list from parsed live FB winds data"""
    winds = []
    station_data = live_data.get(station_id, {})
    
    for altitude in ALTITUDE_LEVELS:
        wind_info = station_data.get(altitude)
        if wind_info:
            winds.append(WindData(
                altitude_ft=altitude,
                wind_speed_kts=wind_info.get("speed", 0),
                wind_direction_deg=wind_info.get("direction", 0),
                temperature_c=wind_info.get("temp")
            ))
        else:
            # Fallback for missing altitude
            winds.append(WindData(
                altitude_ft=altitude,
                wind_speed_kts=0,
                wind_direction_deg=0,
                temperature_c=None
            ))
    
    return winds


async def generate_forecast_with_live_data(region_id: str, region_data: dict) -> RegionForecast:
    """Generate forecast using LIVE data from Aviation Weather Center"""
    import random
    
    today = datetime.now(timezone.utc)
    stations = region_data["stations"]
    
    # Get list of FB stations to fetch
    fb_stations = list(set([s.get("fb_station", s["id"]) for s in stations]))
    
    # Fetch live winds aloft data
    live_winds_data = await fetch_winds_aloft_data(fb_stations)
    
    # Check if we got any live data
    has_live_data = any(live_winds_data.get(period, {}) for period in ["06", "12", "24"])
    
    if not has_live_data:
        logger.warning(f"No live data available for {region_id}, falling back to simulated data")
        return generate_forecast_for_region(region_id, region_data)
    
    logger.info(f"Using live winds aloft data for {region_id}")
    
    forecasts = []
    
    # Map forecast periods to day offsets
    # 06h = today, 12h = today+0.5, 24h = tomorrow
    # We'll extrapolate for days 2-4
    period_to_day = {"06": 0, "12": 0, "24": 1}
    
    seed = int(region_data["lat"] * 100 + region_data["lon"] * 100 + today.day)
    
    for day_offset in range(5):
        forecast_date = today + timedelta(days=day_offset)
        
        # Determine which forecast period to use
        if day_offset == 0:
            period = "06"
        elif day_offset == 1:
            period = "24"
        else:
            # For days 2-4, use 24h data with some variation
            period = "24"
        
        period_data = live_winds_data.get(period, {})
        
        # Build station winds from live data
        station_winds_list = []
        for station in stations:
            fb_station = station.get("fb_station", station["id"])
            
            if fb_station in period_data and period_data[fb_station]:
                # Use live data
                winds = create_winds_from_live_data(period_data, fb_station)
                
                # For future days, add some variation
                if day_offset > 1:
                    random.seed(seed + day_offset + hash(fb_station))
                    for w in winds:
                        variation = random.randint(-5, 5)
                        w.wind_speed_kts = max(0, w.wind_speed_kts + variation * day_offset)
                        dir_var = random.randint(-10, 10)
                        w.wind_direction_deg = (w.wind_direction_deg + dir_var) % 360 or 360
            else:
                # Fallback to simulated if station not in live data
                winds = generate_realistic_winds(day_offset, region_data["elevation_ft"], seed + day_offset + hash(fb_station))
            
            station_winds_list.append(StationWinds(
                station_id=station["id"],
                station_name=station["name"],
                winds=winds
            ))
        
        # Calculate averaged winds
        avg_winds = average_winds(station_winds_list)
        
        # Get interpolated average wind at 14,000ft
        avg_speed_14k, avg_dir_14k = interpolate_wind_at_altitude(avg_winds, PEAK_ALTITUDE)
        
        # Calculate safety status
        status, reason, mw_status = calculate_safety_status(avg_winds, None)
        
        # Generate other conditions
        random.seed(seed + day_offset + 2000)
        cloud_options = ["Clear", "Few clouds", "Scattered", "Broken", "Overcast"]
        visibility_options = ["Unlimited", ">10SM", "5-10SM", "3-5SM", "1-3SM"]
        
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
async def get_region_forecast(region_id: str):
    """Get 5-day forecast for a specific region using LIVE winds aloft data"""
    if region_id not in COLORADO_REGIONS:
        raise HTTPException(status_code=404, detail=f"Region {region_id} not found")
    
    region_data = COLORADO_REGIONS[region_id]
    
    # Generate forecast using live data (falls back to simulated if unavailable)
    forecast = await generate_forecast_with_live_data(region_id, region_data)
    
    return forecast.model_dump()


@api_router.get("/forecast")
async def get_all_forecasts():
    """Get 5-day forecast for all regions using LIVE data"""
    forecasts = {}
    
    for region_id, region_data in COLORADO_REGIONS.items():
        forecast = await generate_forecast_with_live_data(region_id, region_data)
        forecasts[region_id] = forecast.model_dump()
    
    return ForecastResponse(
        regions=forecasts,
        generated_at=datetime.now(timezone.utc).isoformat()
    ).model_dump()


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
    client.close()
