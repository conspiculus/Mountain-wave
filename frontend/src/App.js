import { useState, useEffect } from "react";
import axios from "axios";

const API = process.env.REACT_APP_BACKEND_URL + "/api";

// Convert Zulu time to Mountain time (MDT/MST)
function zuluToMountain(zuluStr) {
  if (!zuluStr) return "";
  // Parse format like "041800Z" -> day 04, hour 18, minute 00
  var match = zuluStr.match(/(\d{2})(\d{2})(\d{2})Z/);
  if (!match) return zuluStr;
  
  var hour = parseInt(match[2], 10);
  
  // Determine if DST is in effect (roughly March-November)
  var now = new Date();
  var month = now.getMonth(); // 0-11
  var isDST = month >= 2 && month <= 10; // March (2) through November (10)
  
  var offset = isDST ? 6 : 7; // MDT = UTC-6, MST = UTC-7
  var localHour = hour - offset;
  
  if (localHour < 0) localHour += 24;
  if (localHour >= 24) localHour -= 24;
  
  var ampm = localHour >= 12 ? "PM" : "AM";
  var displayHour = localHour % 12;
  if (displayHour === 0) displayHour = 12;
  
  var tzName = isDST ? "MDT" : "MST";
  return displayHour + ":00 " + ampm + " " + tzName;
}

function getStatusColor(status) {
  if (status === "safe") return "bg-emerald-500";
  if (status === "danger") return "bg-red-500";
  return "bg-amber-500";
}

function getStatusBg(status) {
  if (status === "safe") return "bg-emerald-50 border-emerald-300";
  if (status === "danger") return "bg-red-50 border-red-300";
  return "bg-amber-50 border-amber-300";
}

function getStatusLabel(status) {
  if (status === "safe") return "GO";
  if (status === "danger") return "NO-GO";
  return "CAUTION";
}

export default function App() {
  var [regions, setRegions] = useState({});
  var [loading, setLoading] = useState(true);

  useEffect(function() {
    Promise.all([
      axios.get(API + "/forecast/front_range"),
      axios.get(API + "/forecast/central_mountains"),
      axios.get(API + "/forecast/san_juan")
    ]).then(function(results) {
      setRegions({
        front_range: results[0].data,
        central_mountains: results[1].data,
        san_juan: results[2].data
      });
      setLoading(false);
    });
  }, []);

  function refresh() {
    setLoading(true);
    Promise.all([
      axios.get(API + "/forecast/front_range"),
      axios.get(API + "/forecast/central_mountains"),
      axios.get(API + "/forecast/san_juan")
    ]).then(function(results) {
      setRegions({
        front_range: results[0].data,
        central_mountains: results[1].data,
        san_juan: results[2].data
      });
      setLoading(false);
    });
  }

  if (loading) {
    return <div className="min-h-screen bg-slate-100 p-8 text-center">Loading...</div>;
  }

  var firstRegion = regions.front_range;
  var f = firstRegion.forecast;

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-50 shadow-sm">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
          <div>
            <h1 className="font-bold text-xl text-slate-900 uppercase">Colorado Mountain Flying Forecast</h1>
            <p className="text-sm text-slate-500">{f.date} • Valid {zuluToMountain(f.valid_time)} ({f.valid_time})</p>
          </div>
          <button onClick={refresh} className="px-4 py-2 bg-slate-900 text-white text-sm">Refresh</button>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-6">
        <p className="text-xs text-slate-500 mb-4">Data based on {f.data_time} • For use {f.use_time}</p>
        
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
          <RegionCard region={regions.front_range} />
          <RegionCard region={regions.central_mountains} />
          <RegionCard region={regions.san_juan} />
        </div>

        <div className="bg-white border p-4 mb-4">
          <h3 className="font-bold text-sm uppercase text-slate-700 mb-2">Legend</h3>
          <div className="flex gap-6 text-sm">
            <div className="flex items-center gap-2"><div className="w-4 h-4 bg-emerald-500"></div> GO - Safe</div>
            <div className="flex items-center gap-2"><div className="w-4 h-4 bg-amber-500"></div> CAUTION - Marginal</div>
            <div className="flex items-center gap-2"><div className="w-4 h-4 bg-red-500"></div> NO-GO - Dangerous</div>
          </div>
          <p className="text-xs text-slate-500 mt-2">Risk based on interpolated winds at 14,000ft. Westerly winds &gt;25kts = mountain wave risk.</p>
        </div>

        <div className="bg-white border p-4">
          <h3 className="font-bold text-sm uppercase text-slate-700 mb-2">Raw Data (Front Range)</h3>
          <pre className="bg-slate-800 text-slate-100 p-3 text-xs overflow-auto">{firstRegion.raw_data}</pre>
        </div>
      </main>
    </div>
  );
}

function RegionCard(props) {
  var region = props.region;
  var f = region.forecast;
  var [station, setStation] = useState("avg");

  var winds = station === "avg" ? f.winds : (f.station_winds.find(function(s) { return s.station_id === station; }) || {}).winds || f.winds;

  return (
    <div className="bg-white border overflow-hidden">
      <div className={"h-2 " + getStatusColor(f.status)}></div>
      <div className="p-4">
        <div className="flex items-start justify-between mb-3">
          <div>
            <h2 className="font-bold text-lg">{region.region_name}</h2>
            <p className="text-xs text-slate-500">{region.region_description}</p>
          </div>
          <div className={"px-3 py-1 text-sm font-bold border " + getStatusBg(f.status)}>
            {getStatusLabel(f.status)}
          </div>
        </div>

        <div className={"p-3 mb-3 border " + getStatusBg(f.status)}>
          <p className="text-xs text-slate-500">14,000ft Winds</p>
          <p className="text-2xl font-bold">{f.avg_wind_speed} kts</p>
          <p className="text-sm text-slate-600">from {f.avg_wind_direction}°</p>
        </div>

        <p className="text-xs text-slate-600 mb-3">{f.status_reason}</p>

        <div className="flex gap-1 mb-2 flex-wrap">
          <button onClick={function() { setStation("avg"); }} className={"px-2 py-1 text-xs border " + (station === "avg" ? "bg-slate-900 text-white" : "bg-white")}>Avg</button>
          {region.stations.map(function(s) {
            return <button key={s.id} onClick={function() { setStation(s.id); }} className={"px-2 py-1 text-xs border " + (station === s.id ? "bg-slate-900 text-white" : "bg-white")}>{s.id}</button>;
          })}
        </div>

        <table className="w-full text-xs">
          <thead><tr className="border-b bg-slate-50"><th className="p-1 text-left">Alt</th><th className="p-1 text-left">Dir</th><th className="p-1 text-left">Spd</th><th className="p-1 text-left">Tmp</th></tr></thead>
          <tbody>
            {winds.map(function(w, i) {
              return <tr key={i} className="border-b"><td className="p-1">{w.altitude_ft}'</td><td className="p-1">{w.wind_direction_deg}°</td><td className="p-1">{w.wind_speed_kts}kt</td><td className="p-1">{w.temperature_c}°</td></tr>;
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
