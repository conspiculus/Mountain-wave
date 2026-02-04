import { useState, useEffect } from "react";
import axios from "axios";

const API = process.env.REACT_APP_BACKEND_URL + "/api";

export default function App() {
  const [data, setData] = useState(null);
  const [station, setStation] = useState("avg");

  useEffect(() => {
    axios.get(API + "/forecast/front_range").then(r => setData(r.data));
  }, []);

  if (!data) return <div className="p-8">Loading...</div>;

  const f = data.forecast;
  const winds = station === "avg" ? f.winds : (f.station_winds.find(s => s.station_id === station) || {}).winds || f.winds;

  return (
    <div className="min-h-screen bg-slate-100 p-4">
      <div className="max-w-3xl mx-auto space-y-4">
        <div className="bg-white p-6 border">
          <h1 className="text-2xl font-bold mb-2">Front Range - Today</h1>
          <p className="text-gray-600">{f.date} • Valid {f.valid_time}</p>
          <div className="mt-4 p-4 bg-blue-50 border border-blue-200">
            <p className="text-sm text-gray-500">14,000ft Winds</p>
            <p className="text-3xl font-bold">{f.avg_wind_speed} kts from {f.avg_wind_direction}°</p>
          </div>
          <p className="mt-4">{f.status_reason}</p>
        </div>

        <div className="bg-white p-6 border">
          <h2 className="text-xl font-bold mb-4">Winds Aloft</h2>
          <div className="flex gap-2 mb-4">
            <button onClick={() => setStation("avg")} className={station === "avg" ? "px-3 py-1 bg-black text-white" : "px-3 py-1 bg-gray-200"}>Avg</button>
            <button onClick={() => setStation("DEN")} className={station === "DEN" ? "px-3 py-1 bg-black text-white" : "px-3 py-1 bg-gray-200"}>DEN</button>
            <button onClick={() => setStation("PUB")} className={station === "PUB" ? "px-3 py-1 bg-black text-white" : "px-3 py-1 bg-gray-200"}>PUB</button>
          </div>
          <table className="w-full text-left">
            <thead><tr className="border-b"><th className="p-2">Alt</th><th className="p-2">Dir</th><th className="p-2">Spd</th><th className="p-2">Tmp</th></tr></thead>
            <tbody>
              {winds.map((w,i) => <tr key={i} className="border-b"><td className="p-2">{w.altitude_ft}'</td><td className="p-2">{w.wind_direction_deg}°</td><td className="p-2">{w.wind_speed_kts}kt</td><td className="p-2">{w.temperature_c}°</td></tr>)}
            </tbody>
          </table>
        </div>

        <div className="bg-white p-6 border">
          <h2 className="text-xl font-bold mb-4">Raw Data</h2>
          <pre className="bg-gray-900 text-gray-100 p-4 text-xs overflow-auto">{data.raw_data}</pre>
        </div>
      </div>
    </div>
  );
}
