import { useState, useEffect } from "react";
import "@/App.css";
import axios from "axios";
import { Mountain, RefreshCw, Plane, AlertTriangle, CloudSun, Eye, Waves } from "lucide-react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

function App() {
  const [regions, setRegions] = useState([]);
  const [selectedRegion, setSelectedRegion] = useState("front_range");
  const [forecast, setForecast] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  useEffect(() => {
    axios.get(`${BACKEND_URL}/api/regions`)
      .then(res => setRegions(res.data.regions))
      .catch(() => setError("Failed to load regions"));
  }, []);

  useEffect(() => {
    if (!selectedRegion) return;
    setLoading(true);
    setError(null);
    axios.get(`${BACKEND_URL}/api/forecast/${selectedRegion}`)
      .then(res => {
        setForecast(res.data);
        setLastUpdated(new Date().toLocaleTimeString());
      })
      .catch(() => setError("Failed to load forecast"))
      .finally(() => setLoading(false));
  }, [selectedRegion]);

  const handleRefresh = () => {
    setLoading(true);
    axios.get(`${BACKEND_URL}/api/forecast/${selectedRegion}`)
      .then(res => {
        setForecast(res.data);
        setLastUpdated(new Date().toLocaleTimeString());
      })
      .catch(() => setError("Failed to refresh"))
      .finally(() => setLoading(false));
  };

  const currentRegion = regions.find(r => r.id === selectedRegion);

  const getStatusStyle = (status) => {
    if (status === "safe") return { bar: "bg-emerald-600", box: "bg-emerald-50 border-emerald-400", badge: "bg-emerald-50 text-emerald-800 border-emerald-400", label: "GO" };
    if (status === "danger") return { bar: "bg-red-600", box: "bg-red-50 border-red-400", badge: "bg-red-50 text-red-800 border-red-400", label: "NO-GO" };
    return { bar: "bg-amber-500", box: "bg-amber-50 border-amber-400", badge: "bg-amber-50 text-amber-800 border-amber-400", label: "CAUTION" };
  };

  const renderSkeleton = () => {
    const skeletons = [];
    for (let i = 0; i < 5; i++) {
      skeletons.push(
        <div key={i} className="bg-white border border-slate-200 overflow-hidden">
          <div className="h-2 bg-slate-200 animate-pulse"></div>
          <div className="p-5 space-y-4">
            <div className="h-6 w-24 bg-slate-200 animate-pulse rounded"></div>
            <div className="h-20 bg-slate-200 animate-pulse rounded"></div>
            <div className="h-32 bg-slate-200 animate-pulse rounded"></div>
          </div>
        </div>
      );
    }
    return skeletons;
  };

  const renderForecasts = () => {
    if (!forecast || !forecast.forecasts) return null;
    
    const cards = [];
    for (let idx = 0; idx < forecast.forecasts.length; idx++) {
      const day = forecast.forecasts[idx];
      const style = getStatusStyle(day.status);
      const isToday = idx === 0;
      
      const windRows = [];
      for (let wi = 0; wi < day.winds.length; wi++) {
        const w = day.winds[wi];
        windRows.push(
          <div key={wi} className="grid grid-cols-4 gap-4 py-2 border-b border-slate-100 last:border-b-0">
            <span className="font-mono text-xs bg-slate-100 px-2 py-1">{w.altitude_ft.toLocaleString()}'</span>
            <span className="font-mono text-sm">{w.wind_direction_deg}°</span>
            <span className="font-mono text-sm font-medium">{w.wind_speed_kts} kts</span>
            <span className="font-mono text-sm">{w.temperature_c}°C</span>
          </div>
        );
      }

      cards.push(
        <div key={day.date} data-testid={`forecast-card-${idx}`} className="bg-white border border-slate-200 overflow-hidden hover:border-slate-300 transition-colors duration-200">
          <div className={`h-2 ${style.bar}`}></div>
          <div className="p-5">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="font-heading font-semibold text-lg text-slate-900 uppercase">{isToday ? "Today" : day.day_name}</h3>
                <p className="font-mono text-xs text-slate-500">{day.date}</p>
              </div>
              <span className={`inline-flex items-center px-3 py-1 text-xs font-semibold uppercase tracking-wider border ${style.badge}`}>
                {style.label}
              </span>
            </div>

            <div className={`p-3 mb-4 border ${style.box}`}>
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-mono text-xs uppercase text-slate-500 mb-1">Max Wind</p>
                  <p className="font-mono text-2xl font-medium text-slate-900">{day.max_wind_speed} <span className="text-sm">kts</span></p>
                </div>
                {day.max_gust_speed && (
                  <div className="text-right">
                    <p className="font-mono text-xs uppercase text-slate-500 mb-1">Gusts</p>
                    <p className="font-mono text-lg font-medium text-slate-700">{day.max_gust_speed} kts</p>
                  </div>
                )}
              </div>
            </div>

            <p className="text-sm text-slate-600 mb-4">{day.status_reason}</p>

            <div className="mb-4">
              <p className="font-mono text-xs uppercase text-slate-500 mb-2">Winds Aloft</p>
              <div className="bg-slate-50 border border-slate-200">
                <div className="grid grid-cols-4 gap-4 px-3 py-2 border-b border-slate-200 bg-slate-100">
                  <span className="font-mono text-xs uppercase text-slate-500">Alt</span>
                  <span className="font-mono text-xs uppercase text-slate-500">Dir</span>
                  <span className="font-mono text-xs uppercase text-slate-500">Speed</span>
                  <span className="font-mono text-xs uppercase text-slate-500">Temp</span>
                </div>
                <div className="px-3">{windRows}</div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
                <CloudSun className="w-4 h-4 text-slate-500" />
                <span className="font-mono text-xs text-slate-700 truncate">{day.cloud_cover}</span>
              </div>
              <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
                <Eye className="w-4 h-4 text-slate-500" />
                <span className="font-mono text-xs text-slate-700 truncate">{day.visibility}</span>
              </div>
              <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
                <Waves className="w-4 h-4 text-slate-500" />
                <span className="font-mono text-xs text-slate-700 truncate">{day.turbulence}</span>
              </div>
              <div className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-100">
                <AlertTriangle className="w-4 h-4 text-slate-500" />
                <span className="font-mono text-xs text-slate-700 truncate">{day.mountain_wave}</span>
              </div>
            </div>
          </div>
        </div>
      );
    }
    return cards;
  };

  return (
    <div className="min-h-screen bg-slate-50">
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
                    <SelectItem key={region.id} value={region.id}>{region.name}</SelectItem>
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
                  <p className="font-mono text-xl font-medium text-slate-900">{currentRegion.elevation_ft?.toLocaleString() || "N/A"}' MSL</p>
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
          <span className="font-heading font-semibold text-sm text-slate-700 uppercase">Mountain Wave Risk:</span>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-emerald-600"></div>
            <span className="font-mono text-xs text-slate-600">GO - Light winds or non-westerly</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-amber-500"></div>
            <span className="font-mono text-xs text-slate-600">CAUTION - 20-30kts from near west</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-red-600"></div>
            <span className="font-mono text-xs text-slate-600">NO-GO - &gt;30kts from west</span>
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
          {loading ? renderSkeleton() : renderForecasts()}
        </div>

        <div className="mt-12 pt-6 border-t border-slate-200">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div>
              <p className="text-sm text-slate-500">Mountain wave risk based on interpolated winds at 14,000ft MSL.</p>
              <p className="text-xs text-slate-400 mt-1">Altitude levels: 9,000' • 12,000' • 15,000' • 18,000' MSL (interpolated at 14,000')</p>
            </div>
            <p className="font-mono text-xs text-slate-400">Westerly winds (240°-300°) at 14,000ft: &lt;25kts GO • 20-30kts CAUTION • &gt;30kts NO-GO</p>
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
