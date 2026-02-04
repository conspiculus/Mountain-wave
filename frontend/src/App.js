import { useState, useEffect } from "react";
import "@/App.css";
import axios from "axios";
import { Mountain, RefreshCw, Plane, AlertTriangle, CloudSun, Eye, Waves } from "lucide-react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";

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
    if (status === "safe") return { bar: "bg-emerald-600", box: "bg-emerald-50 border-emerald-400" };
    if (status === "danger") return { bar: "bg-red-600", box: "bg-red-50 border-red-400" };
    return { bar: "bg-amber-500", box: "bg-amber-50 border-amber-400" };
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
      
      cards.push(
        <ForecastCard 
          key={day.date} 
          day={day} 
          idx={idx} 
          isToday={isToday} 
          style={style}
          stations={forecast.stations}
        />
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
                {currentRegion.stations && (
                  <p className="font-mono text-xs text-slate-500 mt-1">
                    Stations: {currentRegion.stations.map(s => s.name).join(" • ")}
                  </p>
                )}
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
            <span className="font-mono text-xs text-slate-600">Light winds or non-westerly</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-amber-500"></div>
            <span className="font-mono text-xs text-slate-600">20-30kts from near west</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 bg-red-600"></div>
            <span className="font-mono text-xs text-slate-600">&gt;30kts from west</span>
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
              <p className="text-sm text-slate-500">Mountain wave risk based on averaged winds at 14,000ft MSL from both stations.</p>
              <p className="text-xs text-slate-400 mt-1">Altitude levels: 9,000' • 12,000' • 15,000' • 18,000' MSL</p>
            </div>
            <p className="font-mono text-xs text-slate-400">Westerly winds (240°-300°) at 14,000ft: &lt;25kts safe • 20-30kts caution • &gt;30kts danger</p>
          </div>
        </div>
      </main>
    </div>
  );
}

// Separate ForecastCard component with station toggle
function ForecastCard({ day, idx, isToday, style, stations }) {
  const [selectedStation, setSelectedStation] = useState("avg");
  
  // Get the winds to display based on selection
  const getDisplayWinds = () => {
    if (selectedStation === "avg") {
      return day.winds;
    }
    const stationData = day.station_winds.find(sw => sw.station_id === selectedStation);
    return stationData ? stationData.winds : day.winds;
  };

  const displayWinds = getDisplayWinds();

  return (
    <div data-testid={`forecast-card-${idx}`} className="bg-white border border-slate-200 overflow-hidden hover:border-slate-300 transition-colors duration-200">
      <div className={`h-2 ${style.bar}`}></div>
      <div className="p-5">
        <div className="mb-4">
          <h3 className="font-heading font-semibold text-lg text-slate-900 uppercase">{isToday ? "Today" : day.day_name}</h3>
          <p className="font-mono text-xs text-slate-500">{day.date}</p>
        </div>

        <div className={`p-3 mb-4 border ${style.box}`}>
          <div className="flex items-center justify-between">
            <div>
              <p className="font-mono text-xs uppercase text-slate-500 mb-1">Avg Wind</p>
              <p className="font-mono text-2xl font-medium text-slate-900">{day.avg_wind_speed} <span className="text-sm">kts</span></p>
            </div>
            <div className="text-right">
              <p className="font-mono text-xs uppercase text-slate-500 mb-1">From</p>
              <p className="font-mono text-xl font-medium text-slate-700">{day.avg_wind_direction}°</p>
            </div>
          </div>
        </div>

        <p className="text-sm text-slate-600 mb-4">{day.status_reason}</p>

        <div className="mb-4">
          <div className="flex items-center justify-between mb-2">
            <p className="font-mono text-xs uppercase text-slate-500">Winds Aloft</p>
          </div>
          
          {/* Station Toggle */}
          <Tabs value={selectedStation} onValueChange={setSelectedStation} className="mb-2">
            <TabsList className="h-7 p-0.5 bg-slate-100 w-full">
              <TabsTrigger value="avg" className="text-xs h-6 flex-1 data-[state=active]:bg-white">Average</TabsTrigger>
              {stations && stations.map(station => (
                <TabsTrigger key={station.id} value={station.id} className="text-xs h-6 flex-1 data-[state=active]:bg-white">
                  {station.id}
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>

          <div className="bg-slate-50 border border-slate-200 overflow-x-auto">
            <table className="w-full min-w-[200px]">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-100">
                  <th className="font-mono text-xs uppercase text-slate-500 text-left py-2 px-2 w-[50px]">Alt</th>
                  <th className="font-mono text-xs uppercase text-slate-500 text-left py-2 px-2 w-[45px]">Dir</th>
                  <th className="font-mono text-xs uppercase text-slate-500 text-left py-2 px-2 w-[45px]">Spd</th>
                  <th className="font-mono text-xs uppercase text-slate-500 text-left py-2 px-2 w-[40px]">Tmp</th>
                </tr>
              </thead>
              <tbody>
                {displayWinds.map((w, wi) => (
                  <tr key={wi} className="border-b border-slate-100 last:border-b-0">
                    <td className="py-1.5 px-2"><span className="font-mono text-xs bg-slate-100 px-1 py-0.5">{(w.altitude_ft/1000).toFixed(0)}k'</span></td>
                    <td className="font-mono text-sm py-1.5 px-2">{w.wind_direction_deg}°</td>
                    <td className="font-mono text-sm font-medium py-1.5 px-2">{w.wind_speed_kts}</td>
                    <td className="font-mono text-sm py-1.5 px-2">{w.temperature_c}°</td>
                  </tr>
                ))}
              </tbody>
            </table>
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
}

export default App;
