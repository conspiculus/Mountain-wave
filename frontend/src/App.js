import { useState, useEffect } from "react";
import axios from "axios";

var API = process.env.REACT_APP_BACKEND_URL + "/api";

function App() {
  var [data, setData] = useState(null);
  var [sel, setSel] = useState("avg");
  var [sel2, setSel2] = useState("avg");
  var [sel3, setSel3] = useState("avg");

  useEffect(function() {
    Promise.all([
      axios.get(API + "/forecast/front_range"),
      axios.get(API + "/forecast/central_mountains"),
      axios.get(API + "/forecast/san_juan")
    ]).then(function(r) {
      setData([r[0].data, r[1].data, r[2].data]);
    });
  }, []);

  if (!data) return <div className="p-8">Loading...</div>;

  var f = data[0].forecast;
  var validHour = parseInt((f.valid_time || "").substring(2, 4), 10) || 0;
  var now = new Date();
  var isDST = now.getMonth() >= 2 && now.getMonth() <= 10;
  var localHour = validHour - (isDST ? 6 : 7);
  if (localHour < 0) localHour += 24;
  var localTime = (localHour % 12 || 12) + ":00 " + (localHour >= 12 ? "PM" : "AM") + " " + (isDST ? "MDT" : "MST");

  function col(s) { return s === "safe" ? "bg-emerald-500" : s === "danger" ? "bg-red-500" : "bg-amber-500"; }
  function bg(s) { return s === "safe" ? "bg-emerald-50 border-emerald-300" : s === "danger" ? "bg-red-50 border-red-300" : "bg-amber-50 border-amber-300"; }
  function lbl(s) { return s === "safe" ? "GO" : s === "danger" ? "NO-GO" : "CAUTION"; }

  function winds(r, st) {
    return st === "avg" ? r.forecast.winds : (r.forecast.station_winds.find(function(x) { return x.station_id === st; }) || r.forecast).winds;
  }

  var w1 = winds(data[0], sel);
  var w2 = winds(data[1], sel2);
  var w3 = winds(data[2], sel3);

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-white border-b shadow-sm p-4">
        <h1 className="font-bold text-xl uppercase">Colorado Mountain Flying</h1>
        <p className="text-sm text-slate-500">{f.date} • Valid {localTime} ({f.valid_time})</p>
      </header>
      <main className="p-4">
        <div className="grid md:grid-cols-3 gap-4 mb-4">
          <Card r={data[0]} w={w1} sel={sel} setSel={setSel} col={col} bg={bg} lbl={lbl} />
          <Card r={data[1]} w={w2} sel={sel2} setSel={setSel2} col={col} bg={bg} lbl={lbl} />
          <Card r={data[2]} w={w3} sel={sel3} setSel={setSel3} col={col} bg={bg} lbl={lbl} />
        </div>
        <div className="bg-white border p-4 flex gap-6 text-sm mb-4">
          <div className="flex items-center gap-2"><div className="w-4 h-4 bg-emerald-500"></div> GO</div>
          <div className="flex items-center gap-2"><div className="w-4 h-4 bg-amber-500"></div> CAUTION</div>
          <div className="flex items-center gap-2"><div className="w-4 h-4 bg-red-500"></div> NO-GO</div>
        </div>
        <pre className="bg-slate-800 text-slate-100 p-4 text-xs">{data[0].raw_data}</pre>
      </main>
    </div>
  );
}

function Card(p) {
  var r = p.r;
  var fc = r.forecast;
  return (
    <div className="bg-white border overflow-hidden">
      <div className={p.col(fc.status) + " h-2"}></div>
      <div className="p-4">
        <div className="flex justify-between mb-2">
          <h2 className="font-bold">{r.region_name}</h2>
          <span className={"px-2 py-1 text-xs font-bold border " + p.bg(fc.status)}>{p.lbl(fc.status)}</span>
        </div>
        <div className={"p-3 mb-2 border " + p.bg(fc.status)}>
          <p className="text-xs text-slate-500">14,000ft</p>
          <p className="text-2xl font-bold">{fc.avg_wind_speed}kt / {fc.avg_wind_direction}°</p>
        </div>
        <p className="text-xs mb-2">{fc.status_reason}</p>
        <div className="flex gap-1 mb-2">
          <button onClick={function() { p.setSel("avg"); }} className={"px-2 py-1 text-xs " + (p.sel === "avg" ? "bg-black text-white" : "bg-gray-200")}>Avg</button>
          {r.stations.map(function(s) { return <button key={s.id} onClick={function() { p.setSel(s.id); }} className={"px-2 py-1 text-xs " + (p.sel === s.id ? "bg-black text-white" : "bg-gray-200")}>{s.id}</button>; })}
        </div>
        <table className="w-full text-xs">
          <thead><tr className="border-b"><th className="p-1">Alt</th><th className="p-1">Dir</th><th className="p-1">Spd</th><th className="p-1">Tmp</th></tr></thead>
          <tbody>{p.w.map(function(x,i) { return <tr key={i} className="border-b"><td className="p-1">{x.altitude_ft}'</td><td className="p-1">{x.wind_direction_deg}°</td><td className="p-1">{x.wind_speed_kts}</td><td className="p-1">{x.temperature_c}°</td></tr>; })}</tbody>
        </table>
      </div>
    </div>
  );
}

export default App;
