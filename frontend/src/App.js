import { useState, useEffect } from "react";
import "@/App.css";
import axios from "axios";
import { Mountain, RefreshCw, AlertTriangle, Wind } from "lucide-react";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

function App() {
  const [forecast, setForecast] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchForecast = () => {
    setLoading(true);
    setError(null);
    axios.get(`${BACKEND_URL}/api/forecast/front_range`)
      .then(res => {
        setForecast(res.data);
      })
      .catch(() => setError("Failed to load forecast"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchForecast();
  }, []);

  const getStatusStyle = (status) => {
    if (status === "safe") return { bar: "bg-emerald-600", box: "bg-emerald-50 border-emerald-400" };
    if (status === "danger") return { bar: "bg-red-600", box: "bg-red-50 border-red-400" };
    return { bar: "bg-amber-500", box: "bg-amber-50 border-amber-400" };
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-50 shadow-sm">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-3">
              <div className="flex items-center justify-center w-10 h-10 bg-slate-900">
                <Mountain className="w-6 h-6 text-white" />
              </div>
              <div>
                <h1 className="font-heading font-bold text-xl text-slate-900 uppercase tracking-tight">Alpine Day</h1>
                <p className="font-mono text-xs text-slate-500 -mt-1">Front Range Mountain Flying</p>
              </div>
            </div>

            <button
              data-testid="refresh-button"
              onClick={fetchForecast}
              disabled={loading}
              className="flex items-center gap-2 px-4 py-2 bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-50 text-sm"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {error && (
          <div className="bg-red-50 border border-red-200 p-4 mb-6">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-red-600" />
              <p className="text-red-800">{error}</p>
            </div>
          </div>
        )}

        {loading && (
          <div className="bg-white border border-slate-200 p-8">
            <div className="animate-pulse space-y-4">
              <div className="h-8 bg-slate-200 rounded w-1/3"></div>
              <div className="h-32 bg-slate-200 rounded"></div>
              <div className="h-48 bg-slate-200 rounded"></div>
            </div>
          </div>
        )}

        {!loading && forecast && (
          <TodayForecast forecast={forecast} style={getStatusStyle(forecast.forecast.status)} />
        )}
      </main>
    </div>
  );
}

function TodayForecast({ forecast, style }) {
  const [selectedStation, setSelectedStation] = useState("avg");
  const f = forecast.forecast;

  const getDisplayWinds = () => {
    if (selectedStation === "avg") {
      return f.winds;
    }
    const stationData = f.station_winds.find(sw => sw.station_id === selectedStation);
    return stationData ? stationData.winds : f.winds;
  };

  const displayWinds = getDisplayWinds();

  return (
    <div className="space-y-6">
      {/* Header Card */}
      <div className="bg-white border border-slate-200 overflow-hidden">
        <div className={`h-2 ${style.bar}`}></div>
        <div className="p-6">
          <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">
            <div>
              <h2 className="font-heading font-bold text-2xl text-slate-900 uppercase mb-1">
                Today's Forecast
              </h2>
              <p className="font-mono text-sm text-slate-500">
                {f.date} • Valid {f.valid_time} • For use {f.use_time}
              </p>
              <p className="font-mono text-xs text-slate-400 mt-1">
                Data based on {f.data_time}
              </p>
            </div>
            <div className={`${style.box} border p-4 text-center min-w-[200px]`}>
              <p className="font-mono text-xs uppercase text-slate-500 mb-1">Mountain Top Winds (14,000')</p>
              <p className="font-mono text-3xl font-bold text-slate-900">
                {f.avg_wind_speed} <span className="text-lg">kts</span>
              </p>
              <p className="font-mono text-lg text-slate-700">
                from {f.avg_wind_direction}°
              </p>
            </div>
          </div>

          <div className="mt-4 p-3 bg-slate-50 border border-slate-200">
            <p className="text-slate-700">{f.status_reason}</p>
            <p className="font-mono text-sm text-slate-500 mt-1">Mountain Wave: {f.mountain_wave}</p>
          </div>
        </div>
      </div>

      {/* Winds Aloft Card */}
      <div className="bg-white border border-slate-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Wind className="w-5 h-5 text-slate-600" />
            <h3 className="font-heading font-semibold text-lg text-slate-900 uppercase">Winds Aloft</h3>
          </div>
          <p className="font-mono text-xs text-slate-500">
            Stations: {forecast.stations.map(s => s.name).join(" • ")}
          </p>
        </div>

        {/* Station Toggle */}
        <Tabs value={selectedStation} onValueChange={setSelectedStation} className="mb-4">
          <TabsList className="h-9 p-1 bg-slate-100">
            <TabsTrigger value="avg" className="text-sm px-4 data-[state=active]:bg-white">
              Average
            </TabsTrigger>
            {forecast.stations.map(station => (
              <TabsTrigger key={station.id} value={station.id} className="text-sm px-4 data-[state=active]:bg-white">
                {station.name} ({station.id})
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>

        {/* Winds Table */}
        <div className="bg-slate-50 border border-slate-200">
          <table className="w-full">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-100">
                <th className="font-mono text-xs uppercase text-slate-500 text-left py-3 px-4 w-1/4">Altitude</th>
                <th className="font-mono text-xs uppercase text-slate-500 text-left py-3 px-4 w-1/4">Direction</th>
                <th className="font-mono text-xs uppercase text-slate-500 text-left py-3 px-4 w-1/4">Speed</th>
                <th className="font-mono text-xs uppercase text-slate-500 text-left py-3 px-4 w-1/4">Temp</th>
              </tr>
            </thead>
            <tbody>
              {displayWinds.map((w, idx) => (
                <tr key={idx} className="border-b border-slate-100 last:border-b-0">
                  <td className="py-3 px-4">
                    <span className="font-mono text-sm font-medium bg-slate-200 px-2 py-1">
                      {w.altitude_ft.toLocaleString()}' MSL
                    </span>
                  </td>
                  <td className="font-mono text-base py-3 px-4">{w.wind_direction_deg}°</td>
                  <td className="font-mono text-base font-medium py-3 px-4">{w.wind_speed_kts} kts</td>
                  <td className="font-mono text-base py-3 px-4">{w.temperature_c !== null ? `${w.temperature_c}°C` : 'N/A'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Show raw data for selected station */}
        {selectedStation !== "avg" && (
          <div className="mt-4">
            <p className="font-mono text-xs text-slate-500 mb-1">Raw FB Winds Line:</p>
            <code className="block bg-slate-800 text-slate-100 p-3 font-mono text-xs overflow-x-auto">
              {f.station_winds.find(sw => sw.station_id === selectedStation)?.raw_line || "N/A"}
            </code>
          </div>
        )}
      </div>

      {/* Raw Data Card */}
      <div className="bg-white border border-slate-200 p-6">
        <h3 className="font-heading font-semibold text-lg text-slate-900 uppercase mb-4">Raw Data (for verification)</h3>
        <pre className="bg-slate-800 text-slate-100 p-4 font-mono text-xs overflow-x-auto whitespace-pre">
{forecast.raw_data}
        </pre>
        <p className="font-mono text-xs text-slate-500 mt-3">
          Format: DDSS-TT where DD=direction/10, SS=speed in kts, TT=temperature in °C
        </p>
        <p className="font-mono text-xs text-slate-500">
          Example: 3418-04 = 340° at 18kts, -4°C
        </p>
      </div>

      {/* Legend */}
      <div className="bg-white border border-slate-200 p-6">
        <h3 className="font-heading font-semibold text-sm text-slate-700 uppercase mb-3">Mountain Wave Risk Legend</h3>
        <div className="flex flex-wrap gap-6">
          <div className="flex items-center gap-2">
            <div className="w-4 h-4 bg-emerald-600"></div>
            <span className="font-mono text-sm text-slate-600">Safe - Light winds or non-westerly</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-4 h-4 bg-amber-500"></div>
            <span className="font-mono text-sm text-slate-600">Caution - 20-30kts from near west</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-4 h-4 bg-red-600"></div>
            <span className="font-mono text-sm text-slate-600">Danger - &gt;30kts from west</span>
          </div>
        </div>
        <p className="font-mono text-xs text-slate-400 mt-3">
          Mountain wave risk is calculated by interpolating winds at 14,000ft and checking if direction is within 30° of west (270°).
        </p>
      </div>
    </div>
  );
}

export default App;
