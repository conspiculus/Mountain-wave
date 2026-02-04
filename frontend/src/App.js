import { useState, useEffect } from "react";
import "@/App.css";
import axios from "axios";
import { 
  Mountain, 
  Wind, 
  Compass, 
  ThermometerSun, 
  CloudSun, 
  Eye, 
  Waves, 
  AlertTriangle,
  RefreshCw,
  ChevronDown,
  Plane
} from "lucide-react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Status badge component
const StatusBadge = ({ status }) => {
  const statusConfig = {
    safe: {
      bg: "bg-[#ECFDF5]",
      text: "text-[#065F46]",
      border: "border-[#10B981]",
      label: "GO"
    },
    caution: {
      bg: "bg-[#FFFBEB]",
      text: "text-[#92400E]",
      border: "border-[#F59E0B]",
      label: "CAUTION"
    },
    danger: {
      bg: "bg-[#FEF2F2]",
      text: "text-[#991B1B]",
      border: "border-[#EF4444]",
      label: "NO-GO"
    }
  };

  const config = statusConfig[status] || statusConfig.caution;

  return (
    <span 
      data-testid={`status-badge-${status}`}
      className={`inline-flex items-center px-3 py-1 text-xs font-semibold uppercase tracking-wider ${config.bg} ${config.text} border ${config.border}`}
    >
      {config.label}
    </span>
  );
};

// Wind direction arrow
const WindArrow = ({ direction }) => {
  return (
    <div 
      className="wind-arrow"
      style={{ transform: `rotate(${direction}deg)` }}
      title={`${direction}°`}
    >
      <Compass className="w-4 h-4 text-slate-600" />
    </div>
  );
};

// Altitude wind row component
const AltitudeWindRow = ({ wind }) => {
  return (
    <div className="grid grid-cols-4 gap-4 py-3 border-b border-slate-100 last:border-b-0">
      <div className="flex items-center">
        <span className="altitude-badge">{wind.altitude_ft.toLocaleString()}'</span>
      </div>
      <div className="flex items-center gap-2">
        <WindArrow direction={wind.wind_direction_deg} />
        <span className="data-value">{wind.wind_direction_deg}°</span>
      </div>
      <div className="flex items-center">
        <span className="data-value">{wind.wind_speed_kts} kts</span>
      </div>
      <div className="flex items-center">
        <span className="data-value">{wind.temperature_c}°C</span>
      </div>
    </div>
  );
};

