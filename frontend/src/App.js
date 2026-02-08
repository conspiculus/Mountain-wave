import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, useParams } from "react-router-dom";
import axios from "axios";

var API = process.env.REACT_APP_BACKEND_URL + "/api";
var POLL_INTERVAL = 5 * 60 * 1000; // 5 minutes

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<MainView />} />
        <Route path="/day/:date" element={<DayDetail />} />
      </Routes>
    </BrowserRouter>
  );
}


function MainView() {
  var [forecast, setForecast] = useState(null);
  var [selectedPoint, setSelectedPoint] = useState("avg");
  var [lastUpdate, setLastUpdate] = useState(null);

  function fetchForecast() {
    axios.get(API + "/forecast").then(function(r) {
      setForecast(r.data);
      setLastUpdate(new Date());
    }).catch(function(e) {
      console.error("Fetch error:", e);
    });
  }

  useEffect(function() {
    fetchForecast();
    var interval = setInterval(fetchForecast, POLL_INTERVAL);
    return function() { clearInterval(interval); };
  }, []);

  if (!forecast) return (
    <div style={{minHeight:"100vh",display:"flex",alignItems:"center",justifyContent:"center",background:"#F8FAFC"}}>
      <style>{`
        .mw-loader{display:flex;flex-direction:column;align-items:center;gap:16px}
        .mw-loader svg{width:120px;height:80px}
        .mw-mountain{fill:none;stroke:#334155;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
        .mw-lenticular{fill:none;stroke-width:1.5;stroke-linecap:round;opacity:0}
        .mw-l1{stroke:#0369A1;animation:mw-cloud 2.8s ease-in-out infinite}
        .mw-l2{stroke:#0369A1;opacity:0.5;animation:mw-cloud 2.8s ease-in-out 0.4s infinite}
        .mw-l3{stroke:#94a3b8;animation:mw-cloud 2.8s ease-in-out 0.8s infinite}
        .mw-wind{stroke:#cbd5e1;stroke-width:1;stroke-linecap:round;stroke-dasharray:8 6}
        .mw-w1{animation:mw-drift 3s linear infinite}
        .mw-w2{animation:mw-drift 3s linear 1s infinite}
        .mw-w3{animation:mw-drift 3s linear 2s infinite}
        .mw-text{font-family:'JetBrains Mono','SF Mono',monospace;font-size:10px;letter-spacing:3px;text-transform:uppercase;color:#94a3b8;animation:mw-pulse 2.8s ease-in-out infinite}
        @keyframes mw-cloud{0%{opacity:0;transform:translateX(2px) scaleX(0.92)}30%{opacity:0.85}50%{opacity:1;transform:translateX(0) scaleX(1)}70%{opacity:0.85}100%{opacity:0;transform:translateX(-2px) scaleX(0.92)}}
        @keyframes mw-drift{0%{stroke-dashoffset:28;opacity:0}15%{opacity:0.6}85%{opacity:0.6}100%{stroke-dashoffset:-28;opacity:0}}
        @keyframes mw-pulse{0%,100%{opacity:0.4}50%{opacity:1}}
      `}</style>
      <div className="mw-loader">
        <svg viewBox="0 0 120 80" fill="none" xmlns="http://www.w3.org/2000/svg">
          <line className="mw-wind mw-w1" x1="10" y1="28" x2="50" y2="28" />
          <line className="mw-wind mw-w2" x1="70" y1="22" x2="110" y2="22" />
          <line className="mw-wind mw-w3" x1="5" y1="36" x2="42" y2="36" />
          <polyline className="mw-mountain"
            points="0,68 18,52 32,60 48,38 60,48 72,34 88,50 100,44 112,54 120,48" />
          <path className="mw-lenticular mw-l1"
            d="M46,20 C50,16 58,13.5 72,13.5 C86,13.5 94,16 98,20 C94,23 86,25 72,25 C58,25 50,23 46,20Z" />
          <path className="mw-lenticular mw-l2"
            d="M54,11 C57,8.5 63,7 72,7 C81,7 87,8.5 90,11 C87,13 81,14.2 72,14.2 C63,14.2 57,13 54,11Z" />
          <path className="mw-lenticular mw-l3"
            d="M31,28 C34,25.8 39,24.5 46,24.5 C53,24.5 58,25.8 61,28 C58,29.8 53,30.8 46,30.8 C39,30.8 34,29.8 31,28Z" />
        </svg>
        <span className="mw-text">Loading</span>
      </div>
    </div>
  );

  var lastUpdateStr = lastUpdate ? lastUpdate.toLocaleTimeString() : "";
  var points = forecast.points || [];

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-white border-b p-4">
        <div className="flex justify-between items-start">
          <div>
            <h1 className="font-bold text-xl uppercase">Colorado Mountain Flying</h1>
            <p className="text-sm text-slate-500">Front Range — 600 hPa (~14,250 ft)</p>
          </div>
          <div className="text-right text-xs text-slate-500">
            <p>Data: Open-Meteo hourly forecast</p>
            <p>Last check: {lastUpdateStr}</p>
            <p>Auto-refresh every 5 min</p>
            <button onClick={fetchForecast} className="mt-1 px-3 py-1 bg-slate-200 hover:bg-slate-300 text-slate-700">Refresh Now</button>
          </div>
        </div>
      </header>

      <main className="p-4">
        {/* Point selector */}
        <div className="flex gap-1 mb-4 flex-wrap">
          <button
            onClick={function() { setSelectedPoint("avg"); }}
            className={"px-3 py-1 text-xs font-bold " + (selectedPoint === "avg" ? "bg-black text-white" : "bg-gray-200 hover:bg-gray-300")}
          >Avg</button>
          {points.map(function(p) {
            return (
              <button
                key={p.id}
                onClick={function() { setSelectedPoint(p.id); }}
                className={"px-3 py-1 text-xs " + (selectedPoint === p.id ? "bg-black text-white" : "bg-gray-200 hover:bg-gray-300")}
              >{p.name}</button>
            );
          })}
        </div>

        {/* 7-day forecast cards */}
        <h2 className="text-sm font-bold text-slate-600 uppercase tracking-wide mb-2">Front Range</h2>
        <div className="flex gap-3 mb-6 overflow-x-auto pb-2">
          {(forecast.daily_forecasts || []).map(function(day, idx) {
            return <DayCard key={day.date} day={day} hourly={forecast.hourly_data} selectedPoint={selectedPoint} isToday={idx === 0} />;
          })}
        </div>
      </main>

      <footer className="p-4">
        <div className="bg-white border p-3 flex gap-4 text-sm flex-wrap">
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-emerald-500"></span> LOW RISK</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-amber-500"></span> CAUTION</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-red-500"></span> HIGH RISK</span>
          <span className="text-slate-400 ml-4">Risk: Westerly winds &gt;25kt at ~14,000ft (600 hPa)</span>
        </div>
      </footer>
    </div>
  );
}


