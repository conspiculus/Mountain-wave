import { useState, useEffect, useRef } from "react";
import axios from "axios";

var API = process.env.REACT_APP_BACKEND_URL + "/api";

// FB winds are issued ~4x daily: 00Z, 06Z, 12Z, 18Z
// Check every 5 minutes for new data
var POLL_INTERVAL = 5 * 60 * 1000; // 5 minutes

function isDst() {
  var m = new Date().getMonth();
  return m >= 2 && m <= 10;
}

function zuluToMountain(validTime) {
  var vh = parseInt((validTime || "").substring(2, 4), 10) || 0;
  var dst = isDst();
  var lh = vh - (dst ? 6 : 7);
  if (lh < 0) lh += 24;
  var lt = (lh % 12 || 12) + ":00 " + (lh >= 12 ? "PM" : "AM") + " " + (dst ? "MDT" : "MST");
  return lt;
}

function zuluHourToLocal(zh) {
  var dst = isDst();
  var lh = zh - (dst ? 6 : 7);
  if (lh < 0) lh += 24;
  return (lh % 12 || 12) + ":00 " + (lh >= 12 ? "PM" : "AM");
}

function formatUseTime(useTime) {
  // useTime format: "1400-2100Z"
  if (!useTime || useTime === "Unknown") return "";
  var clean = useTime.replace("Z", "");
  var parts = clean.split("-");
  if (parts.length !== 2) return "";
  var startZ = parseInt(parts[0].substring(0, 2), 10);
  var endZ = parseInt(parts[1].substring(0, 2), 10);
  var dst = isDst();
  var tz = dst ? "MDT" : "MST";
  return "For Use " + zuluHourToLocal(startZ) + " - " + zuluHourToLocal(endZ) + " " + tz + " (" + useTime + ")";
}

