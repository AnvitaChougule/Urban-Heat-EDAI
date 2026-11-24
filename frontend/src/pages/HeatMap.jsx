import React, { useState, useEffect, useMemo } from 'react';
import Navbar from '../components/Navbar';
import { MapContainer, TileLayer, Rectangle, Popup, GeoJSON } from 'react-leaflet';
import { v6API } from '../services/api';
import { Flame, Layers, Map, Image, BarChart2, Download, ZoomIn, X } from 'lucide-react';
import { Loading, ErrorBox, fmt, fmtInt, errMsg, REGIONS } from '../components/V6Common';

const SEASONS = ['Pre-Monsoon', 'Post-Monsoon', 'Winter', 'All'];
// half of a 100 m grid cell in degrees at Pune's latitude (cells are drawn as filled squares, like a raster)
const HALF_LAT = 0.00045;
const HALF_LON = 0.000475;
const SEASON_LABEL = { All: 'All 2025 dates' };

// inferno colour ramp (matplotlib) sampled at 8 stops, for the interactive map
const INFERNO = ['#000004', '#2b0b57', '#640a6c', '#9a2865', '#cf4446', '#ef7b2c', '#fbbe23', '#fcffa4'];
function infernoColor(v, lo, hi) {
  if (v == null || !Number.isFinite(v)) return '#64748b';
  const t = Math.min(1, Math.max(0, (v - lo) / Math.max(hi - lo, 0.1)));
  return INFERNO[Math.min(INFERNO.length - 1, Math.round(t * (INFERNO.length - 1)))];
}
function errColor(e, m) {
  if (e == null) return '#64748b';
  const t = Math.max(-1, Math.min(1, e / m));
  if (t <= -0.6) return '#1d4ed8';
  if (t <= -0.25) return '#60a5fa';
  if (t < -0.08) return '#bfdbfe';
  if (t <= 0.08) return '#f1f5f9';
  if (t < 0.25) return '#fecaca';
  if (t < 0.6) return '#f87171';
  return '#b91c1c';
}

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

