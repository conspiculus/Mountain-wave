import { useState, useEffect } from "react";
import "@/App.css";
import axios from "axios";
import { Mountain, RefreshCw, AlertTriangle, Wind } from "lucide-react";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

function App() {
  const [forecast, setForecast] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedStation, setSelectedStation] = useState("avg");

  const fetchForecast = () => {
    setLoading(true);
    setError(null);
    axios.get(`${BACKEND_URL}/api/forecast/front_range`)
      .then(res => setForecast(res.data))
      .catch(() => setError("Failed to load forecast"))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchForecast(); }, []);

  const getStatusColor = (status) => {
    if (status === "safe") return "bg-emerald-600";
    if (status === "danger") return "bg-red-600";
    return "bg-amber-500";
  };

  const getBoxStyle = (status) => {
    if (status === "safe") return "bg-emerald-50 border-emerald-400";
    if (status === "danger") return "bg-red-50 border-red-400";
    return "bg-amber-50 border-amber-400";
  };

  const getDisplayWinds = () => {
    if (!forecast) return [];
    if (selectedStation === "avg") return forecast.forecast.winds;
    const sw = forecast.forecast.station_winds.find(s => s.station_id === selectedStation);
    return sw ? sw.winds : forecast.forecast.winds;
  };

  const getRawLine = () => {
    if (!forecast || selectedStation === "avg") return null;
    const sw = forecast.forecast.station_winds.find(s => s.station_id === selectedStation);
    return sw ? sw.raw_line : null;
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50 p-8">
        <div className="max-w-4xl mx-auto bg-white border border-slate-200 p-8">
          <div className="animate-pulse space-y-4">
            <div className="h-8 bg-slate-200 rounded w-1/3"></div>
            <div className="h-32 bg-slate-200 rounded"></div>
          </div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-slate-50 p-8">
        <div className="max-w-4xl mx-auto bg-red-50 border border-red-200 p-4">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 text-red-600" />
            <p className="text-red-800">{error}</p>
          </div>
        </div>
      </div>
    );
  }

  const f = forecast.forecast;
  const displayWinds = getDisplayWinds();
  const rawLine = getRawLine();

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-50 shadow-sm">
        <div className="max-w-4xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-slate-900 flex items-center justify-center">
              <Mountain className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="font-bold text-xl text-slate-900 uppercase">Alpine Day</h1>
              <p className="font-mono text-xs text-slate-500">Front Range Mountain Flying</p>
            </div>
          </div>
          <button onClick={fetchForecast} className="flex items-center gap-2 px-4 py-2 bg-slate-900 text-white text-sm">
            <RefreshCw className="w-4 h-4" /> Refresh
          </button>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 py-8 space-y-6">
        <div className="bg-white border border-slate-200 overflow-hidden">
          <div className={`h-2 ${getStatusColor(f.status)}`}></div>
          <div className="p-6">
            <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">
              <div>
                <h2 className="font-bold text-2xl text-slate-900 uppercase mb-1">Today's Forecast</h2>
                <p className="font-mono text-sm text-slate-500">{f.date} • Valid {f.valid_time} • For use {f.use_time}</p>
                <p className="font-mono text-xs text-slate-400 mt-1">Data based on {f.data_time}</p>
              </div>
              <div className={`${getBoxStyle(f.status)} border p-4 text-center min-w-[200px]`}>
                <p className="font-mono text-xs uppercase text-slate-500 mb-1">Mountain Top Winds (14,000')</p>
                <p className="font-mono text-3xl font-bold text-slate-900">{f.avg_wind_speed} <span className="text-lg">kts</span></p>
                <p className="font-mono text-lg text-slate-700">from {f.avg_wind_direction}°</p>
              </div>
            </div>
            <div className="mt-4 p-3 bg-slate-50 border border-slate-200">
              <p className="text-slate-700">{f.status_reason}</p>
              <p className="font-mono text-sm text-slate-500 mt-1">Mountain Wave: {f.mountain_wave}</p>
            </div>
          </div>
        </div>

        <div className="bg-white border border-slate-200 p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Wind className="w-5 h-5 text-slate-600" />
              <h3 className="font-semibold text-lg text-slate-900 uppercase">Winds Aloft</h3>
            </div>
            <p className="font-mono text-xs text-slate-500">Stations: {forecast.stations.map(s => s.name).join(" • ")}</p>
          </div>

          <div className="flex gap-2 mb-4">
            <button 
              onClick={() => setSelectedStation("avg")} 
              className={`px-4 py-2 text-sm border ${selectedStation === "avg" ? "bg-slate-900 text-white border-slate-900" : "bg-white text-slate-700 border-slate-300"}`}
            >
              Average
            </button>
            {forecast.stations.map(station => (
              <button 
                key={station.id}
                onClick={() => setSelectedStation(station.id)} 
                className={`px-4 py-2 text-sm border ${selectedStation === station.id ? "bg-slate-900 text-white border-slate-900" : "bg-white text-slate-700 border-slate-300"}`}
              >
                {station.name} ({station.id})
              </button>
            ))}
          </div>

          <table className="w-full bg-slate-50 border border-slate-200">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-100">
                <th className="font-mono text-xs uppercase text-slate-500 text-left py-3 px-4">Altitude</th>
                <th className="font-mono text-xs uppercase text-slate-500 text-left py-3 px-4">Direction</th>
                <th className="font-mono text-xs uppercase text-slate-500 text-left py-3 px-4">Speed</th>
                <th className="font-mono text-xs uppercase text-slate-500 text-left py-3 px-4">Temp</th>
              </tr>
            </thead>
            <tbody>
              {displayWinds.map((w, idx) => (
                <tr key={idx} className="border-b border-slate-100 last:border-b-0">
                  <td className="py-3 px-4"><span className="font-mono text-sm font-medium bg-slate-200 px-2 py-1">{w.altitude_ft.toLocaleString()}' MSL</span></td>
                  <td className="font-mono text-base py-3 px-4">{w.wind_direction_deg}°</td>
                  <td className="font-mono text-base font-medium py-3 px-4">{w.wind_speed_kts} kts</td>
                  <td className="font-mono text-base py-3 px-4">{w.temperature_c !== null ? `${w.temperature_c}°C` : 'N/A'}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {rawLine && (
            <div className="mt-4">
              <p className="font-mono text-xs text-slate-500 mb-1">Raw FB Winds Line:</p>
              <code className="block bg-slate-800 text-slate-100 p-3 font-mono text-xs overflow-x-auto">{rawLine}</code>
            </div>
          )}
        </div>

        <div className="bg-white border border-slate-200 p-6">
          <h3 className="font-semibold text-lg text-slate-900 uppercase mb-4">Raw Data (for verification)</h3>
          <pre className="bg-slate-800 text-slate-100 p-4 font-mono text-xs overflow-x-auto whitespace-pre">{forecast.raw_data}</pre>
          <p className="font-mono text-xs text-slate-500 mt-3">Format: DDSS-TT where DD=direction/10, SS=speed in kts, TT=temperature in °C</p>
          <p className="font-mono text-xs text-slate-500">Example: 3418-04 = 340° at 18kts, -4°C</p>
        </div>

        <div className="bg-white border border-slate-200 p-6">
          <h3 className="font-semibold text-sm text-slate-700 uppercase mb-3">Mountain Wave Risk Legend</h3>
          <div className="flex flex-wrap gap-6">
            <div className="flex items-center gap-2">
              <div className="w-4 h-4 bg-emerald-600"></div>
              <span className="font-mono text-sm text-slate-600">Safe - Light winds or non-westerly</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-4 h-4 bg-amber-500"></div>
              <span className="font-mono text-sm text-slate-600">Caution - 20-30kts near west</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-4 h-4 bg-red-600"></div>
              <span className="font-mono text-sm text-slate-600">Danger - &gt;30kts from west</span>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