function App() {
  var [d1, setD1] = useState(null);
  var [d2, setD2] = useState(null);
  var [d3, setD3] = useState(null);
  var [d1_12, setD1_12] = useState(null);
  var [d2_12, setD2_12] = useState(null);
  var [d3_12, setD3_12] = useState(null);
  var [d1_24, setD1_24] = useState(null);
  var [d2_24, setD2_24] = useState(null);
  var [d3_24, setD3_24] = useState(null);
  var [s1, setS1] = useState("avg");
  var [s2, setS2] = useState("avg");
  var [s3, setS3] = useState("avg");
  var [s1_12, setS1_12] = useState("avg");
  var [s2_12, setS2_12] = useState("avg");
  var [s3_12, setS3_12] = useState("avg");
  var [s1_24, setS1_24] = useState("avg");
  var [s2_24, setS2_24] = useState("avg");
  var [s3_24, setS3_24] = useState("avg");
  var [lastUpdate, setLastUpdate] = useState(null);
  var [nextCheck, setNextCheck] = useState(null);
  var currentValidTime = useRef(null);

  function fetchAll() {
    Promise.all([
      axios.get(API + "/forecast/front_range?fcst=06"),
      axios.get(API + "/forecast/central_mountains?fcst=06"),
      axios.get(API + "/forecast/san_juan?fcst=06"),
      axios.get(API + "/forecast/front_range?fcst=12"),
      axios.get(API + "/forecast/central_mountains?fcst=12"),
      axios.get(API + "/forecast/san_juan?fcst=12"),
      axios.get(API + "/forecast/front_range?fcst=24"),
      axios.get(API + "/forecast/central_mountains?fcst=24"),
      axios.get(API + "/forecast/san_juan?fcst=24")
    ]).then(function(r) {
      var newValidTime = r[0].data.forecast.valid_time;

      // Check if data actually changed
      if (currentValidTime.current && currentValidTime.current !== newValidTime) {
        console.log("New forecast data available:", newValidTime);
      }

      currentValidTime.current = newValidTime;
      setD1(r[0].data);
      setD2(r[1].data);
      setD3(r[2].data);
      setD1_12(r[3].data);
      setD2_12(r[4].data);
      setD3_12(r[5].data);
      setD1_24(r[6].data);
      setD2_24(r[7].data);
      setD3_24(r[8].data);
      setLastUpdate(new Date());
      setNextCheck(new Date(Date.now() + POLL_INTERVAL));
    });
  }

  useEffect(function() {
    fetchAll();

    // Set up polling interval
    var interval = setInterval(function() {
      console.log("Checking for new forecast data...");
      fetchAll();
    }, POLL_INTERVAL);

    return function() { clearInterval(interval); };
  }, []);

  if (!d1 || !d2 || !d3 || !d1_12 || !d2_12 || !d3_12 || !d1_24 || !d2_24 || !d3_24) return <div className="p-8">Loading...</div>;

  var f = d1.forecast;
  var m = new Date().getMonth();
  var dst = m >= 2 && m <= 10;

  // Calculate next forecast time (FB winds issued ~00Z, 06Z, 12Z, 18Z)
  var dataHour = parseInt((f.data_time || "").substring(2, 4), 10) || 0;
  var nextFcstHour = (Math.floor(dataHour / 6) + 1) * 6;
  if (nextFcstHour >= 24) nextFcstHour = 0;
  var nextFcstLocal = nextFcstHour - (dst ? 6 : 7);
  if (nextFcstLocal < 0) nextFcstLocal += 24;
  var nextFcstStr = (nextFcstLocal % 12 || 12) + ":00 " + (nextFcstLocal >= 12 ? "PM" : "AM");

  // Format last update time
  var lastUpdateStr = lastUpdate ? lastUpdate.toLocaleTimeString() : "";

  // Valid times and use times for each section
  var valid6 = zuluToMountain(f.valid_time);
  var valid12 = zuluToMountain(d1_12.forecast.valid_time);
  var valid24 = zuluToMountain(d1_24.forecast.valid_time);
  var use6 = formatUseTime(f.use_time);
  var use12 = formatUseTime(d1_12.forecast.use_time);
  var use24 = formatUseTime(d1_24.forecast.use_time);

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-white border-b p-4">
        <div className="flex justify-between items-start">
          <div>
            <h1 className="font-bold text-xl uppercase">Colorado Mountain Flying</h1>
            <p className="text-sm text-slate-500">{f.date}</p>
          </div>
          <div className="text-right text-xs text-slate-500">
            <p>Auto-refresh: ON (every 5 min)</p>
            <p>Last check: {lastUpdateStr}</p>
            <p>Next forecast ~{nextFcstStr} {dst ? "MDT" : "MST"}</p>
            <button onClick={fetchAll} className="mt-1 px-3 py-1 bg-slate-200 hover:bg-slate-300 text-slate-700">Refresh Now</button>
          </div>
        </div>
      </header>
      <main className="p-4">
        <section className="mb-6">
          <div className="flex items-baseline gap-3 mb-2">
            <h2 className="font-bold text-lg">6-Hour Forecast</h2>
            <span className="text-sm text-slate-500">Valid Until {valid6} ({f.valid_time}) • {use6}</span>
          </div>
          <div className="grid md:grid-cols-3 gap-4">
            <Region d={d1} s={s1} setS={setS1} />
            <Region d={d2} s={s2} setS={setS2} />
            <Region d={d3} s={s3} setS={setS3} />
          </div>
        </section>
        <section className="mb-6">
          <div className="flex items-baseline gap-3 mb-2">
            <h2 className="font-bold text-lg">12-Hour Outlook</h2>
            <span className="text-sm text-slate-500">Valid Until {valid12} ({d1_12.forecast.valid_time}) • {use12}</span>
          </div>
          <div className="grid md:grid-cols-3 gap-4">
            <Region d={d1_12} s={s1_12} setS={setS1_12} />
            <Region d={d2_12} s={s2_12} setS={setS2_12} />
            <Region d={d3_12} s={s3_12} setS={setS3_12} />
          </div>
        </section>
        <section className="mb-6">
          <div className="flex items-baseline gap-3 mb-2">
            <h2 className="font-bold text-lg">24-Hour Outlook</h2>
            <span className="text-sm text-slate-500">Valid Until {valid24} ({d1_24.forecast.valid_time}) • {use24}</span>
          </div>
          <div className="grid md:grid-cols-3 gap-4">
            <Region d={d1_24} s={s1_24} setS={setS1_24} />
            <Region d={d2_24} s={s2_24} setS={setS2_24} />
            <Region d={d3_24} s={s3_24} setS={setS3_24} />
          </div>
        </section>
      </main>
      <footer className="p-4">
        <div className="bg-white border p-3 flex gap-4 text-sm mb-4">
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-emerald-500"></span> LOW RISK</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-amber-500"></span> CAUTION</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-red-500"></span> HIGH RISK</span>
          <span className="text-slate-400 ml-4">Risk: Westerly winds &gt;25kt at 14,000ft</span>
        </div>
        <div className="space-y-2">
          <div>
            <p className="text-xs text-slate-400 mb-1 font-bold">6-Hour Forecast — Raw FB Winds</p>
            <pre className="bg-slate-800 text-white p-3 text-xs">{d1.raw_data}</pre>
          </div>
          <div>
            <p className="text-xs text-slate-400 mb-1 font-bold">12-Hour Outlook — Raw FB Winds</p>
            <pre className="bg-slate-800 text-white p-3 text-xs">{d1_12.raw_data}</pre>
          </div>
          <div>
            <p className="text-xs text-slate-400 mb-1 font-bold">24-Hour Outlook — Raw FB Winds</p>
            <pre className="bg-slate-800 text-white p-3 text-xs">{d1_24.raw_data}</pre>
          </div>
        </div>
      </footer>
    </div>
  );
}

