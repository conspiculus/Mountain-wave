import { Link } from "react-router-dom";
import { MapContainer, TileLayer, Marker, Popup } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

// Fix default marker icons for webpack (react-leaflet workaround)
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: require("leaflet/dist/images/marker-icon-2x.png"),
  iconUrl: require("leaflet/dist/images/marker-icon.png"),
  shadowUrl: require("leaflet/dist/images/marker-shadow.png"),
});

var MOUNTAIN_POINTS = [
  { id: "longs",    name: "Longs Peak",     lat: 40.2549, lon: -105.6155, elev: "14,259 ft" },
  { id: "berthoud", name: "Berthoud Pass",   lat: 39.7983, lon: -105.7774, elev: "11,315 ft" },
  { id: "evans",    name: "Mt. Evans",       lat: 39.5883, lon: -105.6438, elev: "14,265 ft" },
  { id: "midpoint", name: "Evans-Pikes Mid", lat: 39.2146, lon: -105.3431, elev: "~12,000 ft" },
  { id: "pikes",    name: "Pikes Peak",      lat: 38.8409, lon: -105.0423, elev: "14,115 ft" },
];

function WindRoseSVG() {
  var cx = 150;
  var cy = 150;
  var r = 120;

  // Convert degrees to SVG arc coordinates
  // 0° = North (top), clockwise
  function degToXY(deg, radius) {
    var rad = (deg - 90) * Math.PI / 180;
    return {
      x: cx + radius * Math.cos(rad),
      y: cy + radius * Math.sin(rad),
    };
  }

  function arcPath(startDeg, endDeg, outerR, innerR) {
    var s1 = degToXY(startDeg, outerR);
    var e1 = degToXY(endDeg, outerR);
    var s2 = degToXY(endDeg, innerR);
    var e2 = degToXY(startDeg, innerR);
    var largeArc = (endDeg - startDeg) > 180 ? 1 : 0;
    return [
      "M", s1.x, s1.y,
      "A", outerR, outerR, 0, largeArc, 1, e1.x, e1.y,
      "L", s2.x, s2.y,
      "A", innerR, innerR, 0, largeArc, 0, e2.x, e2.y,
      "Z",
    ].join(" ");
  }

  // Cardinal direction labels
  var cardinals = [
    { label: "N", deg: 0 },
    { label: "E", deg: 90 },
    { label: "S", deg: 180 },
    { label: "W", deg: 270 },
  ];

  return (
    <svg viewBox="0 0 300 300" width="260" height="260" xmlns="http://www.w3.org/2000/svg">
      {/* Background circle */}
      <circle cx={cx} cy={cy} r={r} fill="none" stroke="#e2e8f0" strokeWidth="1" />
      <circle cx={cx} cy={cy} r={r * 0.55} fill="none" stroke="#e2e8f0" strokeWidth="1" />

      {/* Caution arc: 240°–300° (within 30° of west) */}
      <path d={arcPath(240, 300, r, r * 0.55)} fill="#f59e0b" opacity="0.3" />
      <path d={arcPath(240, 300, r, r * 0.55)} fill="none" stroke="#f59e0b" strokeWidth="1.5" />

      {/* Danger arc: 255°–285° (within 15° of west) */}
      <path d={arcPath(255, 285, r, r * 0.55)} fill="#ef4444" opacity="0.4" />
      <path d={arcPath(255, 285, r, r * 0.55)} fill="none" stroke="#ef4444" strokeWidth="1.5" />

      {/* Cross hairs */}
      <line x1={cx} y1={cy - r - 5} x2={cx} y2={cy + r + 5} stroke="#cbd5e1" strokeWidth="0.5" />
      <line x1={cx - r - 5} y1={cy} x2={cx + r + 5} y2={cy} stroke="#cbd5e1" strokeWidth="0.5" />

      {/* Center dot */}
      <circle cx={cx} cy={cy} r="3" fill="#334155" />

      {/* Cardinal labels */}
      {cardinals.map(function(c) {
        var pos = degToXY(c.deg, r + 16);
        return (
          <text key={c.label} x={pos.x} y={pos.y} textAnchor="middle" dominantBaseline="central"
            fontSize="13" fontWeight="bold" fill="#334155"
          >{c.label}</text>
        );
      })}

      {/* 270° label */}
      <text x={cx - r * 0.77} y={cy + r * 0.35} textAnchor="middle" fontSize="9" fill="#ef4444" fontWeight="600">
        270°
      </text>

      {/* Legend labels on arcs */}
      <text x={cx - r * 0.25} y={cy - r * 0.75} textAnchor="middle" fontSize="8" fill="#92400e" fontWeight="600" transform={"rotate(-30," + (cx - r * 0.25) + "," + (cy - r * 0.75) + ")"}>
        CAUTION
      </text>
      <text x={cx - r * 0.82} y={cy - r * 0.28} textAnchor="middle" fontSize="8" fill="#991b1b" fontWeight="600" transform={"rotate(-75," + (cx - r * 0.82) + "," + (cy - r * 0.28) + ")"}>
        DANGER
      </text>
    </svg>
  );
}


