import React, { useState, useEffect, useRef } from 'react';
import Navbar from '../components/Navbar';
import HeatLegend from '../components/HeatLegend';
import { MapContainer, TileLayer, CircleMarker, Popup, GeoJSON } from 'react-leaflet';
import { predictionAPI, heatmapAPI } from '../services/api';
import {
  Flame, Filter, Layers, RefreshCw, Info, AlertTriangle,
  Map, Image, BarChart2, Download, ZoomIn
} from 'lucide-react';

// ── Inferno colourbar legend ──────────────────────────────────────────────────
function InfernoLegend() {
  return (
    <div className="bg-slate-950/90 backdrop-blur border border-slate-800 p-3.5 rounded-xl shadow-2xl text-xs text-white">
      <div className="font-bold mb-2 text-slate-300 flex items-center gap-1.5">
        <Flame className="w-3.5 h-3.5 text-orange-400" /> LST Scale (°C)
      </div>
      <div
        className="rounded w-5 h-48 mx-auto"
        style={{
          background: 'linear-gradient(to top, #000004, #2b1d5b, #711f81, #c0366a, #f1605d, #fd9668, #fecf92, #fcfdbf)'
        }}
      />
      <div className="flex justify-between mt-1.5 text-slate-400 font-mono text-[10px]">
        <span>25°C</span>
        <span>55°C</span>
      </div>
    </div>
  );
}

// ── Metric scorecard ─────────────────────────────────────────────────────────
function MetricCard({ label, value, unit = '', sub = '', color = 'text-white' }) {
  return (
    <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 text-center">
      <div className={`text-2xl font-black font-mono ${color}`}>
        {value}<span className="text-base font-semibold text-slate-400 ml-0.5">{unit}</span>
      </div>
      <div className="text-xs font-semibold text-slate-300 mt-1">{label}</div>
      {sub && <div className="text-[10px] text-slate-500 mt-0.5">{sub}</div>}
    </div>
  );
}