function SeasonPicker({ season, setSeason }) {
  return (
    <div className="flex flex-wrap gap-2">
      {SEASONS.map((s) => (
        <button key={s} onClick={() => setSeason(s)}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${season === s ? 'bg-orange-500/15 text-orange-300 border-orange-500/40' : 'border-slate-700 text-slate-400 hover:text-slate-200'}`}>
          {SEASON_LABEL[s] || s}
        </button>
      ))}
    </div>
  );
}

function RasterCard({ title, sub, src, onZoom, filename }) {
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);
  return (
    <div className="bg-slate-950/80 border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
      <div className="p-4 border-b border-slate-800 flex items-center justify-between gap-3">
        <div>
          <h3 className="font-bold text-white text-sm flex items-center gap-2"><Flame className="w-4 h-4 text-orange-400" />{title}</h3>
          <p className="text-xs text-slate-400 mt-0.5">{sub}</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <button onClick={onZoom} className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300" title="Enlarge"><ZoomIn className="w-4 h-4" /></button>
          <a href={src} download={filename} className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300" title="Download PNG"><Download className="w-4 h-4" /></a>
        </div>
      </div>
      <div className="bg-white min-h-[200px] flex items-center justify-center">
        {failed ? <p className="text-xs text-slate-500 p-6">Image unavailable (is cv_predictions.parquet in data/v6/model?)</p> : (
          <>
            {!loaded && <div className="p-10"><Loading label="Rendering 100 m raster…" /></div>}
            <img src={src} alt={title} onLoad={() => setLoaded(true)} onError={() => setFailed(true)}
              className={`w-full cursor-zoom-in ${loaded ? '' : 'hidden'}`} onClick={onZoom} />
          </>
        )}
      </div>
    </div>
  );
}

export default function HeatMap() {
  const [activeTab, setActiveTab] = useState('leaflet');
  const [season, setSeason] = useState('Pre-Monsoon');
  const [info, setInfo] = useState(null);
  const [infoErr, setInfoErr] = useState(null);
  const [lightbox, setLightbox] = useState(null);

  // interactive map
  const [points, setPoints] = useState(null);
  const [mapErr, setMapErr] = useState(null);
  const [region, setRegion] = useState('All');
  const [layer, setLayer] = useState('pred');
  const [showWards, setShowWards] = useState(true);
  const [wardData, setWardData] = useState(null);

  useEffect(() => {
    fetch('/data/pune-admin-wards_2017.geojson').then((r) => (r.ok ? r.json() : null)).then((d) => d && setWardData(d)).catch(() => {});
    v6API.getHeatmapInfo().then((r) => setInfo(r.data)).catch((e) => setInfoErr(errMsg(e)));
  }, []);

  useEffect(() => {
    setPoints(null); setMapErr(null);
    v6API.getHoldout2025Map(30000, season, region)
      .then((r) => setPoints(r.data.points || []))
      .catch((e) => setMapErr(errMsg(e)));
  }, [season, region]);

  const si = useMemo(() => info?.seasons?.find((s) => s.season === season), [info, season]);
  const scale = si?.scale_C || [30, 50];
  const errMax = useMemo(() => {
    if (!points?.length) return 2;
    const a = points.map((p) => Math.abs(p.err)).sort((x, y) => x - y);
    return Math.max(1, a[Math.floor(a.length * 0.98)] || 2);
  }, [points]);

  const img = (kind) => v6API.heatmapImageUrl(season, kind);
  const fileBase = `pune_2025_${season.replace('-', '').toLowerCase()}`;

  const TABS = [
    { id: 'leaflet', label: 'Interactive Map', Icon: Map },
    { id: 'raster', label: 'Raster Heatmaps', Icon: Image },
    { id: 'comparison', label: 'Predicted vs Measured', Icon: BarChart2 }
  ];

  return (
    <div className="flex-1 flex flex-col min-h-screen bg-slate-900">
      <Navbar title="Pune Urban Heat Map — 2025, v6 physics-informed model" />

      <main className="p-6 space-y-5 max-w-7xl mx-auto w-full">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex gap-2">
            {TABS.map(({ id, label, Icon }) => (
              <button key={id} onClick={() => setActiveTab(id)}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold border transition ${activeTab === id ? 'bg-orange-500 text-white border-orange-500' : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'}`}>
                <Icon className="w-4 h-4" />{label}
              </button>
            ))}
          </div>
          <SeasonPicker season={season} setSeason={setSeason} />
        </div>

        <p className="text-[11px] text-slate-400">
          Land-surface temperature at the ~10:30 Landsat overpass on the real 100 m grid. <strong className="text-slate-300">Predicted</strong> = v6 model
          (energy balance + monotone XGBoost) out-of-sample: trained on 2020–2024, never saw 2025. <strong className="text-slate-300">Measured</strong> = Landsat.
          Values are per-cell means over the season's 2025 dates.
        </p>

        {/* ── Interactive map ─────────────────────────────────────────── */}
        {activeTab === 'leaflet' && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <label className="text-slate-400">Show
                <select value={layer} onChange={(e) => setLayer(e.target.value)} className="ml-2 bg-slate-950 border border-slate-700 rounded px-2 py-1 text-white">
                  <option value="pred">v6 predicted LST</option>
                  <option value="obs">Measured LST</option>
                  <option value="err">Error (predicted − measured)</option>
                </select>
              </label>
              <label className="text-slate-400">Region
                <select value={region} onChange={(e) => setRegion(e.target.value)} className="ml-2 bg-slate-950 border border-slate-700 rounded px-2 py-1 text-white">
                  <option value="All">All</option>
                  {REGIONS.map((r) => <option key={r}>{r}</option>)}
                </select>
              </label>
              <label className="text-slate-400 flex items-center gap-1.5"><input type="checkbox" checked={showWards} onChange={(e) => setShowWards(e.target.checked)} className="accent-orange-500" />PMC wards</label>
              {points && <span className="text-slate-500">{fmtInt(points.length)} cells</span>}
            </div>
            {mapErr && <ErrorBox message={mapErr} />}
            <div className="relative h-[620px] rounded-2xl overflow-hidden border border-slate-800">
              {!points ? <Loading label="Loading 100 m cells…" /> : (
                <MapContainer center={[18.5204, 73.8567]} zoom={12} scrollWheelZoom preferCanvas className="w-full h-full">
                  <TileLayer attribution='&copy; OpenStreetMap &copy; CARTO' url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png" />
                  {points.map((p, i) => {
                    const v = p[layer];
                    const c = layer === 'err' ? errColor(v, errMax) : infernoColor(v, scale[0], scale[1]);
                    return (
                      <Rectangle key={i} bounds={[[p.lat - HALF_LAT, p.lon - HALF_LON], [p.lat + HALF_LAT, p.lon + HALF_LON]]}
                        pathOptions={{ fillColor: c, fillOpacity: 0.92, weight: 0, stroke: false }}>
                        <Popup>
                          <div className="text-xs space-y-1 min-w-[190px]">
                            <div className="font-bold text-orange-500">R{p.region} · {SEASON_LABEL[season] || season} 2025</div>
                            <div>v6 predicted: <strong>{fmt(p.pred, 1)}°C</strong></div>
                            <div>Measured: <strong>{fmt(p.obs, 1)}°C</strong> ({p.dates} date{p.dates === 1 ? '' : 's'})</div>
                            <div>Error: <strong>{fmt(p.err, 2, true)}°C</strong></div>
                            <div className="text-[10px] text-slate-500">{p.lat.toFixed(4)}, {p.lon.toFixed(4)}</div>
                          </div>
                        </Popup>
                      </Rectangle>
                    );
                  })}
                  {showWards && wardData && <GeoJSON data={wardData} style={{ color: '#22d3ee', weight: 1.4, fillOpacity: 0, dashArray: '6 3 1 3' }} />}
                </MapContainer>
              )}
              <div className="absolute bottom-5 right-5 z-[400] bg-slate-950/90 border border-slate-700 rounded-xl p-3 text-[10px] text-slate-300">
                <div className="font-semibold mb-1.5 flex items-center gap-1"><Layers className="w-3 h-3" />{layer === 'err' ? 'Error (°C)' : 'LST (°C)'}</div>
                {layer === 'err' ? (
                  <>
                    <div className="w-40 h-3 rounded" style={{ background: 'linear-gradient(to right,#1d4ed8,#60a5fa,#f1f5f9,#f87171,#b91c1c)' }} />
                    <div className="flex justify-between mt-1 font-mono"><span>−{fmt(errMax, 1)}</span><span>0</span><span>+{fmt(errMax, 1)}</span></div>
                  </>
                ) : (
                  <>
                    <div className="w-40 h-3 rounded" style={{ background: `linear-gradient(to right,${INFERNO.join(',')})` }} />
                    <div className="flex justify-between mt-1 font-mono"><span>{scale[0]}</span><span>{scale[1]}</span></div>
                  </>
                )}
              </div>
            </div>
          </div>
        )}

        {/* ── Raster heatmaps ─────────────────────────────────────────── */}
        {activeTab === 'raster' && (
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            <RasterCard title={`2025 v6 predicted — ${SEASON_LABEL[season] || season}`} sub="Out-of-sample prediction on every 100 m cell · Pune 2017 ward outline"
              src={img('predicted')} filename={`${fileBase}_v6_predicted.png`} onZoom={() => setLightbox('predicted')} />
            <RasterCard title={`2025 Landsat measured — ${SEASON_LABEL[season] || season}`} sub="Same colour scale as the prediction"
              src={img('observed')} filename={`${fileBase}_measured.png`} onZoom={() => setLightbox('observed')} />
          </div>
        )}

        {/* ── Comparison ──────────────────────────────────────────────── */}
        {activeTab === 'comparison' && (
          <div className="space-y-5">
            {infoErr && <ErrorBox message={infoErr} />}
            {si && (
              <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-3">
                <h3 className="font-bold text-white flex items-center gap-2 text-sm"><BarChart2 className="w-4 h-4 text-orange-400" />
                  v6 model vs 2025 Landsat — {SEASON_LABEL[season] || season} (per-cell means, municipal area)</h3>
                <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-3">
                  <MetricCard label="R²" value={fmt(si.cell_R2, 3)} color="text-emerald-400" sub="spatial pattern explained" />
                  <MetricCard label="MAE" value={fmt(si.cell_MAE_C, 2)} unit="°C" color="text-amber-400" sub="mean absolute error" />
                  <MetricCard label="Bias" value={fmt(si.cell_bias_C, 2, true)} unit="°C" color="text-sky-400" sub="predicted − measured" />
                  <MetricCard label="Pred mean" value={fmt(si.predicted_mean_C, 1)} unit="°C" color="text-rose-400" sub={`P90 ${fmt(si.predicted_p90_C, 1)}°C`} />
                  <MetricCard label="Meas. mean" value={fmt(si.observed_mean_C, 1)} unit="°C" color="text-purple-400" sub={`P90 ${fmt(si.observed_p90_C, 1)}°C`} />
                  <MetricCard label="Cells" value={fmtInt(si.cells)} color="text-slate-300" sub="100 m, inside PMC wards" />
                  <MetricCard label="Dates" value={si.dates} color="text-slate-300" sub="clear 2025 Landsat dates" />
                </div>
                <p className="text-[11px] text-slate-500">The model never saw 2025: each date's city level comes from its ERA5 weather, the within-city pattern from the physics baseline + monotone residual. Accuracy for all cells and dates is on the Model Validation page.</p>
              </div>
            )}
            <RasterCard title={`Predicted · measured · error — ${SEASON_LABEL[season] || season}`} sub="Error map: red = model too warm, blue = too cool"
              src={img('comparison')} filename={`${fileBase}_comparison.png`} onZoom={() => setLightbox('comparison')} />
          </div>
        )}

        {lightbox && (
          <div className="fixed inset-0 z-[1000] bg-black/85 flex items-center justify-center p-6" onClick={() => setLightbox(null)}>
            <button className="absolute top-4 right-4 p-2 rounded-lg bg-slate-800 text-white" onClick={() => setLightbox(null)}><X className="w-5 h-5" /></button>
            <img src={img(lightbox)} alt={lightbox} className="max-w-full max-h-full bg-white rounded-lg" />
          </div>
        )}
      </main>
    </div>
  );
}
