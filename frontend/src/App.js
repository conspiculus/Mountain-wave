import { useState, useEffect } from "react";
import "@/App.css";
import axios from "axios";
import { Mountain, Wind, CloudSun, Eye, Waves, AlertTriangle, RefreshCw, Plane } from "lucide-react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function StatusBadge({ status }) {
  if (status === "safe") {
    return <span data-testid="status-badge-safe" className="inline-flex items-center px-3 py-1 text-xs font-semibold uppercase tracking-wider bg-[#ECFDF5] text-[#065F46] border border-[#10B981]">GO</span>;
  }
  if (status === "danger") {
    return <span data-testid="status-badge-danger" className="inline-flex items-center px-3 py-1 text-xs font-semibold uppercase tracking-wider bg-[#FEF2F2] text-[#991B1B] border border-[#EF4444]">NO-GO</span>;
  }
  return <span data-testid="status-badge-caution" className="inline-flex items-center px-3 py-1 text-xs font-semibold uppercase tracking-wider bg-[#FFFBEB] text-[#92400E] border border-[#F59E0B]">CAUTION</span>;
}

function WindRow({ altitude, direction, speed, temp }) {
  return (
    <div className="grid grid-cols-4 gap-4 py-2 border-b border-slate-100 last:border-b-0">
      <span className="font-mono text-xs bg-slate-100 px-2 py-1">{altitude.toLocaleString()}'</span>
      <span className="font-mono text-sm">{direction}°</span>
      <span className="font-mono text-sm font-medium">{speed} kts</span>
      <span className="font-mono text-sm">{temp}°C</span>
    </div>
  );
}

function WindsTable({ winds }) {
  return (
    <div className="bg-slate-50 border border-slate-200">
      <div className="grid grid-cols-4 gap-4 px-3 py-2 border-b border-slate-200 bg-slate-100">
        <span className="font-mono text-xs uppercase text-slate-500">Alt</span>
        <span className="font-mono text-xs uppercase text-slate-500">Dir</span>
        <span className="font-mono text-xs uppercase text-slate-500">Speed</span>
        <span className="font-mono text-xs uppercase text-slate-500">Temp</span>
      </div>
      <div className="px-3">
        {winds.map(function(w, i) {
          return <WindRow key={i} altitude={w.altitude_ft} direction={w.wind_direction_deg} speed={w.wind_speed_kts} temp={w.temperature_c} />;
        })}
      </div>
    </div>
  );
}

function ForecastCard({ forecast, index }) {
  const isToday = index === 0;
  let barColor = "bg-[#D97706]";
  let boxBg = "bg-[#FFFBEB]";
  let boxBorder = "border-[#F59E0B]";
  
  if (forecast.status === "safe") {
    barColor = "bg-[#059669]";
    boxBg = "bg-[#ECFDF5]";
    boxBorder = "border-[#10B981]";
  } else if (forecast.status === "danger") {
    barColor = "bg-[#DC2626]";
    boxBg = "bg-[#FEF2F2]";
    boxBorder = "border-[#EF4444]";
  }

  return (
    <div data-testid={`forecast-card-${index}`} className="bg-white border border-slate-200 overflow-hidden hover:border-slate-300 transition-colors">
      <div className={`h-2 ${barColor}`}></div>
      <div className="p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="font-heading font-semibold text-lg text-slate-900 uppercase">{isToday ? "Today" : forecast.day_name}</h3>
            <p className="font-mono text-xs text-slate-500">{forecast.date}</p>
          </div>
          <StatusBadge status={forecast.status} />
        </div>

        <div className={`${boxBg} p-3 mb-4 border ${boxBorder}`}>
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
          <WindsTable winds={forecast.winds} />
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
}

function Skeleton() {
  return (
    <div className="bg-white border border-slate-200 overflow-hidden">
      <div className="h-2 bg-slate-200 animate-pulse"></div>
      <div className="p-5">
        <div className="flex justify-between mb-4">
          <div className="h-6 w-24 bg-slate-200 animate-pulse rounded"></div>
          <div className="h-6 w-16 bg-slate-200 animate-pulse rounded"></div>
        </div>
        <div className="h-20 bg-slate-200 animate-pulse rounded mb-4"></div>
        <div className="h-32 bg-slate-200 animate-pulse rounded"></div>
      </div>
    </div>
  );
}

function App() {
  const [regions, setRegions] = useState([]);
  const [selectedRegion, setSelectedRegion] = useState("front_range");
  const [forecast, setForecast] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  useEffect(function() {
    axios.get(API + "/regions")
      .then(function(res) { setRegions(res.data.regions); })
      .catch(function() { setError("Failed to load regions"); });
  }, []);

  useEffect(function() {
    if (!selectedRegion) return;
    setLoading(true);
    setError(null);
    axios.get(API + "/forecast/" + selectedRegion)
      .then(function(res) {
        setForecast(res.data);
        setLastUpdated(new Date().toLocaleTimeString());
      })
      .catch(function() { setError("Failed to load forecast"); })
      .finally(function() { setLoading(false); });
  }, [selectedRegion]);

  function handleRefresh() {
    setLoading(true);
    axios.get(API + "/forecast/" + selectedRegion)
      .then(function(res) {
        setForecast(res.data);
        setLastUpdated(new Date().toLocaleTimeString());
      })
      .catch(function() { setError("Failed to refresh"); })
      .finally(function() { setLoading(false); });
  }

  const currentRegion = regions.find(function(r) { return r.id === selectedRegion; });

  function renderForecasts() {
    if (loading) {
      return [0,1,2,3,4].map(function(i) { return <Skeleton key={i} />; });
    }
    if (forecast && forecast.forecasts) {
      return forecast.forecasts.map(function(day, idx) {
        return <ForecastCard key={day.date} forecast={day} index={idx} />;
      });
    }
    return null;
  }

  function renderRegionOptions() {
    return regions.map(function(region) {
      return <SelectItem key={region.id} value={region.id} data-testid={"region-option-" + region.id}>{region.name}</SelectItem>;
    });
  }

  return (
    <div className="min-h-screen bg-[#F8FAFC]">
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
                <SelectContent>{renderRegionOptions()}</SelectContent>
              </Select>

              <button
                data-testid="refresh-button"
                onClick={handleRefresh}
                disabled={loading}
                className="flex items-center justify-center w-10 h-10 bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-50"
              >
                <RefreshCw className={loading ? "w-5 h-5 animate-spin" : "w-5 h-5"} />
              </button>
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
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
                  <p className="font-mono text-xl font-medium text-slate-900">{currentRegion.elevation_ft ? currentRegion.elevation_ft.toLocaleString() : "N/A"}' MSL</p>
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

        {error && (
          <div className="bg-red-50 border border-red-200 p-4 mb-6">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-red-600" />
              <p className="text-red-800">{error}</p>
            </div>
          </div>
        )}

        <div data-testid="forecast-grid" className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6">
          {renderForecasts()}
        </div>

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