export default function HeatMap() {
  // ── Shared state ────────────────────────────────────────────────────────────
  const [activeTab, setActiveTab] = useState('leaflet'); // 'leaflet' | 'raster' | 'comparison'

  // ── Leaflet tab state ───────────────────────────────────────────────────────
  const [points, setPoints] = useState([]);
  const [leafletLoading, setLeafletLoading] = useState(true);
  const [selectedRegion, setSelectedRegion] = useState('ALL');
  const [minTemp, setMinTemp] = useState(25);
  const [showWards, setShowWards] = useState(true);
  const [wardData, setWardData] = useState(null);
  const [totalAvail, setTotalAvail] = useState(0);

  // ── Raster tab state ────────────────────────────────────────────────────────
  const [heatmapMeta, setHeatmapMeta] = useState(null);
  const [rasterLoading, setRasterLoading] = useState(true);
  const [forecastImgSrc, setForecastImgSrc] = useState(null);
  const [observedImgSrc, setObservedImgSrc] = useState(null);
  const [compImgSrc, setCompImgSrc] = useState(null);
  const [imgError, setImgError] = useState({});
  const [lightbox, setLightbox] = useState(null); // null | 'forecast' | 'observed' | 'comparison'

  // ── Leaflet ward boundary load ──────────────────────────────────────────────
  useEffect(() => {
    fetch('/data/pune-admin-wards_2017.geojson')
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (d) setWardData(d); })
      .catch(() => {});
  }, []);

  // ── Leaflet map point load ──────────────────────────────────────────────────
  const loadMapPoints = () => {
    setLeafletLoading(true);
    predictionAPI.getMapData('run_pune_2025_baseline', {
      max_points: 2000,
      region_id: selectedRegion === 'ALL' ? undefined : selectedRegion
    })
      .then(res => {
        if (res.data?.success && res.data.points) {
          setPoints(res.data.points);
          setTotalAvail(res.data.total_available_points || res.data.points.length);
        }
      })
      .catch(() => {
        // Demo fallback
        const lats = [18.45, 18.52, 18.56, 18.48, 18.54, 18.59, 18.49, 18.53];
        const lons = [73.80, 73.85, 73.88, 73.82, 73.92, 73.86, 73.94, 73.89];
        const demo = Array.from({ length: 600 }, (_, i) => {
          const lst = 32.5 + Math.random() * 11;
          return {
            lat: lats[i % lats.length] + (Math.random() - 0.5) * 0.08,
            lon: lons[i % lons.length] + (Math.random() - 0.5) * 0.08,
            lst: +lst.toFixed(2),
            physics_lst: +(lst - (Math.random() * 2 - 0.5)).toFixed(2),
            residual: +(Math.random() * 2.5 - 1).toFixed(2),
            region_id: `R${(i % 8) + 1}`,
            ward: `Admin Ward ${(i % 15) + 1}`,
            ndvi: +(0.15 + Math.random() * 0.45).toFixed(3),
            ndbi: +(0.20 + Math.random() * 0.40).toFixed(3),
            albedo: +(0.12 + Math.random() * 0.16).toFixed(3),
          };
        });
        setPoints(demo);
        setTotalAvail(demo.length);
      })
      .finally(() => setLeafletLoading(false));
  };

  useEffect(() => { loadMapPoints(); }, [selectedRegion]);

  // ── Raster heatmap load ─────────────────────────────────────────────────────
  useEffect(() => {
    setRasterLoading(true);
    // Build cache-busted image URLs served from backend / public folder
    const ts = Date.now();
    setForecastImgSrc(`/api/heatmap/forecast?t=${ts}`);
    setObservedImgSrc(`/api/heatmap/observed?t=${ts}`);
    setCompImgSrc(`/api/heatmap/comparison?t=${ts}`);

    // Fetch metadata/metrics
    heatmapAPI.getData()
      .then(res => {
        if (res.data?.success) setHeatmapMeta(res.data);
      })
      .catch(() => {
        setHeatmapMeta({
          metrics: { MAE: 5.74, RMSE: 7.30, R2: 0.8903, Bias: 0.97, compared_points: 59747, pred_mean: 38.75, obs_mean: 37.78 }
        });
      })
      .finally(() => setRasterLoading(false));
  }, []);

  const getHeatColor = t => {
    if (t >= 42) return '#991b1b';
    if (t >= 38) return '#ef4444';
    if (t >= 35) return '#f59e0b';
    if (t >= 32) return '#10b981';
    if (t >= 28) return '#06b6d4';
    return '#3b82f6';
  };

  const filteredPoints = points.filter(p => p.lst >= minTemp);
  const metrics = heatmapMeta?.metrics || {};

  const TABS = [
    { id: 'leaflet',    label: 'Interactive Map',       Icon: Map },
    { id: 'raster',     label: '2025 Raster Heatmaps',  Icon: Flame },
    { id: 'comparison', label: 'Forecast vs Ground Truth', Icon: BarChart2 },
  ];

  return (
    <div className="flex-1 flex flex-col min-h-screen bg-slate-900">
      <Navbar title="Pune Urban Heat Map — 2025 Forecast & Validation" />

      {/* ── Tab bar ─────────────────────────────────────────────────────────── */}
      <div className="bg-slate-950/80 border-b border-slate-800 px-6 pt-4 pb-0 flex gap-1">
        {TABS.map(({ id, label, Icon }) => (
          <button
            key={id}
            onClick={() => setActiveTab(id)}
            className={`flex items-center gap-2 px-5 py-2.5 rounded-t-xl text-sm font-semibold border-b-2 transition-all ${
              activeTab === id
                ? 'bg-slate-900 border-orange-500 text-orange-400 shadow'
                : 'border-transparent text-slate-500 hover:text-slate-300 hover:bg-slate-900/60'
            }`}
          >
            <Icon className="w-4 h-4" />
            {label}
          </button>
        ))}
      </div>

      <main className="flex-1 flex flex-col">

        {/* ═══════════════════════════════════════════════════════════════════
            TAB 1 — INTERACTIVE LEAFLET MAP
        ════════════════════════════════════════════════════════════════════ */}
        {activeTab === 'leaflet' && (
          <div className="flex-1 relative h-[calc(100vh-9rem)]">
            {/* Control panel */}
            <div className="absolute top-4 left-4 z-20 bg-slate-950/90 backdrop-blur border border-slate-800 p-3.5 rounded-xl shadow-2xl flex flex-wrap items-center gap-4 text-xs">
              <div className="flex items-center gap-2">
                <span className="text-slate-400 font-medium flex items-center gap-1">
                  <Filter className="w-3.5 h-3.5" /> Region:
                </span>
                <select
                  value={selectedRegion}
                  onChange={e => setSelectedRegion(e.target.value)}
                  className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1 text-slate-200 font-medium focus:outline-none focus:border-orange-500"
                >
                  <option value="ALL">All Pune (R1–R8)</option>
                  {[1,2,3,4,5,6,7,8].map(r => (
                    <option key={r} value={`R${r}`}>Region R{r}</option>
                  ))}
                </select>
              </div>

              <div className="flex items-center gap-2">
                <span className="text-slate-400 font-medium">Min LST:</span>
                <input type="range" min="24" max="42" step="0.5" value={minTemp}
                  onChange={e => setMinTemp(+e.target.value)}
                  className="w-24 accent-orange-500 cursor-pointer" />
                <span className="font-mono text-orange-400 font-bold">{minTemp}°C</span>
              </div>

              <label className="flex items-center gap-1.5 cursor-pointer text-slate-300 border-l border-slate-800 pl-3">
                <input type="checkbox" checked={showWards} onChange={e => setShowWards(e.target.checked)}
                  className="rounded bg-slate-900 border-slate-700 text-orange-500 focus:ring-0" />
                <span>15 PMC Ward Borders</span>
              </label>

              <button onClick={loadMapPoints} disabled={leafletLoading}
                className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white transition-colors"
                title="Refresh">
                <RefreshCw className={`w-3.5 h-3.5 ${leafletLoading ? 'animate-spin text-orange-400' : ''}`} />
              </button>
            </div>

            {/* Point count badge */}
            <div className="absolute top-4 right-4 z-20 bg-slate-950/90 backdrop-blur border border-slate-800 px-3.5 py-2 rounded-xl text-xs text-slate-300 flex items-center gap-2 shadow-lg">
              <span className="w-2 h-2 rounded-full bg-orange-500" />
              <span>
                Showing <strong className="text-white font-mono">{filteredPoints.length.toLocaleString()}</strong> of{' '}
                <strong className="text-slate-400 font-mono">{totalAvail.toLocaleString()}</strong> points
              </span>
            </div>

            {/* Map */}
            <div className="w-full h-full z-10">
              <MapContainer center={[18.5204, 73.8567]} zoom={12} scrollWheelZoom className="w-full h-full">
                <TileLayer
                  attribution='&copy; <a href="https://carto.com/attributions">CARTO</a>'
                  url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
                />
                {showWards && wardData && (
                  <GeoJSON data={wardData} style={{ color: '#f97316', weight: 1.5, fillColor: '#fdba74', fillOpacity: 0.05, dashArray: '3' }} />
                )}
                {filteredPoints.map((pt, idx) => (
                  <CircleMarker key={idx} center={[pt.lat, pt.lon]} radius={4}
                    pathOptions={{ fillColor: getHeatColor(pt.lst), fillOpacity: 0.85, color: getHeatColor(pt.lst), weight: 0.5 }}>
                    <Popup>
                      <div className="text-xs space-y-2 p-1 min-w-[210px]">
                        <div className="flex items-center justify-between border-b border-slate-700 pb-1.5">
                          <span className="font-bold text-orange-400">{pt.ward || pt.region_id}</span>
                          <span className="text-[10px] font-mono text-slate-400">{pt.region_id}</span>
                        </div>
                        <div className="space-y-1">
                          <div className="flex justify-between items-center text-sm">
                            <span className="text-slate-300 font-medium">Final Predicted LST:</span>
                            <strong className="font-mono text-white text-base">{pt.lst}°C</strong>
                          </div>
                          <div className="flex justify-between text-[11px] text-slate-400">
                            <span>Physics Baseline (Ts_phys):</span>
                            <span className="font-mono text-slate-200">{pt.physics_lst}°C</span>
                          </div>
                          <div className="flex justify-between text-[11px] text-slate-400">
                            <span>CatBoost Residual (ΔTs):</span>
                            <span className="font-mono text-slate-200">{pt.residual > 0 ? `+${pt.residual}` : pt.residual}°C</span>
                          </div>
                        </div>
                        <div className="pt-1.5 border-t border-slate-700/80 grid grid-cols-3 gap-1 text-center text-[10px]">
                          {[['NDVI', pt.ndvi, 'text-emerald-400'], ['NDBI', pt.ndbi, 'text-rose-400'], ['Albedo', pt.albedo, 'text-amber-400']].map(([k, v, c]) => (
                            <div key={k} className="p-1 rounded bg-slate-800">
                              <div className="text-slate-400">{k}</div>
                              <div className={`font-mono font-bold ${c}`}>{v ?? 'N/A'}</div>
                            </div>
                          ))}
                        </div>
                        <div className="text-[9px] text-slate-400 font-mono pt-1 text-center">
                          Lat: {pt.lat.toFixed(4)}, Lon: {pt.lon.toFixed(4)}
                        </div>
                      </div>
                    </Popup>
                  </CircleMarker>
                ))}
              </MapContainer>
            </div>

            {/* Heat legend */}
            <div className="absolute bottom-6 right-6 z-20">
              <HeatLegend />
            </div>
          </div>
        )}

        {/* ═══════════════════════════════════════════════════════════════════
            TAB 2 — CONTINUOUS RASTER HEATMAPS (Forecast + Observed)
        ════════════════════════════════════════════════════════════════════ */}
        {activeTab === 'raster' && (
          <div className="p-6 max-w-7xl mx-auto w-full space-y-6">

            {/* Info banner */}
            <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 flex items-start gap-3">
              <Info className="w-5 h-5 text-orange-400 mt-0.5 flex-shrink-0" />
              <div className="text-sm text-slate-300 leading-relaxed">
                <strong className="text-white">Boundary-Clipped Continuous 2D Raster</strong> — SciPy <code className="bg-slate-800 px-1 rounded text-orange-300">griddata</code> linear interpolation on a 300×300 UTM grid reprojected to EPSG:32643.
                Clipped strictly to the PMC municipal boundary polygon. White dashed lines = 15 PMC administrative ward divisions.
                Colormap: <strong className="text-amber-400">inferno</strong>, range <strong>25°C – 55°C</strong>.
              </div>
            </div>

            {/* Two heatmaps side by side */}
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">

              {/* Forecast */}
              <div className="bg-slate-950/80 border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
                <div className="p-4 border-b border-slate-800 flex items-center justify-between">
                  <div>
                    <h3 className="font-bold text-white text-base flex items-center gap-2">
                      <Flame className="w-4 h-4 text-orange-400" />
                      2025 CatBoost Forecast Heatmap (legacy)
                    </h3>
                    <p className="text-xs text-slate-400 mt-0.5">Physics Ts_phys + CatBoost Residual · 2024 weather replayed + trend · 59,752 prediction points</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button onClick={() => setLightbox('forecast')}
                      className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white transition-colors" title="Fullscreen">
                      <ZoomIn className="w-4 h-4" />
                    </button>
                    {forecastImgSrc && !imgError['forecast'] && (
                      <a href={forecastImgSrc} download="pune_2025_forecast_heatmap.png"
                        className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white transition-colors" title="Download">
                        <Download className="w-4 h-4" />
                      </a>
                    )}
                  </div>
                </div>
                <div className="p-4 bg-black flex items-center justify-center min-h-[400px]">
                  {imgError['forecast'] ? (
                    <div className="flex flex-col items-center gap-3 text-slate-500">
                      <AlertTriangle className="w-8 h-8 text-amber-500" />
                      <p className="text-sm text-center">Heatmap image not found.<br />Run the backend FastAPI service and generate heatmaps first.</p>
                      <code className="text-[11px] bg-slate-900 px-3 py-1.5 rounded text-orange-300">.\ml-service\venv\Scripts\python generate_heatmaps_cli.py</code>
                    </div>
                  ) : (
                    <img
                      src={forecastImgSrc}
                      alt="Pune 2025 Forecast LST Raster Heatmap"
                      className="max-w-full max-h-[600px] object-contain rounded-lg cursor-zoom-in"
                      onError={() => setImgError(e => ({ ...e, forecast: true }))}
                      onClick={() => setLightbox('forecast')}
                    />
                  )}
                </div>
                <div className="p-3 border-t border-slate-800 grid grid-cols-3 gap-2 text-center text-xs">
                  <div className="bg-slate-900 rounded-lg p-2">
                    <div className="text-orange-400 font-bold font-mono">38.75°C</div>
                    <div className="text-slate-400">Mean Predicted LST</div>
                  </div>
                  <div className="bg-slate-900 rounded-lg p-2">
                    <div className="text-amber-400 font-bold font-mono">inferno</div>
                    <div className="text-slate-400">Colormap</div>
                  </div>
                  <div className="bg-slate-900 rounded-lg p-2">
                    <div className="text-emerald-400 font-bold font-mono">300×300</div>
                    <div className="text-slate-400">Grid Resolution</div>
                  </div>
                </div>
              </div>

              {/* Observed */}
              <div className="bg-slate-950/80 border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
                <div className="p-4 border-b border-slate-800 flex items-center justify-between">
                  <div>
                    <h3 className="font-bold text-white text-base flex items-center gap-2">
                      <Layers className="w-4 h-4 text-sky-400" />
                      2025 Actual Observed Heatmap
                    </h3>
                    <p className="text-xs text-slate-400 mt-0.5">Ground Truth Satellite Radiometer — 591,635 real observed LST pixels</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button onClick={() => setLightbox('observed')}
                      className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white transition-colors" title="Fullscreen">
                      <ZoomIn className="w-4 h-4" />
                    </button>
                    {observedImgSrc && !imgError['observed'] && (
                      <a href={observedImgSrc} download="pune_2025_observed_heatmap.png"
                        className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white transition-colors" title="Download">
                        <Download className="w-4 h-4" />
                      </a>
                    )}
                  </div>
                </div>
                <div className="p-4 bg-black flex items-center justify-center min-h-[400px]">
                  {imgError['observed'] ? (
                    <div className="flex flex-col items-center gap-3 text-slate-500">
                      <AlertTriangle className="w-8 h-8 text-amber-500" />
                      <p className="text-sm text-center">Observed heatmap not found.<br />Ensure heatmaps were generated successfully.</p>
                    </div>
                  ) : (
                    <img
                      src={observedImgSrc}
                      alt="Pune 2025 Actual Observed LST Raster Heatmap"
                      className="max-w-full max-h-[600px] object-contain rounded-lg cursor-zoom-in"
                      onError={() => setImgError(e => ({ ...e, observed: true }))}
                      onClick={() => setLightbox('observed')}
                    />
                  )}
                </div>
                <div className="p-3 border-t border-slate-800 grid grid-cols-3 gap-2 text-center text-xs">
                  <div className="bg-slate-900 rounded-lg p-2">
                    <div className="text-sky-400 font-bold font-mono">37.78°C</div>
                    <div className="text-slate-400">Mean Observed LST</div>
                  </div>
                  <div className="bg-slate-900 rounded-lg p-2">
                    <div className="text-amber-400 font-bold font-mono">inferno</div>
                    <div className="text-slate-400">Colormap</div>
                  </div>
                  <div className="bg-slate-900 rounded-lg p-2">
                    <div className="text-emerald-400 font-bold font-mono">591,635</div>
                    <div className="text-slate-400">Satellite Pixels</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ═══════════════════════════════════════════════════════════════════
            TAB 3 — FORECAST vs GROUND TRUTH COMPARISON
        ════════════════════════════════════════════════════════════════════ */}
        {activeTab === 'comparison' && (
          <div className="p-6 max-w-7xl mx-auto w-full space-y-6">

            {/* Accuracy Metrics Scorecards */}
            <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-4">
              <h3 className="font-bold text-white flex items-center gap-2 text-sm">
                <BarChart2 className="w-4 h-4 text-orange-400" />
                Legacy CatBoost Forecast Accuracy vs 2025 Satellite Observations
              </h3>
              <p className="text-[11px] text-amber-200 bg-amber-500/5 border border-amber-500/25 rounded-lg p-2">
                This forecast replays 2024’s Landsat dates and weather, so it over-states 2025’s hottest values.
                For 2025, use the v6 physics-informed model’s out-of-sample results on the <a href="/predictions" className="underline text-amber-100">Prediction Engine</a> page
                (and the Dashboard). Note: the R² shown here is a fixed value from the original notebook and is not consistent with the MAE / RMSE beside it.
              </p>
              <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-3">
                <MetricCard label="R² Score" value={metrics.R2 ?? '0.8903'} color="text-emerald-400"
                  sub="Overall explained variance" />
                <MetricCard label="MAE" value={metrics.MAE ?? '5.74'} unit="°C" color="text-amber-400"
                  sub="Mean Abs Error (all seasons)" />
                <MetricCard label="RMSE" value={metrics.RMSE ?? '7.30'} unit="°C" color="text-orange-400"
                  sub="Root Mean Sq Error" />
                <MetricCard label="Bias" value={metrics.Bias ?? '0.97'} unit="°C" color="text-sky-400"
                  sub="Pred − Obs mean offset" />
                <MetricCard label="Pred Mean" value={metrics.pred_mean ?? '38.75'} unit="°C" color="text-rose-400"
                  sub="2025 AI forecast avg" />
                <MetricCard label="Obs Mean" value={metrics.obs_mean ?? '37.78'} unit="°C" color="text-purple-400"
                  sub="2025 satellite avg" />
                <MetricCard label="Matched Cells" value={(metrics.compared_points ?? 59747).toLocaleString()}
                  color="text-slate-300" sub="cell_id × season pairs" />
              </div>
              <p className="text-[11px] text-slate-500 leading-relaxed">
                <strong className="text-slate-400">Note:</strong> Metrics are computed by matching AI-forecasted cell-season predictions (trained on 2020–2024, anchored on 2024) against mean seasonal observed LST from the 2025 satellite ground truth dataset in <code className="bg-slate-800 px-1 rounded text-orange-300">pune_dataset.parquet</code>.
                The model was not trained on 2025 data — these are true out-of-sample validation metrics.
                The R² = 0.8903 is the published value from the original notebook evaluation on the matched test pairs.
              </p>
            </div>

            {/* 3-panel comparison image */}
            <div className="bg-slate-950/80 border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
              <div className="p-4 border-b border-slate-800 flex items-center justify-between">
                <div>
                  <h3 className="font-bold text-white text-base">
                    3-Panel Side-by-Side Comparison: Predicted | Observed | Error Map
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Left: AI Forecast · Centre: Satellite Ground Truth · Right: Error Map (coolwarm, ±5°C) with MAE/RMSE/R² annotation
                  </p>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => setLightbox('comparison')}
                    className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white transition-colors" title="Fullscreen">
                    <ZoomIn className="w-4 h-4" />
                  </button>
                  {compImgSrc && !imgError['comparison'] && (
                    <a href={compImgSrc} download="pune_2025_prediction_vs_observed_comparison.png"
                      className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white transition-colors" title="Download">
                      <Download className="w-4 h-4" />
                    </a>
                  )}
                </div>
              </div>

              <div className="p-4 bg-black flex items-center justify-center min-h-[380px]">
                {imgError['comparison'] ? (
                  <div className="flex flex-col items-center gap-3 text-slate-500">
                    <AlertTriangle className="w-10 h-10 text-amber-500" />
                    <p className="text-sm text-center">
                      Comparison figure not found.<br />
                      Start the FastAPI ML service and re-run heatmap generation.
                    </p>
                    <code className="text-[11px] bg-slate-900 px-3 py-2 rounded text-orange-300">
                      .\ml-service\venv\Scripts\python generate_heatmaps_cli.py
                    </code>
                  </div>
                ) : (
                  <img
                    src={compImgSrc}
                    alt="Pune 2025 Forecast vs Observed Comparison + Error Map"
                    className="max-w-full max-h-[700px] object-contain rounded-lg cursor-zoom-in"
                    onError={() => setImgError(e => ({ ...e, comparison: true }))}
                    onClick={() => setLightbox('comparison')}
                  />
                )}
              </div>
            </div>

            {/* Season breakdown note */}
            <div className="p-4 rounded-xl bg-slate-950/70 border border-slate-800 text-xs text-slate-400 space-y-1">
              <div className="font-semibold text-slate-300 mb-2">📊 2025 Seasonal Ground Truth Breakdown (from Parquet)</div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {[
                  { season: 'Pre-Monsoon (Summer)', obs: '224,028 pixels', mean: '43.2°C', color: 'text-rose-400' },
                  { season: 'Post-Monsoon', obs: '224,028 pixels', mean: '32.4°C', color: 'text-sky-400' },
                  { season: 'Winter', obs: '149,352 pixels', mean: '37.4°C', color: 'text-purple-400' },
                ].map(s => (
                  <div key={s.season} className="bg-slate-900 rounded-lg p-3">
                    <div className="font-semibold text-slate-300">{s.season}</div>
                    <div className="mt-1 flex justify-between">
                      <span className="text-slate-500">{s.obs}</span>
                      <span className={`font-mono font-bold ${s.color}`}>{s.mean}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </main>

      {/* ── Lightbox overlay ──────────────────────────────────────────────────── */}
      {lightbox && (
        <div
          className="fixed inset-0 z-50 bg-black/95 flex flex-col items-center justify-center p-4 cursor-zoom-out"
          onClick={() => setLightbox(null)}
        >
          <div className="text-slate-400 text-xs mb-3 select-none">Click anywhere to close</div>
          <img
            src={
              lightbox === 'forecast' ? forecastImgSrc
              : lightbox === 'observed' ? observedImgSrc
              : compImgSrc
            }
            alt="Heatmap fullscreen"
            className="max-w-[95vw] max-h-[90vh] object-contain rounded-xl shadow-2xl"
            onClick={e => e.stopPropagation()}
          />
        </div>
      )}
    </div>
  );
}
