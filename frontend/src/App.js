import { useState, useEffect } from "react";
import "@/App.css";
import axios from "axios";
import { Mountain, CloudSun, Eye, Waves, AlertTriangle, RefreshCw, Plane } from "lucide-react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = BACKEND_URL + "/api";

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

  function getStatusColors(status) {
    if (status === "safe") return { bar: "bg-[#059669]", box: "bg-[#ECFDF5] border-[#10B981]", badge: "bg-[#ECFDF5] text-[#065F46] border-[#10B981]", label: "GO" };
    if (status === "danger") return { bar: "bg-[#DC2626]", box: "bg-[#FEF2F2] border-[#EF4444]", badge: "bg-[#FEF2F2] text-[#991B1B] border-[#EF4444]", label: "NO-GO" };
    return { bar: "bg-[#D97706]", box: "bg-[#FFFBEB] border-[#F59E0B]", badge: "bg-[#FFFBEB] text-[#92400E] border-[#F59E0B]", label: "CAUTION" };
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
                <SelectContent>
                  {regions.map(function(region) {
                    return <SelectItem key={region.id} value={region.id}>{region.name}</SelectItem>;
                  })}
                </SelectContent>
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
          {loading && [0,1,2,3,4].map(function(i) {
            return (
              <div key={i} className="bg-white border border-slate-200 overflow-hidden">
                <div className="h-2 bg-slate-200 animate-pulse"></div>
                <div className="p-5">
                  <div className="h-6 w-24 bg-slate-200 animate-pulse rounded mb-4"></div>
                  <div className="h-20 bg-slate-200 animate-pulse rounded mb-4"></div>
                  <div className="h-32 bg-slate-200 animate-pulse rounded"></div>
                </div>
              </div>
            );
          })}
          
          {!loading && forecast && forecast.forecasts && forecast.forecasts.map(function(day, idx) {
            const colors = getStatusColors(day.status);
            const isToday = idx === 0;
            return (
              <div key={day.date} data-testid={"forecast-card-" + idx} className="bg-white border border-slate-200 overflow-hidden hover:border-slate-300 transition-colors">
                <div className={"h-2 " + colors.bar}></div>
                <div className="p-5">
                  <div className="flex items-center justify-between mb-4">
                    <div>
                      <h3 className="font-heading font-semibold text-lg text-slate-900 uppercase">{isToday ? "Today" : day.day_name}</h3>
                      <p className="font-mono text-xs text-slate-500">{day.date}</p>
                    </div>
                    <span className={"inline-flex items-center px-3 py-1 text-xs font-semibold uppercase tracking-wider border " + colors.badge}>
                      {colors.label}
                    </span>
                  </div>

                  <div className={"p-3 mb-4 border " + colors.box}>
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
                      <div className="px-3">
                        {day.winds.map(function(w, wi) {
                          return (
                            <div key={wi} className="grid grid-cols-4 gap-4 py-2 border-b border-slate-100 last:border-b-0">
                              <span className="font-mono text-xs bg-slate-100 px-2 py-1">{w.altitude_ft.toLocaleString()}'</span>
                              <span className="font-mono text-sm">{w.wind_direction_deg}°</span>
                              <span className="font-mono text-sm font-medium">{w.wind_speed_kts} kts</span>
                              <span className="font-mono text-sm">{w.temperature_c}°C</span>
                            </div>
                          );
                        })}
                      </div>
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
          })}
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
