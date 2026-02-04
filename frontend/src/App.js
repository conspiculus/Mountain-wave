import { useState, useEffect } from "react";
import "@/App.css";
import axios from "axios";
import { 
  Mountain, 
  Wind, 
  Compass, 
  CloudSun, 
  Eye, 
  Waves, 
  AlertTriangle,
  RefreshCw,
  Plane
} from "lucide-react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Status badge component
const StatusBadge = ({ status }) => {
  const configs = {
    safe: { bg: "bg-[#ECFDF5]", text: "text-[#065F46]", border: "border-[#10B981]", label: "GO" },
    caution: { bg: "bg-[#FFFBEB]", text: "text-[#92400E]", border: "border-[#F59E0B]", label: "CAUTION" },
    danger: { bg: "bg-[#FEF2F2]", text: "text-[#991B1B]", border: "border-[#EF4444]", label: "NO-GO" }
  };
  const c = configs[status] || configs.caution;
  return (
    <span data-testid={`status-badge-${status}`} className={`inline-flex items-center px-3 py-1 text-xs font-semibold uppercase tracking-wider ${c.bg} ${c.text} border ${c.border}`}>
      {c.label}
    </span>
  );
};

// Wind row component
const WindRow = ({ wind }) => (
  <div className="grid grid-cols-4 gap-4 py-2 border-b border-slate-100 last:border-b-0">
    <span className="font-mono text-xs bg-slate-100 px-2 py-1">{wind.altitude_ft.toLocaleString()}'</span>
    <span className="font-mono text-sm">{wind.wind_direction_deg}°</span>
    <span className="font-mono text-sm font-medium">{wind.wind_speed_kts} kts</span>
    <span className="font-mono text-sm">{wind.temperature_c}°C</span>
  </div>
);

// Forecast card component
const ForecastCard = ({ forecast, index }) => {
  const isToday = index === 0;
  const colors = {
    safe: { bg: "bg-[#ECFDF5]", border: "border-[#10B981]", bar: "bg-[#059669]" },
    caution: { bg: "bg-[#FFFBEB]", border: "border-[#F59E0B]", bar: "bg-[#D97706]" },
    danger: { bg: "bg-[#FEF2F2]", border: "border-[#EF4444]", bar: "bg-[#DC2626]" }
  };
  const c = colors[forecast.status] || colors.caution;

  return (
    <div data-testid={`forecast-card-${index}`} className="bg-white border border-slate-200 overflow-hidden hover:border-slate-300 transition-colors">
      <div className={`h-2 ${c.bar}`}></div>
      <div className="p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="font-heading font-semibold text-lg text-slate-900 uppercase">{isToday ? "Today" : forecast.day_name}</h3>
            <p className="font-mono text-xs text-slate-500">{forecast.date}</p>
          </div>
          <StatusBadge status={forecast.status} />
        </div>

        <div className={`${c.bg} p-3 mb-4 border ${c.border}`}>
          <div className="flex items-center justify-between">
            <div>
              <p className="font-mono text-xs uppercase text-slate-500 mb-1">Max Wind</p>
              <p className="font-mono text-2xl font-medium text-slate-900">{forecast.max_wind_speed} <span className="text-sm">kts</span></p>
            </div>
            {forecast.max_gust_speed && (
              <div className="text-right">
                <p className="font-mono text-xs uppercase text-slate-500 mb-1">Gusts</p>
                <p className="font-mono text-lg font-medium text-slate-700">{forecast.max_gust_speed} kts</p>
              </div>
            )}
          </div>
        </div>

        <p className="text-sm text-slate-600 mb-4">{forecast.status_reason}</p>

        <div className="mb-4">
          <p className="font-mono text-xs uppercase text-slate-500 mb-2">Winds Aloft</p>
          <div className="bg-slate-50 border border-slate-200">
            <div className="grid grid-cols-4 gap-4 px-3 py-2 border-b border-slate-200 bg-slate-100">
              <span className="font-mono text-xs uppercase text-slate-500">Alt</span>
              <span className="font-mono text-xs uppercase text-slate-500">Dir</span>
              <span className="font-mono text-xs uppercase text-slate-500">Speed</span>
              <span className="font-mono text-xs uppercase text-slate-500">Temp</span>
            </div>
            <div className="px-3">
              {forecast.winds.map((wind, idx) => <WindRow key={idx} wind={wind} />)}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
            <CloudSun className="w-4 h-4 text-slate-500" />
            <span className="font-mono text-xs text-slate-700 truncate">{forecast.cloud_cover}</span>
          </div>
          <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
            <Eye className="w-4 h-4 text-slate-500" />
            <span className="font-mono text-xs text-slate-700 truncate">{forecast.visibility}</span>
          </div>
          <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
            <Waves className="w-4 h-4 text-slate-500" />
            <span className="font-mono text-xs text-slate-700 truncate">{forecast.turbulence}</span>
          </div>
          <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
            <AlertTriangle className="w-4 h-4 text-slate-500" />
            <span className="font-mono text-xs text-slate-700 truncate">{forecast.mountain_wave}</span>
          </div>
        </div>
      </div>
    </div>
  );
};

