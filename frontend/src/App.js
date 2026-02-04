import { useState, useEffect } from "react";
import axios from "axios";

const API = process.env.REACT_APP_BACKEND_URL + "/api";

export default function App() {
  var [regions, setRegions] = useState(null);
  var [loading, setLoading] = useState(true);
  var [stations, setStations] = useState({front_range: "avg", central_mountains: "avg", san_juan: "avg"});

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

  if (loading || !regions) {
    return <div className="min-h-screen bg-slate-100 p-8 text-center">Loading...</div>;
  }

  var f = regions.front_range.forecast;
  
  // Zulu to Mountain time
  var validHour = parseInt((f.valid_time || "").substring(2, 4), 10) || 0;
  var now = new Date();
  var isDST = now.getMonth() >= 2 && now.getMonth() <= 10;
  var offset = isDST ? 6 : 7;
  var localHour = validHour - offset;
  if (localHour < 0) localHour += 24;
  var ampm = localHour >= 12 ? "PM" : "AM";
  var displayHour = localHour % 12 || 12;
  var tzName = isDST ? "MDT" : "MST";
  var localTime = displayHour + ":00 " + ampm + " " + tzName;

  function getColor(status) {
    if (status === "safe") return "bg-emerald-500";
    if (status === "danger") return "bg-red-500";
    return "bg-amber-500";
  }

  function getBg(status) {
    if (status === "safe") return "bg-emerald-50 border-emerald-300";
    if (status === "danger") return "bg-red-50 border-red-300";
    return "bg-amber-50 border-amber-300";
  }

  function getLabel(status) {
    if (status === "safe") return "GO";
    if (status === "danger") return "NO-GO";
    return "CAUTION";
  }

  function renderRegion(key) {
    var r = regions[key];
    var fc = r.forecast;
    var st = stations[key];
    var w = st === "avg" ? fc.winds : (fc.station_winds.find(function(x) { return x.station_id === st; }) || {}).winds || fc.winds;
    
    return (
      <div key={key} className="bg-white border overflow-hidden">
        <div className={getColor(fc.status) + " h-2"}></div>
        <div className="p-4">
          <div className="flex items-start justify-between mb-3">
            <div>
              <h2 className="font-bold text-lg">{r.region_name}</h2>
              <p className="text-xs text-slate-500">{r.region_description}</p>
            </div>
            <div className={"px-3 py-1 text-sm font-bold border " + getBg(fc.status)}>{getLabel(fc.status)}</div>
          </div>
          <div className={"p-3 mb-3 border " + getBg(fc.status)}>
            <p className="text-xs text-slate-500">14,000ft Winds</p>
            <p className="text-2xl font-bold">{fc.avg_wind_speed} kts</p>
            <p className="text-sm text-slate-600">from {fc.avg_wind_direction}°</p>
          </div>
          <p className="text-xs text-slate-600 mb-3">{fc.status_reason}</p>
          <div className="flex gap-1 mb-2 flex-wrap">
            <button onClick={function() { setStations(function(prev) { var n = {}; n[key] = "avg"; return Object.assign({}, prev, n); }); }} className={"px-2 py-1 text-xs border " + (st === "avg" ? "bg-slate-900 text-white" : "bg-white")}>Avg</button>
            {r.stations.map(function(s) {
              return <button key={s.id} onClick={function() { setStations(function(prev) { var n = {}; n[key] = s.id; return Object.assign({}, prev, n); }); }} className={"px-2 py-1 text-xs border " + (st === s.id ? "bg-slate-900 text-white" : "bg-white")}>{s.id}</button>;
            })}
          </div>
          <table className="w-full text-xs">
            <thead><tr className="border-b bg-slate-50"><th className="p-1 text-left">Alt</th><th className="p-1 text-left">Dir</th><th className="p-1 text-left">Spd</th><th className="p-1 text-left">Tmp</th></tr></thead>
            <tbody>
              {w.map(function(x, i) { return <tr key={i} className="border-b"><td className="p-1">{x.altitude_ft}'</td><td className="p-1">{x.wind_direction_deg}°</td><td className="p-1">{x.wind_speed_kts}kt</td><td className="p-1">{x.temperature_c}°</td></tr>; })}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-white border-b shadow-sm sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 py-4">
          <h1 className="font-bold text-xl uppercase">Colorado Mountain Flying Forecast</h1>
          <p className="text-sm text-slate-500">{f.date} • Valid {localTime} ({f.valid_time})</p>
        </div>
      </header>
      <main className="max-w-6xl mx-auto px-4 py-6">
        <p className="text-xs text-slate-500 mb-4">Data: {f.data_time} • Use: {f.use_time}</p>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
          {renderRegion("front_range")}
          {renderRegion("central_mountains")}
          {renderRegion("san_juan")}
        </div>
        <div className="bg-white border p-4 mb-4">
          <div className="flex gap-6 text-sm">
            <div className="flex items-center gap-2"><div className="w-4 h-4 bg-emerald-500"></div> GO</div>
            <div className="flex items-center gap-2"><div className="w-4 h-4 bg-amber-500"></div> CAUTION</div>
            <div className="flex items-center gap-2"><div className="w-4 h-4 bg-red-500"></div> NO-GO</div>
          </div>
        </div>
        <div className="bg-white border p-4">
          <h3 className="font-bold text-sm uppercase mb-2">Raw Data</h3>
          <pre className="bg-slate-800 text-slate-100 p-3 text-xs overflow-auto">{regions.front_range.raw_data}</pre>
        </div>
      </main>
    </div>
  );
}
