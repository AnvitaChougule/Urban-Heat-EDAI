import React, { useEffect, useMemo, useState } from 'react';
import Navbar from '../components/Navbar';
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell } from 'recharts';
import { FlaskConical, Play, Loader2, Thermometer, Users, Map as MapIcon, IndianRupee, AlertTriangle, ListChecks } from 'lucide-react';
import { v6API } from '../services/api';
import StatCard from '../components/StatCard';
import { Card, Loading, ErrorBox, Limits, Pill, Table, REGIONS, deltaColor, fmt, fmtInt, chartTooltipStyle, errMsg } from '../components/V6Common';

const DELTA_LEGEND = [
  ['≤ −3', -3], ['−3 to −2', -2], ['−2 to −1', -1], ['−1 to −0.5', -0.5], ['−0.5 to −0.1', -0.1], ['≈ 0', 0], ['warmer', 0.5]
];

export default function CoolingSimulator() {
  const [catalogue, setCatalogue] = useState(null);
  const [loadErr, setLoadErr] = useState(null);
  const [selected, setSelected] = useState(['street_trees']);
  const [params, setParams] = useState({});
  const [region, setRegion] = useState('All');
  const [priority, setPriority] = useState('people');
  const [coverage, setCoverage] = useState(100);
  const [mode, setMode] = useState('joint');
  const [dateMode, setDateMode] = useState('fast');
  const [running, setRunning] = useState(false);
  const [runErr, setRunErr] = useState(null);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [simStatus, setSimStatus] = useState(null);

  useEffect(() => {
    v6API.getSimulatorOptions()
      .then((res) => {
        setCatalogue(res.data);
        const p = {};
        (res.data.options || []).forEach((o) => { p[o.key] = { ...o.parameters }; });
        setParams(p);
      })
      .catch((e) => setLoadErr(errMsg(e)));
    v6API.getSimulatorStatus().then((r) => setSimStatus(r.data)).catch(() => {});
  }, []);

  const toggle = (key) => setSelected((s) => (s.includes(key) ? s.filter((k) => k !== key) : [...s, key]));

  const run = async () => {
    setRunning(true);
    setRunErr(null);
    try {
      const overrides = {};
      selected.forEach((k) => { overrides[k] = params[k]; });
      const res = await v6API.runSimulation({
        options: selected, overrides, region, priority, coverage_pct: Number(coverage), mode,
        max_dates: dateMode === 'fast' ? 3 : null
      });
      setResult(res.data);
      setHistory((h) => [{ ...res.data.summary, _id: Date.now() }, ...h].slice(0, 8));
      setSimStatus({ ready: true });
    } catch (e) {
      setRunErr(errMsg(e));
    } finally {
      setRunning(false);
    }
  };

  const s = result?.summary;
  const optLabel = useMemo(() => {
    const m = {};
    (catalogue?.options || []).forEach((o) => { m[o.key] = o.label; });
    return m;
  }, [catalogue]);

  return (
    <div className="flex flex-col min-h-screen">
      <Navbar title="Cooling Simulator — edit the surface, re-run the model, read ΔLST" />
      <main className="p-6 space-y-6">
        <div className="p-4 rounded-xl bg-gradient-to-r from-blue-500/10 to-emerald-500/5 border border-blue-500/20 text-xs text-slate-300 leading-relaxed">
          <strong className="text-blue-300">How it works.</strong> Each selected 100 m cell's land cover, roofs, pavements or
          building form is edited (land-cover fractions keep their sum), the surface indices that follow land cover are
          updated, and the physics-informed model (energy balance + monotone XGBoost residual) is re-run on every
          {' '}{catalogue?.season || 'Pre-Monsoon'} date since {catalogue?.min_year || 2023}. ΔLST = edited − baseline; the 80 % range
          comes from the five spatial-CV fold models. Cells pushed outside the training range are flagged as extrapolation.
        </div>

        {loadErr && <ErrorBox message={`Simulator unavailable: ${loadErr}`} />}
        {!catalogue && !loadErr && <Loading label="Loading simulator options…" />}

        {catalogue && (
          <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
            {/* Controls */}
            <Card title="1 · Choose cooling options" icon={FlaskConical} className="xl:col-span-1"
              subtitle="Pick one or several (combinations are simulated jointly — effects are not simply additive).">
              <div className="space-y-3">
                {catalogue.options.map((o) => (
                  <div key={o.key} className={`rounded-lg border p-3 transition ${selected.includes(o.key) ? 'border-orange-500/40 bg-orange-500/5' : 'border-slate-800 bg-slate-950/40'}`}>
                    <label className="flex items-center justify-between gap-2 cursor-pointer">
                      <span className="flex items-center gap-2 text-xs font-semibold text-slate-200">
                        <input type="checkbox" checked={selected.includes(o.key)} onChange={() => toggle(o.key)} className="accent-orange-500" />
                        {o.label}
                      </span>
                      {o.cost_inr_per_m2 && <span className="text-[10px] text-slate-400 font-mono">₹{o.cost_inr_per_m2}/m²</span>}
                    </label>
                    {selected.includes(o.key) && (
                      <div className="grid grid-cols-2 gap-2 mt-3">
                        {Object.entries(params[o.key] || {}).map(([pk, pv]) => (
                          <label key={pk} className="text-[10px] text-slate-400" title={catalogue.parameter_help?.[pk]}>
                            {pk}
                            <input type="number" step="0.05" value={pv}
                              onChange={(e) => setParams((p) => ({ ...p, [o.key]: { ...p[o.key], [pk]: e.target.value === '' ? '' : Number(e.target.value) } }))}
                              className="mt-0.5 w-full bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white font-mono" />
                          </label>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>

              <div className="mt-5 pt-4 border-t border-slate-800 space-y-3">
                <h4 className="text-xs font-semibold text-white">2 · Where and how much</h4>
                <div className="grid grid-cols-2 gap-3">
                  <label className="text-[11px] text-slate-400">Region
                    <select value={region} onChange={(e) => setRegion(e.target.value)} className="mt-1 w-full bg-slate-950 border border-slate-700 rounded px-2 py-1.5 text-xs text-white">
                      <option value="All">All Pune</option>
                      {REGIONS.map((r) => <option key={r} value={r}>{r}</option>)}
                    </select>
                  </label>
                  <label className="text-[11px] text-slate-400">Priority
                    <select value={priority} onChange={(e) => setPriority(e.target.value)} className="mt-1 w-full bg-slate-950 border border-slate-700 rounded px-2 py-1.5 text-xs text-white">
                      <option value="people">People × heat</option>
                      <option value="hottest">Hottest cells</option>
                      <option value="all">No ranking</option>
                    </select>
                  </label>
                  <label className="text-[11px] text-slate-400">Spill-over
                    <select value={mode} onChange={(e) => setMode(e.target.value)} className="mt-1 w-full bg-slate-950 border border-slate-700 rounded px-2 py-1.5 text-xs text-white">
                      <option value="joint">Joint (neighbours cool too)</option>
                      <option value="own">Own cell only</option>
                    </select>
                  </label>
                  <label className="text-[11px] text-slate-400">Dates
                    <select value={dateMode} onChange={(e) => setDateMode(e.target.value)} className="mt-1 w-full bg-slate-950 border border-slate-700 rounded px-2 py-1.5 text-xs text-white">
                      <option value="fast">Fast (3 dates)</option>
                      <option value="all">All season dates (slower)</option>
                    </select>
                  </label>
                </div>
                <label className="block text-[11px] text-slate-400">
                  Coverage: <strong className="text-white font-mono">{coverage}%</strong> of eligible cells (highest priority first)
                  <input type="range" min="1" max="100" value={coverage} onChange={(e) => setCoverage(e.target.value)} className="w-full accent-orange-500 mt-1" />
                </label>
                <button onClick={run} disabled={running || !selected.length}
                  className="w-full flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-gradient-to-r from-orange-600 to-amber-500 text-white text-sm font-semibold disabled:opacity-50">
                  {running ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                  {running ? 'Simulating…' : 'Run simulation'}
                </button>
                {running && simStatus && !simStatus.ready && (
                  <p className="text-[10px] text-amber-300">First run: loading the model and ~660k season rows (about a minute).</p>
                )}
                {catalogue.costs_are_placeholders && (
                  <p className="text-[10px] text-slate-400">Unit costs are placeholders — replace with PMC schedule-of-rates.</p>
                )}
              </div>
            </Card>

            {/* Results */}
            <div className="xl:col-span-2 space-y-6">
              {runErr && <ErrorBox message={runErr} />}
              {!result && !running && !runErr && (
                <Card>
                  <div className="py-16 text-center text-slate-400 text-sm">Choose options and press <strong className="text-orange-400">Run simulation</strong>.</div>
                </Card>
              )}
              {running && !result && <Card><Loading label="Running the physics-informed model on the edited surface…" /></Card>}

              {s && (
                <>
                  <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                    <StatCard title="ΔLST treated cells" value={fmt(s.mean_dLST_treated_C, 2, true)} unit="°C" icon={Thermometer} color="blue"
                      subtitle={s.range80_treated_C ? `80% range ${fmt(s.range80_treated_C[0], 2)} to ${fmt(s.range80_treated_C[1], 2)}` : ''} />
                    <StatCard title="City, per resident" value={fmt(s.city_pop_weighted_dLST_C, 2, true)} unit="°C" icon={Users} color="emerald"
                      subtitle={`${fmtInt(s.residents_cooled_ge_0_5C)} people cooled ≥ 0.5 °C`} />
                    <StatCard title="Cells treated" value={fmtInt(s.cells_treated)} icon={MapIcon} color="orange"
                      subtitle={`${fmt(s.area_treated_ha, 0)} ha · ${fmtInt(s.cells_cooled_outside_treated)} neighbours cooled`} />
                    <StatCard title="Cost (placeholder)" value={fmt(s.cost_crore_inr_placeholder, 0)} unit="₹ crore" icon={IndianRupee} color="rose"
                      subtitle={`hot cells ${fmtInt(s.hot_cells_before)} → ${fmtInt(s.hot_cells_after)} (≥ ${s.hot_cell_threshold_C} °C)`} />
                  </div>

                  <div className="flex flex-wrap gap-2 text-[11px]">
                    <Pill color="blue">{s.options.join(' + ')}</Pill>
                    <Pill>{s.region === 'All' ? 'All Pune' : s.region}</Pill>
                    <Pill>{s.coverage_pct_of_eligible}% coverage · {s.priority}</Pill>
                    <Pill>{s.mode}</Pill>
                    <Pill>{s.dates.length}/{s.dates_total} dates</Pill>
                    <Pill color={s.extrapolated_treated_pct > 20 ? 'rose' : 'emerald'}>extrapolated {fmt(s.extrapolated_treated_pct, 1)}%</Pill>
                    {s.cells_warmed_gt_0_05C > 0 && <Pill color="amber">{fmtInt(s.cells_warmed_gt_0_05C)} cells warmed</Pill>}
                    <Pill>{s.seconds}s</Pill>
                  </div>

                  <Card title="Change in land-surface temperature (ΔLST)" icon={MapIcon}
                    subtitle={`Treated and affected cells (up to ${fmtInt(result.map_cells.length)} shown). Strongest cooling ${fmt(s.strongest_cooling_C, 2)} °C.`}>
                    <div className="relative h-[460px] rounded-lg overflow-hidden border border-slate-800">
                      <MapContainer center={[18.5204, 73.8567]} zoom={11} scrollWheelZoom preferCanvas className="w-full h-full">
                        <TileLayer attribution='&copy; CARTO' url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png" />
                        {result.map_cells.map((c, i) => (
                          <CircleMarker key={i} center={[c.lat, c.lon]} radius={3}
                            pathOptions={{ fillColor: deltaColor(c.dLST), fillOpacity: 0.85, color: c.extrapolated ? '#f43f5e' : deltaColor(c.dLST), weight: c.extrapolated ? 1 : 0 }}>
                            <Popup>
                              <div className="text-xs space-y-1 min-w-[180px]">
                                <div className="font-bold text-orange-400">ΔLST {fmt(c.dLST, 2, true)} °C</div>
                                <div>LST {fmt(c.LST_before, 1)} → {fmt(c.LST_after, 1)} °C</div>
                                <div>{c.treated ? `Treated: ${c.options.split('+').map((k) => optLabel[k] || k).join(' + ')}` : 'Neighbour (spill-over)'}</div>
                                <div>Residents: {fmtInt(c.population)}</div>
                                {c.extrapolated && <div className="text-rose-400">Outside training range</div>}
                              </div>
                            </Popup>
                          </CircleMarker>
                        ))}
                      </MapContainer>
                      <div className="absolute bottom-3 right-3 z-[400] bg-slate-950/90 border border-slate-700 rounded-lg p-2 text-[10px] text-slate-300 space-y-0.5">
                        <div className="font-semibold mb-1">ΔLST (°C)</div>
                        {DELTA_LEGEND.map(([l, v]) => (
                          <div key={l} className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-sm" style={{ background: deltaColor(v) }} />{l}</div>
                        ))}
                      </div>
                    </div>
                  </Card>

                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <Card title="By region" subtitle="Population-weighted ΔLST per region (°C)">
                      <ResponsiveContainer width="100%" height={240}>
                        <BarChart data={result.by_region}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="region_id" stroke="#94a3b8" fontSize={11} />
                          <YAxis stroke="#94a3b8" fontSize={11} domain={[(min) => Math.min(min, 0), (max) => Math.max(max, 0)]} />
                          <Tooltip {...chartTooltipStyle} />
                          <Bar dataKey="pop_weighted_dLST_C" name="ΔLST per resident (°C)">
                            {result.by_region.map((r, i) => <Cell key={i} fill={deltaColor(r.pop_weighted_dLST_C)} />)}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </Card>
                    <Card title="Distribution of ΔLST" subtitle="Cells changed by more than 0.01 °C">
                      <ResponsiveContainer width="100%" height={240}>
                        <BarChart data={result.histogram.map((h) => ({ ...h, bin: `${h.from}` }))}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="bin" stroke="#94a3b8" fontSize={10} />
                          <YAxis stroke="#94a3b8" fontSize={11} />
                          <Tooltip {...chartTooltipStyle} formatter={(v) => fmtInt(v)} labelFormatter={(l, p) => p?.[0] ? `${p[0].payload.from} to ${p[0].payload.to} °C` : l} />
                          <Bar dataKey="cells" name="Cells">
                            {result.histogram.map((h, i) => <Cell key={i} fill={deltaColor((h.from + h.to) / 2)} />)}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </Card>
                  </div>

                  <Card title="Region table">
                    <Table dense rows={result.by_region} columns={[
                      { key: 'label', label: 'Region' },
                      { key: 'cells_treated', label: 'Cells treated', align: 'right', render: (r) => fmtInt(r.cells_treated) },
                      { key: 'area_treated_ha', label: 'Area (ha)', align: 'right', render: (r) => fmt(r.area_treated_ha, 0) },
                      { key: 'mean_dLST_treated_C', label: 'ΔLST treated', align: 'right', render: (r) => fmt(r.mean_dLST_treated_C, 2, true) },
                      { key: 'pop_weighted_dLST_C', label: 'Per resident', align: 'right', render: (r) => fmt(r.pop_weighted_dLST_C, 2, true) },
                      { key: 'residents_cooled_ge_0_5C', label: 'People ≥0.5 °C', align: 'right', render: (r) => fmtInt(r.residents_cooled_ge_0_5C) }
                    ]} />
                  </Card>
                </>
              )}

              {history.length > 1 && (
                <Card title="Compare runs" icon={ListChecks} subtitle="Your last simulations in this session">
                  <Table dense rows={history} columns={[
                    { key: 'options', label: 'Options', render: (r) => r.options.join(' + ') },
                    { key: 'region', label: 'Region' },
                    { key: 'coverage_pct_of_eligible', label: 'Coverage', align: 'right', render: (r) => `${r.coverage_pct_of_eligible}%` },
                    { key: 'mean_dLST_treated_C', label: 'ΔLST treated', align: 'right', render: (r) => fmt(r.mean_dLST_treated_C, 2, true) },
                    { key: 'city_pop_weighted_dLST_C', label: 'Per resident', align: 'right', render: (r) => fmt(r.city_pop_weighted_dLST_C, 2, true) },
                    { key: 'residents_cooled_ge_0_5C', label: 'People ≥0.5 °C', align: 'right', render: (r) => fmtInt(r.residents_cooled_ge_0_5C) },
                    { key: 'cost_crore_inr_placeholder', label: '₹ crore', align: 'right', render: (r) => fmt(r.cost_crore_inr_placeholder, 0) },
                    { key: 'cooling_per_crore', label: 'People cooled / ₹cr', align: 'right',
                      render: (r) => r.cost_crore_inr_placeholder ? fmtInt(r.residents_cooled_ge_0_5C / r.cost_crore_inr_placeholder) : '—' }
                  ]} />
                </Card>
              )}
            </div>
          </div>
        )}

        {catalogue && (
          <Card title="Cooling ideas and how far the model can represent them" icon={AlertTriangle}>
            <Table dense rows={catalogue.ideas} columns={[
              { key: 'idea', label: 'Idea' },
              { key: 'status', label: 'Status', render: (r) => <Pill color={r.status.startsWith('simulated') ? 'emerald' : 'slate'}>{r.status}</Pill> },
              { key: 'model_inputs', label: 'Model inputs changed' },
              { key: 'note', label: 'Note' }
            ]} />
            <div className="mt-4">
              <Limits items={[
                'Model estimate (ML only): land-surface temperature at ~10:30, not air temperature or felt heat (UTCI).',
                'Not yet cross-checked with InVEST Urban Cooling or SOLWEIG; costs are placeholders.',
                'Feasibility (ownership, roof strength, irrigation water, utilities) is not checked.'
              ]} />
            </div>
          </Card>
        )}
      </main>
    </div>
  );
}