function DayCard(props) {
  var day = props.day;
  var bc = day.status === "safe" ? "bg-emerald-500" : day.status === "danger" ? "bg-red-500" : "bg-amber-500";
  var bb = day.status === "safe" ? "bg-emerald-50 border-emerald-300" : day.status === "danger" ? "bg-red-50 border-red-300" : "bg-amber-50 border-amber-300";
  var lb = day.status === "safe" ? "LOW RISK" : day.status === "danger" ? "HIGH RISK" : "CAUTION";

  // Resolve displayed speed/direction based on selected point
  var speed = day.peak_speed;
  var direction = day.peak_direction;

  if (props.selectedPoint !== "avg" && props.hourly) {
    // Find the peak hour, then get that point's data
    var peakHour = null;
    for (var i = 0; i < props.hourly.length; i++) {
      if (props.hourly[i].time_utc === day.peak_time_utc) {
        peakHour = props.hourly[i];
        break;
      }
    }
    if (peakHour) {
      for (var j = 0; j < peakHour.points.length; j++) {
        if (peakHour.points[j].point_id === props.selectedPoint) {
          speed = peakHour.points[j].speed;
          direction = peakHour.points[j].direction;
          break;
        }
      }
    }
  }

  var shortDay = props.isToday ? "Today" : day.day_name.slice(0, 3);
  var shortDate = day.date.slice(5); // "02-07"

  function openDetail() {
    window.open("/day/" + day.date, "_blank");
  }

  return (
    <div className={"bg-white border overflow-hidden flex-shrink-0 " + (props.isToday ? "w-44" : "w-36")} style={{minWidth: props.isToday ? 176 : 144}}>
      <div className={bc + " h-2"}></div>
      <div className="p-3">
        <div className="flex justify-between items-start mb-1">
          <div>
            <p className="font-bold text-sm">{shortDay}</p>
            <p className="text-xs text-slate-400">{shortDate}</p>
          </div>
          <span className={"px-1.5 py-0.5 text-[10px] font-bold border " + bb}>{lb}</span>
        </div>
        <div className={"p-2 mb-2 border " + bb}>
          <p className="text-lg font-bold">{speed}kt / {direction}&deg;</p>
          <p className="text-[10px] text-slate-500">Peak at {day.peak_time_local}</p>
        </div>
        <p className="text-[10px] text-slate-500 mb-2 line-clamp-2">{day.mountain_wave}</p>
        <button onClick={openDetail} className="w-full text-[10px] py-1 bg-slate-100 hover:bg-slate-200 text-slate-600 border">
          Hourly Details
        </button>
      </div>
    </div>
  );
}


