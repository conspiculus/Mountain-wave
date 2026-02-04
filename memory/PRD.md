# Colorado Mountain Flying Forecast - PRD

## Original Problem Statement
A web app that pulls in winds aloft and other weather data from NCEP and creates a mountain flying forecast for the Colorado mountains based on certain parameters.

## User Choices
- Data sources: NCEP/NOAA + Aviation Weather Center
- Parameters: Winds aloft at 9,000', 12,000', 15,000', 18,000' MSL
- Coverage: All major Colorado mountain regions
- Format: 5-day forecast with color-coded safety ratings (Green/Orange/Red)
- Theme: Light colors

## Mountain Wave Safety Parameters (Refined Feb 4, 2026)
Mountain wave turbulence forms when wind at peak height (~14,000ft) is >25kts from the west.

**Calculation Method:**
- Interpolate wind speed/direction at 14,000ft from 12,000ft and 15,000ft data
- Measure direction deviation from west (270°)

**Status Thresholds:**
- **GREEN (GO)**: Winds <25kts at 14,000ft OR winds from north/south (>30° from west)
- **AMBER (CAUTION)**: Winds 20-30kts at 14,000ft AND from near west (within 30° of 270°)
- **RED (NO-GO)**: Winds >30kts at 14,000ft AND from west (within 15° of 270°)

## Architecture
- **Backend**: FastAPI with async endpoints
- **Frontend**: React with Tailwind CSS + Shadcn UI
- **Database**: MongoDB (available but not required for current implementation)
- **Data Source**: NCEP/NOAA GFS models + Aviation Weather Center (simulated when unavailable)

## User Personas
1. **Mountain Pilots**: Primary users planning flights in Colorado mountains
2. **Flight Schools**: Checking conditions for student mountain flying lessons
3. **Aviation Enthusiasts**: Monitoring mountain weather patterns

## Core Requirements
- [x] 5-day weather forecast display
- [x] Color-coded GO/CAUTION/NO-GO indicators
- [x] Winds aloft at 4 altitude levels
- [x] Wind interpolation at 14,000ft for mountain wave assessment
- [x] Direction-aware safety calculation (westerly vs non-westerly)
- [x] Multiple Colorado region support
- [x] Region selection dropdown
- [x] Refresh functionality

## What's Been Implemented

### Feb 4, 2026 - Initial MVP
- Backend API with 4 endpoints: /regions, /forecast/{region_id}, /forecast, /thresholds
- 4 Colorado regions: Front Range, Central Mountains, San Juan, Sangre de Cristo
- Swiss-inspired "Alpine Day" UI theme with technical monospace fonts
- Responsive 5-day forecast grid layout

### Feb 4, 2026 - Mountain Wave Refinement
- Implemented wind interpolation at 14,000ft
- Added direction-aware safety calculation (westerly winds = risk)
- Updated thresholds: <25kts OR non-west = GO, 20-30kts from west = CAUTION, >30kts from west = NO-GO
- Mountain wave status messages in forecast cards
- Updated legend and footer with new criteria

## Tech Stack
- FastAPI 0.110.1
- React 19
- Tailwind CSS 3.4
- Shadcn UI components
- Lucide React icons

## Prioritized Backlog

### P0 (Critical)
- All core features complete ✅

### P1 (High)
- Connect to live NOAA/Aviation Weather APIs when available
- Add historical data storage in MongoDB
- Add push notifications for weather alerts

### P2 (Medium)
- Interactive map view with clickable regions
- Detailed hourly breakdowns
- Custom safety threshold configuration
- User accounts for saved preferences

## Next Tasks
1. Integrate live weather data feeds when APIs are accessible
2. Add more granular location selection within regions
3. Implement weather trend analysis
