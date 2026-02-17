import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Link, useParams } from "react-router-dom";
import axios from "axios";
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import AboutData from "./AboutData";

var API = process.env.REACT_APP_BACKEND_URL + "/api";
var POLL_INTERVAL = 5 * 60 * 1000; // 5 minutes

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<MainView />} />
        <Route path="/day/:date" element={<DayDetail />} />
        <Route path="/verification" element={<VerificationDashboard />} />
        <Route path="/about" element={<AboutData />} />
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
        <div className="flex gap-1.5 mb-6 overflow-x-auto pb-2">
          {(forecast.daily_forecasts || []).map(function(day, idx) {
            return <DayCard key={day.date} day={day} hourly={forecast.hourly_data} selectedPoint={selectedPoint} isToday={idx === 0} />;
          })}
        </div>
      </main>

      <footer className="p-4 space-y-3">
        <div className="bg-white border p-3 flex gap-4 text-sm flex-wrap">
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-emerald-500"></span> LOW RISK</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-amber-500"></span> CAUTION</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-red-500"></span> HIGH RISK</span>
          <span className="text-slate-400 ml-4">Risk: Westerly winds &gt;25kt at ~14,000ft (600 hPa)</span>
        </div>
        <div className="flex justify-center gap-2 text-sm">
          <Link to="/verification" className="text-blue-600 hover:text-blue-800">Verification Dashboard</Link>
          <span className="text-slate-400">/</span>
          <Link to="/about" className="text-blue-600 hover:text-blue-800">About This Data</Link>
        </div>
      </footer>
    </div>
  );
}


function getPointData(hourly, peakTimeUtc, selectedPoint) {
  if (selectedPoint === "avg" || !hourly || !peakTimeUtc) return null;
  for (var i = 0; i < hourly.length; i++) {
    if (hourly[i].time_utc === peakTimeUtc) {
      for (var j = 0; j < hourly[i].points.length; j++) {
        if (hourly[i].points[j].point_id === selectedPoint) {
          return hourly[i].points[j];
        }
      }
    }
  }
  return null;
}


function PeriodPanel(props) {
  var period = props.period; // am_period or pm_period object, may be null

  if (!period) {
    return (
      <div className="px-3.5 py-2 flex items-center gap-2">
        <span className="text-[11px] font-bold text-slate-400 uppercase tracking-widest w-[18px]">{props.label}</span>
        <span className="text-xs text-slate-400">No data yet</span>
      </div>
    );
  }

  var dotColor = period.status === "safe" ? "bg-emerald-600" : period.status === "danger" ? "bg-red-600" : "bg-amber-600";

  // Resolve point-specific data if a point is selected
  var speed = period.peak_speed;
  var direction = period.peak_direction;

  var pointData = getPointData(props.hourly, period.peak_time_utc, props.selectedPoint);
  if (pointData) {
    speed = pointData.speed;
    direction = pointData.direction;
  }

  return (
    <div className="px-3.5 py-2">
      <div className="flex items-center gap-2 mb-1">
        <span className="text-[11px] font-bold text-slate-400 uppercase tracking-widest w-[18px]">{props.label}</span>
        <span className={"inline-block w-2 h-2 rounded-full flex-shrink-0 " + dotColor}></span>
        <span className="text-[15px] font-medium text-slate-900" style={{letterSpacing: "-0.01em"}}>
          {speed}<span className="text-xs text-slate-500">kt</span>
          {" / "}
          {direction}<span className="text-xs text-slate-500">&deg;</span>
        </span>
      </div>
      <p className="text-[11px] text-slate-400 pl-[26px]">Peak {period.peak_time_local}</p>
    </div>
  );
}