// Loading skeleton
const Skeleton = () => (
  <div className="bg-white border border-slate-200 overflow-hidden">
    <div className="h-2 bg-slate-200 animate-pulse"></div>
    <div className="p-5">
      <div className="flex justify-between mb-4">
        <div className="h-6 w-24 bg-slate-200 animate-pulse"></div>
        <div className="h-6 w-16 bg-slate-200 animate-pulse"></div>
      </div>
      <div className="h-20 bg-slate-200 animate-pulse mb-4"></div>
      <div className="h-32 bg-slate-200 animate-pulse"></div>
    </div>
  </div>
);

function App() {
  const [regions, setRegions] = useState([]);
  const [selectedRegion, setSelectedRegion] = useState("front_range");
  const [forecast, setForecast] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  useEffect(() => {
    axios.get(`${API}/regions`)
      .then(res => setRegions(res.data.regions))
      .catch(e => setError("Failed to load regions"));
  }, []);

  useEffect(() => {
    if (!selectedRegion) return;
    setLoading(true);
    setError(null);
    axios.get(`${API}/forecast/${selectedRegion}`)
      .then(res => {
        setForecast(res.data);
        setLastUpdated(new Date().toLocaleTimeString());
      })
      .catch(e => setError("Failed to load forecast"))
      .finally(() => setLoading(false));
  }, [selectedRegion]);

  const handleRefresh = () => {
    setLoading(true);
    axios.get(`${API}/forecast/${selectedRegion}`)
      .then(res => {
        setForecast(res.data);
        setLastUpdated(new Date().toLocaleTimeString());
      })
      .catch(e => setError("Failed to refresh"))
      .finally(() => setLoading(false));
  };

  const currentRegion = regions.find(r => r.id === selectedRegion);

  return (
    <div className="min-h-screen bg-[#F8FAFC]">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-50 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-3">
              <div className="flex items-center justify-center w-10 h-10 bg-slate-900">
                <Mountain className="w-6 h-6 text-white" />
              </div>
              <div>
                <h1 className="font-heading font-bold text-xl text-slate-900 uppercase tracking-tight">Alpine Day</h1>
                <p className="font-mono text-xs text-slate-500 -mt-1">Colorado Mountain Flying Forecast</p>
              </div>
            </div>

            <div className="flex items-center gap-4">
              <Select value={selectedRegion} onValueChange={setSelectedRegion}>
                <SelectTrigger data-testid="region-selector" className="w-[220px] bg-white border-slate-200">
                  <SelectValue placeholder="Select Region" />
                </SelectTrigger>
                <SelectContent>
                  {regions.map(region => (
                    <SelectItem key={region.id} value={region.id} data-testid={`region-option-${region.id}`}>
                      {region.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <button
                data-testid="refresh-button"
                onClick={handleRefresh}
                disabled={loading}
                className="flex items-center justify-center w-10 h-10 bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-50"
              >
                <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Main */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Region Banner */}
        {currentRegion && (
          <div className="bg-white border border-slate-200 p-6 mb-8">
            <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
              <div>
                <div className="flex items-center gap-2 mb-2">
                  <Plane className="w-5 h-5 text-sky-700" />
                  <h2 className="font-heading font-semibold text-2xl text-slate-900 uppercase">{currentRegion.name}</h2>
                </div>
                <p className="text-slate-600">{currentRegion.description}</p>
              </div>
              <div className="flex items-center gap-6">
                <div className="text-right">
                  <p className="font-mono text-xs uppercase text-slate-500">Peak Elevation</p>
                  <p className="font-mono text-xl font-medium text-slate-900">{currentRegion.elevation_ft?.toLocaleString()}' MSL</p>
                </div>
                {lastUpdated && (
                  <div className="text-right">
                    <p className="font-mono text-xs uppercase text-slate-500">Last Updated</p>
                    <p className="font-mono text-sm text-slate-700">{lastUpdated}</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Legend */}
        <div className="flex flex-wrap items-center gap-4 mb-6">
          <span className="font-heading font-semibold text-sm text-slate-700 uppercase">Safety Status:</span>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-[#059669]"></div>
            <span className="font-mono text-xs text-slate-600">GO - Favorable</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-[#D97706]"></div>
            <span className="font-mono text-xs text-slate-600">CAUTION - Marginal</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-[#DC2626]"></div>
            <span className="font-mono text-xs text-slate-600">NO-GO - Not recommended</span>
          </div>
        </div>

        {/* Error */}
        {error && (
          <div className="bg-red-50 border border-red-200 p-4 mb-6">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-red-600" />
              <p className="text-red-800">{error}</p>
            </div>
          </div>
        )}

        {/* Forecast Grid */}
        <div data-testid="forecast-grid" className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6">
          {loading ? (
            [0,1,2,3,4].map(i => <Skeleton key={i} />)
          ) : forecast?.forecasts?.map((day, idx) => (
            <ForecastCard key={day.date} forecast={day} index={idx} />
          ))}
        </div>

        {/* Footer */}
        <div className="mt-12 pt-6 border-t border-slate-200">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div>
              <p className="text-sm text-slate-500">Data sourced from NCEP/NOAA GFS models and Aviation Weather Center.</p>
              <p className="text-xs text-slate-400 mt-1">Altitude levels: 9,000' • 12,000' • 15,000' • 18,000' MSL</p>
            </div>
            <p className="font-mono text-xs text-slate-400">Wind thresholds: Safe &lt;25kts • Caution 25-35kts • No-Go &gt;35kts</p>
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