// Forecast day card component
const ForecastDayCard = ({ forecast, index }) => {
  const isToday = index === 0;
  
  const statusColors = {
    safe: {
      bg: "bg-[#ECFDF5]",
      border: "border-[#10B981]",
      indicator: "bg-[#059669]"
    },
    caution: {
      bg: "bg-[#FFFBEB]",
      border: "border-[#F59E0B]",
      indicator: "bg-[#D97706]"
    },
    danger: {
      bg: "bg-[#FEF2F2]",
      border: "border-[#EF4444]",
      indicator: "bg-[#DC2626]"
    }
  };

  const colors = statusColors[forecast.status] || statusColors.caution;

  return (
    <div 
      data-testid={`forecast-card-${index}`}
      className={`forecast-card p-0 overflow-hidden opacity-0 animate-fade-in`}
      style={{ animationDelay: `${index * 100}ms` }}
    >
      {/* Status indicator bar */}
      <div className={`h-2 ${colors.indicator}`}></div>
      
      {/* Card content */}
      <div className="p-5">
        {/* Day header */}
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="font-heading font-semibold text-lg text-slate-900 uppercase tracking-tight">
              {isToday ? "Today" : forecast.day_name}
            </h3>
            <p className="font-mono text-xs text-slate-500">{forecast.date}</p>
          </div>
          <StatusBadge status={forecast.status} />
        </div>

        {/* Max wind summary */}
        <div className={`${colors.bg} p-3 mb-4 border ${colors.border}`}>
          <div className="flex items-center justify-between">
            <div>
              <p className="data-label mb-1">Max Wind</p>
              <p className="font-mono text-2xl font-medium text-slate-900">
                {forecast.max_wind_speed} <span className="text-sm">kts</span>
              </p>
            </div>
            {forecast.max_gust_speed && (
              <div className="text-right">
                <p className="data-label mb-1">Gusts</p>
                <p className="font-mono text-lg font-medium text-slate-700">
                  {forecast.max_gust_speed} kts
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Status reason */}
        <p className="font-body text-sm text-slate-600 mb-4">
          {forecast.status_reason}
        </p>

        {/* Winds aloft detail */}
        <div className="mb-4">
          <p className="data-label mb-2">Winds Aloft</p>
          <div className="bg-slate-50 border border-slate-200">
            <div className="grid grid-cols-4 gap-4 px-3 py-2 border-b border-slate-200 bg-slate-100">
              <span className="data-label">Alt</span>
              <span className="data-label">Dir</span>
              <span className="data-label">Speed</span>
              <span className="data-label">Temp</span>
            </div>
            <div className="px-3">
              {forecast.winds.map((wind, idx) => (
                <AltitudeWindRow key={idx} wind={wind} />
              ))}
            </div>
          </div>
        </div>

        {/* Additional conditions */}
        <div className="grid grid-cols-2 gap-3">
          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger asChild>
                <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
                  <CloudSun className="w-4 h-4 text-slate-500" />
                  <span className="font-mono text-xs text-slate-700 truncate">{forecast.cloud_cover}</span>
                </div>
              </TooltipTrigger>
              <TooltipContent>
                <p>Cloud Cover</p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>

          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger asChild>
                <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
                  <Eye className="w-4 h-4 text-slate-500" />
                  <span className="font-mono text-xs text-slate-700 truncate">{forecast.visibility}</span>
                </div>
              </TooltipTrigger>
              <TooltipContent>
                <p>Visibility</p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>

          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger asChild>
                <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
                  <Waves className="w-4 h-4 text-slate-500" />
                  <span className="font-mono text-xs text-slate-700 truncate">{forecast.turbulence}</span>
                </div>
              </TooltipTrigger>
              <TooltipContent>
                <p>Turbulence</p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>

          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger asChild>
                <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
                  <AlertTriangle className="w-4 h-4 text-slate-500" />
                  <span className="font-mono text-xs text-slate-700 truncate">{forecast.mountain_wave}</span>
                </div>
              </TooltipTrigger>
              <TooltipContent>
                <p>Mountain Wave Activity</p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>
        </div>
      </div>
    </div>
  );
};

// Loading skeleton
const ForecastSkeleton = () => (
  <div className="forecast-card p-0 overflow-hidden">
    <div className="h-2 skeleton"></div>
    <div className="p-5">
      <div className="flex justify-between mb-4">
        <div>
          <div className="h-6 w-24 skeleton mb-2"></div>
          <div className="h-4 w-20 skeleton"></div>
        </div>
        <div className="h-6 w-16 skeleton"></div>
      </div>
      <div className="h-20 skeleton mb-4"></div>
      <div className="h-4 w-full skeleton mb-4"></div>
      <div className="h-32 skeleton"></div>
    </div>
  </div>
);

// Main App Component
function App() {
  const [regions, setRegions] = useState([]);
  const [selectedRegion, setSelectedRegion] = useState("front_range");
  const [forecast, setForecast] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  // Fetch regions
  useEffect(() => {
    const fetchRegions = async () => {
      try {
        const response = await axios.get(`${API}/regions`);
        setRegions(response.data.regions);
      } catch (e) {
        console.error("Error fetching regions:", e);
        setError("Failed to load regions");
      }
    };
    fetchRegions();
  }, []);

  // Fetch forecast for selected region
  useEffect(() => {
    const fetchForecast = async () => {
      if (!selectedRegion) return;
      
      setLoading(true);
      setError(null);
      
      try {
        const response = await axios.get(`${API}/forecast/${selectedRegion}`);
        setForecast(response.data);
        setLastUpdated(new Date().toLocaleTimeString());
      } catch (e) {
        console.error("Error fetching forecast:", e);
        setError("Failed to load forecast data");
      } finally {
        setLoading(false);
      }
    };
    fetchForecast();
  }, [selectedRegion]);

  const handleRefresh = async () => {
    setLoading(true);
    try {
      const response = await axios.get(`${API}/forecast/${selectedRegion}`);
      setForecast(response.data);
      setLastUpdated(new Date().toLocaleTimeString());
    } catch (e) {
      setError("Failed to refresh data");
    } finally {
      setLoading(false);
    }
  };

  const currentRegion = regions.find(r => r.id === selectedRegion);

  return (
    <div className="alpine-container min-h-screen bg-topo">
      {/* Header */}
      <header className="alpine-header sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            {/* Logo */}
            <div className="flex items-center gap-3">
              <div className="flex items-center justify-center w-10 h-10 bg-slate-900">
                <Mountain className="w-6 h-6 text-white" />
              </div>
              <div>
                <h1 className="font-heading font-bold text-xl text-slate-900 uppercase tracking-tight">
                  Alpine Day
                </h1>
                <p className="font-mono text-xs text-slate-500 -mt-1">
                  Colorado Mountain Flying Forecast
                </p>
              </div>
            </div>

            {/* Region Selector */}
            <div className="flex items-center gap-4">
              <Select 
                value={selectedRegion} 
                onValueChange={setSelectedRegion}
              >
                <SelectTrigger 
                  data-testid="region-selector" 
                  className="w-[220px] bg-white border-slate-200 rounded-sm font-body"
                >
                  <SelectValue placeholder="Select Region" />
                </SelectTrigger>
                <SelectContent>
                  {regions.map((region) => (
                    <SelectItem 
                      key={region.id} 
                      value={region.id}
                      data-testid={`region-option-${region.id}`}
                    >
                      {region.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <button
                data-testid="refresh-button"
                onClick={handleRefresh}
                disabled={loading}
                className="flex items-center justify-center w-10 h-10 bg-slate-900 text-white hover:bg-slate-800 transition-colors duration-200 disabled:opacity-50"
              >
                <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Region Info Banner */}
        {currentRegion && (
          <div className="bg-white border border-slate-200 p-6 mb-8 opacity-0 animate-fade-in">
            <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
              <div>
                <div className="flex items-center gap-2 mb-2">
                  <Plane className="w-5 h-5 text-[#0369A1]" />
                  <h2 className="font-heading font-semibold text-2xl text-slate-900 uppercase tracking-tight">
                    {currentRegion.name}
                  </h2>
                </div>
                <p className="font-body text-slate-600">{currentRegion.description}</p>
              </div>
              <div className="flex items-center gap-6">
                <div className="text-right">
                  <p className="data-label">Peak Elevation</p>
                  <p className="font-mono text-xl font-medium text-slate-900">
                    {currentRegion.elevation_ft?.toLocaleString()}' MSL
                  </p>
                </div>
                {lastUpdated && (
                  <div className="text-right">
                    <p className="data-label">Last Updated</p>
                    <p className="font-mono text-sm text-slate-700">{lastUpdated}</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Safety Legend */}
        <div className="flex flex-wrap items-center gap-4 mb-6">
          <span className="font-heading font-semibold text-sm text-slate-700 uppercase tracking-wider">
            Safety Status:
          </span>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-[#059669]"></div>
            <span className="font-mono text-xs text-slate-600">GO - Favorable conditions</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-[#D97706]"></div>
            <span className="font-mono text-xs text-slate-600">CAUTION - Marginal conditions</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-[#DC2626]"></div>
            <span className="font-mono text-xs text-slate-600">NO-GO - Not recommended</span>
          </div>
        </div>

        {/* Error State */}
        {error && (
          <div className="bg-red-50 border border-red-200 p-4 mb-6">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-red-600" />
              <p className="font-body text-red-800">{error}</p>
            </div>
          </div>
        )}

        {/* 5-Day Forecast Grid */}
        <div data-testid="forecast-grid" className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6">
          {loading ? (
            // Loading skeletons
            Array(5).fill(0).map((_, idx) => <ForecastSkeleton key={idx} />)
          ) : forecast?.forecasts ? (
            // Actual forecast cards
            forecast.forecasts.map((day, idx) => (
              <ForecastDayCard key={day.date} forecast={day} index={idx} />
            ))
          ) : null}
        </div>

        {/* Footer Info */}
        <div className="mt-12 pt-6 border-t border-slate-200">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div>
              <p className="font-body text-sm text-slate-500">
                Data sourced from NCEP/NOAA GFS models and Aviation Weather Center.
              </p>
              <p className="font-body text-xs text-slate-400 mt-1">
                Altitude levels: 9,000' • 12,000' • 15,000' • 18,000' MSL
              </p>
            </div>
            <div className="text-right">
              <p className="font-mono text-xs text-slate-400">
                Wind thresholds: Safe &lt;25kts • Caution 25-35kts • No-Go &gt;35kts
              </p>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