function DayCard(props) {
  var day = props.day;
  var bc = day.status === "safe" ? "bg-emerald-600" : day.status === "danger" ? "bg-red-600" : "bg-amber-600";

  var shortDay = props.isToday ? "Today" : day.day_name.slice(0, 3);
  var shortDate = day.date.slice(5); // "02-07"

  function openDetail() {
    window.open("/day/" + day.date, "_blank");
  }

  return (
    <div className="bg-white border border-slate-200 overflow-hidden flex-shrink-0" style={{flex: "1 0 140px", maxWidth: 168}}>
      <div className={bc} style={{height: 6}}></div>
      <div className="flex items-baseline justify-between" style={{padding: "10px 14px 6px"}}>
        <span className="font-bold text-[15px] uppercase text-slate-900" style={{letterSpacing: "0.02em"}}>{shortDay}</span>
        <span className="text-[10px] text-slate-400 font-mono" style={{letterSpacing: "0.04em"}}>{shortDate}</span>
      </div>
      <PeriodPanel label="AM" period={day.am_period} hourly={props.hourly} selectedPoint={props.selectedPoint} />
      <div className="border-t border-slate-100">
        <PeriodPanel label="PM" period={day.pm_period} hourly={props.hourly} selectedPoint={props.selectedPoint} />
      </div>
      <div className="border-t border-slate-100 text-center" style={{padding: "8px 14px"}}>
        <button onClick={openDetail} className="text-[11px] text-slate-400 uppercase hover:text-slate-600 bg-transparent border-none cursor-pointer" style={{letterSpacing: "0.06em"}}>
          Hourly Details &rarr;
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

var RESULT_COLORS = {
  correct: "#10b981",
  over_predicted: "#f59e0b",
  under_predicted: "#ef4444",
  insufficient_data: "#94a3b8",
};

var RESULT_LABELS = {
  correct: "Correct",
  over_predicted: "Over-predicted",
  under_predicted: "Under-predicted",
  insufficient_data: "Insufficient Data",
};


function LeadTimeTable(props) {
  var rows = props.leadStats || [];
  return (
    <div className="overflow-x-auto mt-4">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b bg-slate-50">
            <th className="p-2 text-left">Lead Time</th>
            <th className="p-2 text-left">Verified Days</th>
            <th className="p-2 text-left">Correct</th>
            <th className="p-2 text-left">Over</th>
            <th className="p-2 text-left">Under</th>
            <th className="p-2 text-left">No Data</th>
            <th className="p-2 text-left">Accuracy</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(function(s) {
            var accColor = s.accuracy_pct === null ? "text-slate-400" :
                           s.accuracy_pct >= 75 ? "text-emerald-600" :
                           s.accuracy_pct >= 50 ? "text-amber-600" : "text-red-600";
            var label = s.lead_days === 0 ? "Same day" : s.lead_days + " day" + (s.lead_days > 1 ? "s" : "") + " out";
            return (
              <tr key={s.lead_days} className="border-b hover:bg-slate-50">
                <td className="p-2 font-medium">{label}</td>
                <td className="p-2 font-mono">{s.verified_days}</td>
                <td className="p-2 font-mono">{s.correct}</td>
                <td className="p-2 font-mono">{s.over_predicted}</td>
                <td className="p-2 font-mono">{s.under_predicted}</td>
                <td className="p-2 font-mono">{s.insufficient_data}</td>
                <td className={"p-2 font-bold " + accColor}>
                  {s.accuracy_pct !== null ? s.accuracy_pct + "%" : "N/A"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}


function VerificationDashboard() {
  var [data, setData] = useState(null);
  var [leadData, setLeadData] = useState(null);
  var [loading, setLoading] = useState(true);
  var [fetching, setFetching] = useState(false);
  var [computing, setComputing] = useState(false);
  var [computeDate, setComputeDate] = useState("");
  var [message, setMessage] = useState(null);

  function loadData() {
    setLoading(true);
    Promise.all([
      axios.get(API + "/verification/history?days=90"),
      axios.get(API + "/verification/lead-accuracy"),
    ]).then(function(results) {
      setData(results[0].data);
      setLeadData(results[1].data);
      setLoading(false);
    }).catch(function(e) {
      console.error("Verification fetch error:", e);
      setLoading(false);
    });
  }

  useEffect(function() {
    loadData();
  }, []);

  function handleFetchPireps() {
    setFetching(true);
    setMessage(null);
    axios.post(API + "/pireps/fetch").then(function(r) {
      setMessage("Fetched " + r.data.fetched + " PIREPs, saved " + r.data.saved + " new");
      setFetching(false);
    }).catch(function(e) {
      setMessage("PIREP fetch failed: " + (e.response ? e.response.data : e.message));
      setFetching(false);
    });
  }

  function handleCompute() {
    if (!computeDate) return;
    setComputing(true);
    setMessage(null);
    axios.post(API + "/verification/compute?date=" + computeDate).then(function(r) {
      if (r.data.error) {
        setMessage(r.data.error);
      } else {
        setMessage("Verification for " + computeDate + ": " + r.data.verification_result);
        loadData();
      }
      setComputing(false);
    }).catch(function(e) {
      setMessage("Compute failed: " + (e.response ? e.response.data : e.message));
      setComputing(false);
    });
  }

  var stats = data ? data.stats : null;
  var history = data ? data.history : [];

  // Build chart data from stats
  var chartData = stats ? [
    { name: "Correct", value: stats.correct, color: RESULT_COLORS.correct },
    { name: "Over", value: stats.over_predicted, color: RESULT_COLORS.over_predicted },
    { name: "Under", value: stats.under_predicted, color: RESULT_COLORS.under_predicted },
    { name: "No Data", value: stats.insufficient_data, color: RESULT_COLORS.insufficient_data },
  ] : [];

  // Pre-compute lead-time chart data outside JSX to avoid babel plugin issues
  var leadStats = leadData && leadData.lead_stats ? leadData.lead_stats : [];
  var leadChartData = leadStats.map(function(s) {
    var color = s.accuracy_pct === null ? "#94a3b8" :
                s.accuracy_pct >= 75 ? "#10b981" :
                s.accuracy_pct >= 50 ? "#f59e0b" : "#ef4444";
    return {
      name: s.lead_days === 0 ? "Same day" : s.lead_days + "d out",
      accuracy: s.accuracy_pct,
      verified: s.verified_days,
      total: s.total_days,
      lead_days: s.lead_days,
      color: color,
    };
  });

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-white border-b p-4">
        <div className="flex justify-between items-start">
          <div>
            <h1 className="font-bold text-xl uppercase">Forecast Verification</h1>
            <p className="text-sm text-slate-500">How accurate are the mountain wave forecasts?</p>
          </div>
          <Link to="/" className="px-3 py-1 bg-slate-200 hover:bg-slate-300 text-slate-700 text-sm">Back to Forecast</Link>
        </div>
      </header>

      <main className="p-4 max-w-4xl mx-auto">
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <p className="text-slate-400">Loading verification data...</p>
          </div>
        ) : (
          <>
            {/* Accuracy Summary */}
            {stats && (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
                {/* Big accuracy number */}
                <div className="bg-white border p-6 flex flex-col items-center justify-center">
                  <p className="text-xs text-slate-500 uppercase tracking-wide mb-1">Accuracy</p>
                  <p className={"text-5xl font-bold " + (
                    stats.accuracy_pct === null ? "text-slate-300" :
                    stats.accuracy_pct >= 75 ? "text-emerald-600" :
                    stats.accuracy_pct >= 50 ? "text-amber-600" : "text-red-600"
                  )}>
                    {stats.accuracy_pct !== null ? stats.accuracy_pct + "%" : "N/A"}
                  </p>
                  <p className="text-xs text-slate-400 mt-1">
                    {stats.verified_days} verified of {stats.total_days} days
                  </p>
                </div>

                {/* Breakdown */}
                <div className="bg-white border p-4">
                  <p className="text-xs text-slate-500 uppercase tracking-wide mb-3">Breakdown</p>
                  <div className="space-y-2">
                    {[
                      { label: "Correct", val: stats.correct, color: "bg-emerald-500" },
                      { label: "Over-predicted", val: stats.over_predicted, color: "bg-amber-500" },
                      { label: "Under-predicted", val: stats.under_predicted, color: "bg-red-500" },
                      { label: "Insufficient data", val: stats.insufficient_data, color: "bg-slate-400" },
                    ].map(function(item) {
                      var pct = stats.total_days > 0 ? Math.round(item.val / stats.total_days * 100) : 0;
                      return (
                        <div key={item.label}>
                          <div className="flex justify-between text-xs mb-0.5">
                            <span>{item.label}</span>
                            <span className="font-mono">{item.val} ({pct}%)</span>
                          </div>
                          <div className="w-full bg-slate-100 h-2">
                            <div className={item.color + " h-2"} style={{ width: pct + "%" }}></div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Chart */}
                <div className="bg-white border p-4">
                  <p className="text-xs text-slate-500 uppercase tracking-wide mb-3">Distribution</p>
                  <ResponsiveContainer width="100%" height={160}>
                    <BarChart data={chartData} layout="vertical">
                      <XAxis type="number" hide />
                      <YAxis type="category" dataKey="name" width={50} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                        {chartData.map(function(entry, idx) {
                          return <Cell key={idx} fill={entry.color} />;
                        })}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            {/* Reliability Over Time */}
            {history.length > 1 && (
              <div className="bg-white border p-4 mb-6">
                <p className="text-xs text-slate-500 uppercase tracking-wide mb-3">Reliability Over Time</p>

                {/* Result timeline — colored dots for each day */}
                <div className="mb-4">
                  <p className="text-[10px] text-slate-400 mb-2">Daily Results (oldest → newest)</p>
                  <div className="flex gap-0.5 flex-wrap">
                    {history.slice().reverse().map(function(row) {
                      var color = RESULT_COLORS[row.verification_result] || "#94a3b8";
                      var label = (row.verification_date || "") + ": " + (RESULT_LABELS[row.verification_result] || row.verification_result);
                      return (
                        <div
                          key={row.verification_date}
                          title={label}
                          style={{ width: 10, height: 10, background: color, borderRadius: 2 }}
                        ></div>
                      );
                    })}
                  </div>
                </div>

                {/* Rolling 7-day accuracy line chart */}
                {(function() {
                  // Sort ascending (oldest first) for the chart
                  var sorted = history.slice().reverse();

                  // Compute rolling 7-day accuracy
                  var trendData = [];
                  for (var i = 0; i < sorted.length; i++) {
                    var windowStart = Math.max(0, i - 6);
                    var windowSlice = sorted.slice(windowStart, i + 1);
                    var correct = 0;
                    var verified = 0;
                    for (var j = 0; j < windowSlice.length; j++) {
                      if (windowSlice[j].verification_result !== "insufficient_data") {
                        verified++;
                        if (windowSlice[j].verification_result === "correct") {
                          correct++;
                        }
                      }
                    }
                    var pct = verified > 0 ? Math.round(correct / verified * 100) : null;
                    trendData.push({
                      date: sorted[i].verification_date ? sorted[i].verification_date.slice(5) : "",
                      accuracy: pct,
                    });
                  }

                  return (
                    <div>
                      <p className="text-[10px] text-slate-400 mb-2">Rolling 7-day accuracy %</p>
                      <ResponsiveContainer width="100%" height={200}>
                        <LineChart data={trendData}>
                          <XAxis dataKey="date" tick={{ fontSize: 10 }} interval="preserveStartEnd" />
                          <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} tickFormatter={function(v) { return v + "%"; }} width={40} />
                          <Tooltip
                            formatter={function(val) { return val !== null ? val + "%" : "N/A"; }}
                            labelFormatter={function(label) { return "Date: " + label; }}
                          />
                          <Line
                            type="monotone"
                            dataKey="accuracy"
                            stroke="#0369A1"
                            strokeWidth={2}
                            dot={{ r: 3, fill: "#0369A1" }}
                            connectNulls
                          />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  );
                })()}
              </div>
            )}

            {/* Lead-Time Accuracy */}
            {leadChartData.length > 0 && (
              <div className="bg-white border p-4 mb-6">
                <p className="text-xs text-slate-500 uppercase tracking-wide mb-1">Forecast Accuracy by Lead Time</p>
                <p className="text-[10px] text-slate-400 mb-4">How accurate are forecasts 1-6 days out? Based on stored daily snapshots vs PIREPs.</p>

                <ResponsiveContainer width="100%" height={220}>
                  <BarChart data={leadChartData} margin={{ top: 5, right: 20, bottom: 5, left: 0 }}>
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} tickFormatter={function(v) { return v + "%"; }} width={45} />
                    <Tooltip
                      formatter={function(val, name) {
                        if (name === "accuracy") return val !== null ? val + "%" : "N/A";
                        return val;
                      }}
                      labelFormatter={function(label) { return "Lead: " + label; }}
                    />
                    <Bar dataKey="accuracy" radius={[4, 4, 0, 0]}>
                      {leadChartData.map(function(entry, idx) {
                        return <Cell key={idx} fill={entry.color} />;
                      })}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>

                <LeadTimeTable leadStats={leadStats} />
              </div>
            )}

            {/* Actions */}
            <div className="bg-white border p-4 mb-6">
              <p className="text-xs text-slate-500 uppercase tracking-wide mb-3">Actions</p>
              <div className="flex gap-3 flex-wrap items-end">
                <button
                  onClick={handleFetchPireps}
                  disabled={fetching}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm disabled:opacity-50"
                >
                  {fetching ? "Fetching..." : "Fetch PIREPs Now"}
                </button>
                <div className="flex gap-2 items-end">
                  <div>
                    <label className="text-xs text-slate-500 block mb-1">Date (YYYY-MM-DD)</label>
                    <input
                      type="date"
                      value={computeDate}
                      onChange={function(e) { setComputeDate(e.target.value); }}
                      className="border px-2 py-1.5 text-sm"
                    />
                  </div>
                  <button
                    onClick={handleCompute}
                    disabled={computing || !computeDate}
                    className="px-4 py-2 bg-slate-700 hover:bg-slate-800 text-white text-sm disabled:opacity-50"
                  >
                    {computing ? "Computing..." : "Compute Verification"}
                  </button>
                </div>
              </div>
              {message && (
                <p className="mt-3 text-sm text-slate-600 bg-slate-50 border px-3 py-2">{message}</p>
              )}
            </div>

            {/* History Table */}
            <div className="bg-white border overflow-hidden mb-6">
              <div className="p-3 border-b bg-slate-50">
                <h3 className="font-bold text-sm">Verification History</h3>
                <p className="text-xs text-slate-400">Last {history.length} days</p>
              </div>
              {history.length === 0 ? (
                <div className="p-8 text-center text-slate-400 text-sm">
                  No verification data yet. Fetch PIREPs and compute verification to get started.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b bg-slate-50">
                        <th className="p-2 text-left">Date</th>
                        <th className="p-2 text-left">Forecast</th>
                        <th className="p-2 text-left">PIREPs</th>
                        <th className="p-2 text-left">Turb PIREPs</th>
                        <th className="p-2 text-left">Max Turb</th>
                        <th className="p-2 text-left">AIRMET</th>
                        <th className="p-2 text-left">Result</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history.map(function(row) {
                        var resultColor = RESULT_COLORS[row.verification_result] || "#94a3b8";
                        var resultLabel = RESULT_LABELS[row.verification_result] || row.verification_result;
                        var fcBg = row.forecast_status === "danger" ? "bg-red-100 text-red-700" :
                                   row.forecast_status === "caution" ? "bg-amber-100 text-amber-700" :
                                   "bg-emerald-100 text-emerald-700";
                        return (
                          <tr key={row.verification_date} className="border-b hover:bg-slate-50">
                            <td className="p-2 font-mono">{row.verification_date}</td>
                            <td className="p-2">
                              <span className={"px-1.5 py-0.5 text-[10px] font-bold uppercase " + fcBg}>
                                {row.forecast_status}
                              </span>
                            </td>
                            <td className="p-2 font-mono">{row.pirep_count}</td>
                            <td className="p-2 font-mono">{row.turb_pirep_count}</td>
                            <td className="p-2 font-mono">{row.max_turb_intensity || "—"}</td>
                            <td className="p-2">{row.had_turb_airmet ? "Yes" : "No"}</td>
                            <td className="p-2">
                              <span className="flex items-center gap-1">
                                <span className="inline-block w-2 h-2 rounded-full" style={{ background: resultColor }}></span>
                                <span className="font-medium">{resultLabel}</span>
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        )}
      </main>

      <footer className="p-4">
        <div className="bg-white border p-3 flex gap-4 text-sm flex-wrap">
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-emerald-500"></span> Correct</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-amber-500"></span> Over-predicted</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-red-500"></span> Under-predicted</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 bg-slate-400"></span> Insufficient Data</span>
        </div>
      </footer>
    </div>
  );
}

export default App;