function AboutData() {
  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-white border-b p-4">
        <div className="flex justify-between items-start">
          <div>
            <h1 className="font-bold text-xl uppercase">About This Data</h1>
            <p className="text-sm text-slate-500">Data sources, collection points, and algorithm</p>
          </div>
          <Link to="/" className="px-3 py-1 bg-slate-200 hover:bg-slate-300 text-slate-700 text-sm">Back to Forecast</Link>
        </div>
      </header>

      <main className="p-4 max-w-4xl mx-auto">

        {/* Section A — Data Source */}
        <div className="bg-white border p-6 mb-6">
          <h2 className="text-sm font-bold text-slate-600 uppercase tracking-wide mb-3">Data Source</h2>
          <div className="text-sm text-slate-700 space-y-3">
            <p>
              Wind and temperature data comes from the <a href="https://open-meteo.com/" target="_blank" rel="noreferrer" className="text-blue-600 hover:text-blue-800 underline">Open-Meteo</a> free
              weather API. We pull hourly forecasts at the <strong>600 hPa pressure level</strong> (~14,250 ft MSL), which closely matches
              the altitude of Colorado's highest peaks and the critical level for mountain wave formation.
            </p>
            <p>
              The API provides 7-day hourly forecasts for wind speed, wind direction, and temperature at five
              reference points along the Colorado Front Range. These five values are vector-averaged to produce
              a single representative wind for each hour. The app refreshes every 5 minutes and caches the
              most recent API response.
            </p>
          </div>
        </div>

        {/* Section B — Map */}
        <div className="bg-white border p-6 mb-6">
          <h2 className="text-sm font-bold text-slate-600 uppercase tracking-wide mb-3">Collection Points</h2>
          <p className="text-sm text-slate-500 mb-4">
            Five reference points span the Front Range from Longs Peak (north) to Pikes Peak (south).
            Wind data is sampled at the nearest Open-Meteo grid point to each location.
          </p>
          <div style={{ height: 420 }}>
            <MapContainer
              center={[39.5, -105.5]}
              zoom={8}
              scrollWheelZoom={true}
              style={{ height: "100%", width: "100%" }}
            >
              <TileLayer
                attribution='Tiles &copy; <a href="https://www.esri.com/">Esri</a> &mdash; Sources: Esri, USGS, NOAA'
                url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}"
              />
              {MOUNTAIN_POINTS.map(function(pt) {
                return (
                  <Marker key={pt.id} position={[pt.lat, pt.lon]}>
                    <Popup>
                      <strong>{pt.name}</strong><br />
                      {pt.lat.toFixed(4)}°N, {Math.abs(pt.lon).toFixed(4)}°W<br />
                      Elevation: {pt.elev}
                    </Popup>
                  </Marker>
                );
              })}
            </MapContainer>
          </div>

          {/* Points table */}
          <div className="overflow-x-auto mt-4">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b bg-slate-50">
                  <th className="p-2 text-left">Point</th>
                  <th className="p-2 text-left">Latitude</th>
                  <th className="p-2 text-left">Longitude</th>
                  <th className="p-2 text-left">Elevation</th>
                </tr>
              </thead>
              <tbody>
                {MOUNTAIN_POINTS.map(function(pt) {
                  return (
                    <tr key={pt.id} className="border-b hover:bg-slate-50">
                      <td className="p-2 font-medium">{pt.name}</td>
                      <td className="p-2 font-mono">{pt.lat.toFixed(4)}°N</td>
                      <td className="p-2 font-mono">{Math.abs(pt.lon).toFixed(4)}°W</td>
                      <td className="p-2 font-mono">{pt.elev}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Section C — Algorithm */}
        <div className="bg-white border p-6 mb-6">
          <h2 className="text-sm font-bold text-slate-600 uppercase tracking-wide mb-3">Risk Algorithm</h2>
          <p className="text-sm text-slate-500 mb-4">
            Mountain waves form when strong winds blow perpendicular to a mountain range. Along
            Colorado's Front Range, the critical direction is <strong>due west (270°)</strong>. The
            algorithm evaluates both wind direction and speed to classify each hour.
          </p>

          <div className="flex flex-col md:flex-row gap-6 items-start">
            {/* Wind rose diagram */}
            <div className="flex-shrink-0">
              <WindRoseSVG />
              <p className="text-[10px] text-slate-400 text-center mt-1">Wind direction thresholds (from)</p>
            </div>

            {/* Threshold table */}
            <div className="flex-1">
              <table className="w-full text-sm border">
                <thead>
                  <tr className="bg-slate-50 border-b">
                    <th className="p-3 text-left">Status</th>
                    <th className="p-3 text-left">Criteria</th>
                  </tr>
                </thead>
                <tbody>
                  <tr className="border-b">
                    <td className="p-3">
                      <span className="inline-flex items-center gap-1.5">
                        <span className="w-3 h-3 bg-red-500"></span>
                        <span className="font-bold text-red-700">HIGH RISK</span>
                      </span>
                    </td>
                    <td className="p-3 text-slate-700">
                      Wind speed <strong>&ge;30 kts</strong> AND direction within <strong>15°</strong> of west (255°–285°)
                    </td>
                  </tr>
                  <tr className="border-b">
                    <td className="p-3">
                      <span className="inline-flex items-center gap-1.5">
                        <span className="w-3 h-3 bg-amber-500"></span>
                        <span className="font-bold text-amber-700">CAUTION</span>
                      </span>
                    </td>
                    <td className="p-3 text-slate-700">
                      Wind speed <strong>20–30 kts</strong> AND direction within <strong>30°</strong> of west (240°–300°)<br />
                      <span className="text-slate-500">OR</span> wind speed <strong>&ge;40 kts</strong> from any direction
                    </td>
                  </tr>
                  <tr>
                    <td className="p-3">
                      <span className="inline-flex items-center gap-1.5">
                        <span className="w-3 h-3 bg-emerald-500"></span>
                        <span className="font-bold text-emerald-700">LOW RISK</span>
                      </span>
                    </td>
                    <td className="p-3 text-slate-700">
                      Everything else
                    </td>
                  </tr>
                </tbody>
              </table>

              <div className="mt-4 text-xs text-slate-500 space-y-1">
                <p><strong>Daily status</strong> is determined by the peak (worst) hour in each day.</p>
                <p><strong>Vector averaging</strong> — wind components from all 5 points are averaged (u/v decomposition) to give a single representative wind for each hour.</p>
              </div>
            </div>
          </div>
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

export default AboutData;
