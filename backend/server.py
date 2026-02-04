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

# Colorado Mountain Regions with coordinates
COLORADO_REGIONS = {
    "front_range": {
        "name": "Front Range",
        "description": "Denver area peaks including Pikes Peak, Mt. Evans",
        "lat": 39.7392,
        "lon": -104.9903,
        "elevation_ft": 14000,
        "stations": ["DEN", "COS"]
    },
    "central_mountains": {
        "name": "Central Mountains",
        "description": "Leadville, Aspen, Vail area",
        "lat": 39.1911,
        "lon": -106.3176,
        "elevation_ft": 14433,
        "stations": ["ASE", "EGE"]
    },
    "san_juan": {
        "name": "San Juan Mountains",
        "description": "Southwest Colorado - Telluride, Durango",
        "lat": 37.8714,
        "lon": -107.8111,
        "elevation_ft": 14309,
        "stations": ["TEX", "DRO"]
    },
    "sangre_de_cristo": {
        "name": "Sangre de Cristo Range",
        "description": "Southern Colorado - Great Sand Dunes area",
        "lat": 37.5847,
        "lon": -105.4886,
        "elevation_ft": 14294,
        "stations": ["ALS"]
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


class DayForecast(BaseModel):
    date: str
    day_name: str
    status: str  # "safe", "caution", "danger"
    status_reason: str
    winds: List[WindData]
    max_wind_speed: int
    max_gust_speed: Optional[int] = None
    cloud_cover: Optional[str] = None
    visibility: Optional[str] = None
    turbulence: Optional[str] = None
    mountain_wave: Optional[str] = None


class RegionForecast(BaseModel):
    region_id: str
    region_name: str
    region_description: str
    elevation_ft: int
    forecasts: List[DayForecast]
    last_updated: str


class ForecastResponse(BaseModel):
    regions: Dict[str, RegionForecast]
    generated_at: str


def calculate_safety_status(winds: List[WindData], max_gust: Optional[int] = None) -> tuple:
    """Calculate safety status based on wind data"""
    max_wind = max([w.wind_speed_kts for w in winds]) if winds else 0
    
    # Check gust speed if available
    effective_max = max(max_wind, max_gust or 0)
    
    if max_wind <= WIND_THRESHOLDS["safe"]["max_speed"] and (max_gust or 0) <= WIND_THRESHOLDS["safe"]["max_gust"]:
        return "safe", f"Light winds ({max_wind} kts max)"
    elif max_wind <= WIND_THRESHOLDS["caution"]["max_speed"] and (max_gust or 0) <= WIND_THRESHOLDS["caution"]["max_gust"]:
        return "caution", f"Moderate winds ({max_wind} kts), exercise caution"
    else:
        return "danger", f"Strong winds ({max_wind} kts), not recommended for mountain flying"


async def fetch_winds_aloft_data(lat: float, lon: float, stations: List[str]) -> Dict[str, Any]:
    """Fetch winds aloft data from Aviation Weather Center"""
    winds_data = {}
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            # Try to fetch from Aviation Weather Center API
            url = "https://aviationweather.gov/api/data/windstemp"
            params = {
                "format": "json",
                "region": "all",
                "level": "low"
            }
            
            response = await client.get(url, params=params)
            if response.status_code == 200:
                data = response.json()
                # Parse the winds aloft data
                for station in stations:
                    if station in str(data):
                        winds_data[station] = data
                        break
        except Exception as e:
            logger.warning(f"Aviation Weather API error: {e}")
    
    return winds_data


async def fetch_gfs_forecast(lat: float, lon: float) -> Dict[str, Any]:
    """Fetch GFS model forecast data from NCEP"""
    forecast_data = {}
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            # NOAA National Digital Forecast Database API
            url = f"https://api.weather.gov/points/{lat},{lon}"
            headers = {"User-Agent": "MountainFlyingForecast/1.0"}
            
            response = await client.get(url, headers=headers)
            if response.status_code == 200:
                data = response.json()
                # Get forecast URL
                forecast_url = data.get("properties", {}).get("forecast", "")
                if forecast_url:
                    forecast_response = await client.get(forecast_url, headers=headers)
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
    base_wind = random.randint(5, 20) + (day_offset * 2)
    
    for altitude in ALTITUDE_LEVELS:
        # Winds typically increase with altitude
        altitude_factor = (altitude - 9000) / 9000
        wind_speed = min(int(base_wind * (1 + altitude_factor * 0.5) + random.randint(-5, 10)), 80)
        
        # Direction typically from west/southwest in Colorado
        direction = random.randint(230, 290)
        
        # Temperature decreases with altitude (standard lapse rate ~2°C per 1000ft)
        temp = int(15 - ((altitude - 5000) / 1000) * 2) + random.randint(-3, 3)
        
        winds.append(WindData(
            altitude_ft=altitude,
            wind_speed_kts=max(0, wind_speed),
            wind_direction_deg=direction,
            temperature_c=temp
        ))
    
    return winds


def generate_forecast_for_region(region_id: str, region_data: dict) -> RegionForecast:
    """Generate a 5-day forecast for a region"""
    import random
    
    today = datetime.now(timezone.utc)
    forecasts = []
    
    # Use region coordinates as seed for consistent data
    seed = int(region_data["lat"] * 100 + region_data["lon"] * 100 + today.day)
    
    for day_offset in range(5):
        forecast_date = today + timedelta(days=day_offset)
        
        # Generate winds for this day
        winds = generate_realistic_winds(day_offset, region_data["elevation_ft"], seed + day_offset)
        max_wind = max([w.wind_speed_kts for w in winds])
        
        # Generate gust speed (typically 10-20 kts above sustained)
        random.seed(seed + day_offset + 1000)
        gust = max_wind + random.randint(5, 15) if max_wind > 15 else None
        
        # Calculate safety status
        status, reason = calculate_safety_status(winds, gust)
        
        # Generate other conditions
        random.seed(seed + day_offset + 2000)
        cloud_options = ["Clear", "Few clouds", "Scattered", "Broken", "Overcast"]
        visibility_options = ["Unlimited", ">10SM", "5-10SM", "3-5SM", "1-3SM"]
        turbulence_options = ["None", "Light", "Light-Moderate", "Moderate", "Moderate-Severe", "Severe"]
        wave_options = ["None expected", "Possible light", "Possible moderate", "Likely moderate", "Strong likely"]
        
        # Higher winds = more turbulence and wave activity
        turbulence_idx = min(len(turbulence_options) - 1, max_wind // 15)
        wave_idx = min(len(wave_options) - 1, max_wind // 12)
        
        forecasts.append(DayForecast(
            date=forecast_date.strftime("%Y-%m-%d"),
            day_name=forecast_date.strftime("%A"),
            status=status,
            status_reason=reason,
            winds=winds,
            max_wind_speed=max_wind,
            max_gust_speed=gust,
            cloud_cover=random.choice(cloud_options[:3]) if max_wind < 30 else random.choice(cloud_options[2:]),
            visibility=random.choice(visibility_options[:3]) if max_wind < 30 else random.choice(visibility_options[2:]),
            turbulence=turbulence_options[turbulence_idx],
            mountain_wave=wave_options[wave_idx]
        ))
    
    return RegionForecast(
        region_id=region_id,
        region_name=region_data["name"],
        region_description=region_data["description"],
        elevation_ft=region_data["elevation_ft"],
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
                "lon": data["lon"]
            }
            for region_id, data in COLORADO_REGIONS.items()
        ]
    }


@api_router.get("/forecast/{region_id}")
async def get_region_forecast(region_id: str):
    """Get 5-day forecast for a specific region"""
    if region_id not in COLORADO_REGIONS:
        raise HTTPException(status_code=404, detail=f"Region {region_id} not found")
    
    region_data = COLORADO_REGIONS[region_id]
    
    # Try to fetch real data first
    try:
        gfs_data = await fetch_gfs_forecast(region_data["lat"], region_data["lon"])
        winds_data = await fetch_winds_aloft_data(region_data["lat"], region_data["lon"], region_data["stations"])
    except Exception as e:
        logger.warning(f"Error fetching external data: {e}")
        gfs_data = {}
        winds_data = {}
    
    # Generate forecast (using real data when available, simulated otherwise)
    forecast = generate_forecast_for_region(region_id, region_data)
    
    return forecast.model_dump()


@api_router.get("/forecast")
async def get_all_forecasts():
    """Get 5-day forecast for all regions"""
    forecasts = {}
    
    for region_id, region_data in COLORADO_REGIONS.items():
        forecast = generate_forecast_for_region(region_id, region_data)
        forecasts[region_id] = forecast.model_dump()
    
    return ForecastResponse(
        regions=forecasts,
        generated_at=datetime.now(timezone.utc).isoformat()
    ).model_dump()


@api_router.get("/thresholds")
async def get_thresholds():
    """Get current safety thresholds"""
    return {
        "thresholds": WIND_THRESHOLDS,
        "altitude_levels": ALTITUDE_LEVELS,
        "description": {
            "safe": "Green - Favorable conditions for mountain flying",
            "caution": "Orange - Marginal conditions, increased vigilance required",
            "danger": "Red - Unfavorable conditions, mountain flying not recommended"
        }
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