function DayDetail() {
  var params = useParams();
  var date = params.date;
  var [data, setData] = useState(null);
  var [selectedPoint, setSelectedPoint] = useState("avg");
  var [error, setError] = useState(null);

  useEffect(function() {
    axios.get(API + "/day/" + date).then(function(r) {
      setData(r.data);
    }).catch(function(e) {
      console.error("Fetch error:", e);
      setError("Failed to load data for " + date);
    });
  }, [date]);

  if (error) return (
    <div className="min-h-screen bg-slate-100 flex items-center justify-center">
      <p className="text-red-500">{error}</p>
    </div>
  );

  if (!data) return (
    <div className="min-h-screen bg-slate-100 flex items-center justify-center">
      <p className="text-slate-400">Loading...</p>
    </div>
  );

  var points = data.points || [];
  var dayDate = new Date(date + "T12:00:00");
  var dayName = dayDate.toLocaleDateString("en-US", { weekday: "long" });

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-white border-b p-4">
        <div className="flex justify-between items-start">
          <div>
            <h1 className="font-bold text-xl uppercase">Hourly Detail — {dayName} {date}</h1>
            <p className="text-sm text-slate-500">Front Range — 600 hPa (~14,250 ft)</p>
          </div>
          <a href="/" className="px-3 py-1 bg-slate-200 hover:bg-slate-300 text-slate-700 text-sm">Back to Forecast</a>
        </div>
      </header>

      <main className="p-4">
        {/* Point selector */}
        <div className="flex gap-1 mb-4 flex-wrap">
          <button
            onClick={function() { setSelectedPoint("avg"); }}
            className={"px-3 py-1 text-xs font-bold " + (selectedPoint === "avg" ? "bg-black text-white" : "bg-gray-200 hover:bg-gray-300")}
          >Avg</button>
          {points.map(function(p) {
            return (
              <button
                key={p.id}
                onClick={function() { setSelectedPoint(p.id); }}
                className={"px-3 py-1 text-xs " + (selectedPoint === p.id ? "bg-black text-white" : "bg-gray-200 hover:bg-gray-300")}
              >{p.name}</button>
            );
          })}
        </div>

        <HourlyTable hourly={data.hours} selectedPoint={selectedPoint} />
      </main>

      <footer className="p-4">
        <div className="bg-white border p-3 flex gap-4 text-sm flex-wrap">
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-emerald-500"></span> LOW RISK</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-amber-500"></span> CAUTION</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-red-500"></span> HIGH RISK</span>
          <span className="text-slate-400 ml-4">Risk: Westerly winds &gt;25kt at ~14,000ft (600 hPa)</span>
        </div>
      </footer>
    </div>
  );
}


function HourlyTable(props) {
  var hourly = props.hourly || [];
  var sel = props.selectedPoint;

  var rows = hourly;

  return (
    <div className="bg-white border overflow-hidden">
      <div className="p-3 border-b bg-slate-50">
        <h3 className="font-bold text-sm">Hourly Detail</h3>
        <p className="text-xs text-slate-400">Raw data for verification — {sel === "avg" ? "Average of 5 points" : sel}</p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b bg-slate-50">
              <th className="p-2 text-left">Time</th>
              <th className="p-2 text-left">Speed (kt)</th>
              <th className="p-2 text-left">Dir (&deg;)</th>
              <th className="p-2 text-left">Temp (&deg;C)</th>
              <th className="p-2 text-left">Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(function(h, idx) {
              var speed = h.avg_speed;
              var dir = h.avg_direction;
              var temp = h.avg_temp;

              if (sel !== "avg") {
                for (var i = 0; i < h.points.length; i++) {
                  if (h.points[i].point_id === sel) {
                    speed = h.points[i].speed;
                    dir = h.points[i].direction;
                    temp = h.points[i].temp;
                    break;
                  }
                }
              }

              var rowBg = h.status === "danger" ? "bg-red-50" : h.status === "caution" ? "bg-amber-50" : "";
              var dot = h.status === "safe" ? "bg-emerald-500" : h.status === "danger" ? "bg-red-500" : "bg-amber-500";

              return (
                <tr key={idx} className={"border-b " + rowBg}>
                  <td className="p-2">{h.time_local}</td>
                  <td className="p-2 font-mono">{speed}</td>
                  <td className="p-2 font-mono">{dir}</td>
                  <td className="p-2 font-mono">{temp != null ? temp : "—"}</td>
                  <td className="p-2"><span className={"inline-block w-2 h-2 rounded-full " + dot}></span></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default App;