function Region(props) {
  var d = props.d;
  var s = props.s;
  var fc = d.forecast;
  var st = fc.status;
  var bc = st === "safe" ? "bg-emerald-500" : st === "danger" ? "bg-red-500" : "bg-amber-500";
  var bb = st === "safe" ? "bg-emerald-50 border-emerald-300" : st === "danger" ? "bg-red-50 border-red-300" : "bg-amber-50 border-amber-300";
  var lb = st === "safe" ? "LOW RISK" : st === "danger" ? "HIGH RISK" : "CAUTION";

  var ww = s === "avg" ? fc.winds : null;
  if (!ww) {
    for (var i = 0; i < fc.station_winds.length; i++) {
      if (fc.station_winds[i].station_id === s) { ww = fc.station_winds[i].winds; break; }
    }
  }
  if (!ww) ww = fc.winds;

  var rows = [];
  for (var j = 0; j < ww.length; j++) {
    var x = ww[j];
    rows.push(<tr key={j} className="border-b"><td className="p-1">{x.altitude_ft}'</td><td className="p-1">{x.wind_direction_deg}°</td><td className="p-1">{x.wind_speed_kts}</td><td className="p-1">{x.temperature_c}°</td></tr>);
  }

  var btns = [<button key="avg" onClick={function() { props.setS("avg"); }} className={"px-2 py-1 text-xs " + (s === "avg" ? "bg-black text-white" : "bg-gray-200")}>Avg</button>];
  for (var k = 0; k < d.stations.length; k++) {
    var sid = d.stations[k].id;
    btns.push(<button key={sid} onClick={function() { props.setS(this); }.bind(sid)} className={"px-2 py-1 text-xs " + (s === sid ? "bg-black text-white" : "bg-gray-200")}>{sid}</button>);
  }

  return (
    <div className="bg-white border overflow-hidden">
      <div className={bc + " h-2"}></div>
      <div className="p-4">
        <div className="flex justify-between mb-2">
          <h2 className="font-bold">{d.region_name}</h2>
          <span className={"px-2 py-1 text-xs font-bold border " + bb}>{lb}</span>
        </div>
        <div className={"p-3 mb-2 border " + bb}>
          <p className="text-xs text-slate-500">14,000ft</p>
          <p className="text-2xl font-bold">{fc.avg_wind_speed}kt / {fc.avg_wind_direction}°</p>
        </div>
        <p className="text-xs mb-2">{fc.status_reason}</p>
        <div className="flex gap-1 mb-2">{btns}</div>
        <table className="w-full text-xs">
          <thead><tr className="border-b"><th className="p-1">Alt</th><th className="p-1">Dir</th><th className="p-1">Spd</th><th className="p-1">Tmp</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
    </div>
  );
}

export default App;
