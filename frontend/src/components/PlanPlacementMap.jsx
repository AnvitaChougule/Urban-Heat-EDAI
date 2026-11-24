import React, { useEffect, useState } from 'react';
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell } from 'recharts';
import { MapPin, Users } from 'lucide-react';
import { v6API } from '../services/api';
import { Card, Loading, ErrorBox, Pill, Table, REGIONS, deltaColor, fmt, fmtInt, chartTooltipStyle, errMsg } from './V6Common';

// Colours per intervention placed by the optimiser (cell_options.parquet)
export const PLACEMENT_COLORS = {
  'Street trees + Cool roofs': '#22c55e',
  'Cool roofs': '#f8fafc',
  'Street trees': '#15803d',
  'Green roofs': '#a3e635',
  'Parks': '#0d9488',
  'Water / wetland restoration': '#38bdf8',
  'Street trees + Cool pavements': '#eab308',
  'Cool roofs + Cool pavements': '#f59e0b',
  'Cool pavements': '#94a3b8'
};

export default function PlanPlacementMap() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);
  const [option, setOption] = useState('All');
  const [region, setRegion] = useState('All');
  const [colorBy, setColorBy] = useState('option');

  useEffect(() => {
    setData(null);
    v6API.getPlanPlacement({ option, region, max_points: 15000 })
      .then((r) => setData(r.data))
      .catch((e) => setErr(errMsg(e)));
  }, [option, region]);

  if (err) return <ErrorBox message={`Placement map: ${err}`} />;
  if (data && data.available === false) return null; // cell_options.parquet not present: page keeps its other sections

  const s = data?.summary;
  return (
    <Card title="Placement map — what goes where" icon={MapPin}
      subtitle={s ? `${fmtInt(s.cells_treated)} of ${fmtInt(s.cells_total)} cells treated · ${fmt(s['share_of_treated_in_hottest20pct_%'], 1)}% of treated cells are in the hottest 20 %` : 'From cell_options.parquet'}
      right={
        <div className="flex flex-wrap gap-2">
          <select value={option} onChange={(e) => setOption(e.target.value)} className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white">
            <option value="All">All options</option>
            {(data?.options || []).map((o) => <option key={o}>{o}</option>)}
          </select>
          <select value={region} onChange={(e) => setRegion(e.target.value)} className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white">
            <option value="All">All Pune</option>
            {REGIONS.map((r) => <option key={r}>{r}</option>)}
          </select>
          <select value={colorBy} onChange={(e) => setColorBy(e.target.value)} className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white">
            <option value="option">Colour: intervention</option>
            <option value="dLST">Colour: ΔLST</option>
          </select>
        </div>
      }>
      {s && (
        <div className="flex flex-wrap gap-2 mb-3 text-[11px]">
          <Pill color="blue">ΔLST per resident {fmt(s.pop_weighted_dLST_C, 2, true)} °C (80%: {fmt(s.pop_weighted_range80_C?.[0], 2)} to {fmt(s.pop_weighted_range80_C?.[1], 2)})</Pill>
          <Pill color="emerald"><Users className="inline w-3 h-3 mr-1" />{fmtInt(s.people_living_in_treated_cells)} people live in treated cells</Pill>
          <Pill color="emerald">{fmtInt(s.people_cooled_ge_threshold)} cooled ≥ 0.5 °C</Pill>
          <Pill>mean ΔLST treated {fmt(s.mean_dLST_treated_C, 2, true)} °C</Pill>
          {s.cells_warmed_gt_0_05C > 0 && <Pill color="amber">{s.cells_warmed_gt_0_05C} cells warmed</Pill>}
        </div>
      )}
      <div className="relative h-[480px] rounded-lg overflow-hidden border border-slate-800">
        {!data ? <Loading label="Loading placement…" /> : (
          <MapContainer center={[18.5204, 73.8567]} zoom={11} scrollWheelZoom preferCanvas className="w-full h-full">
            <TileLayer attribution='&copy; CARTO' url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png" />
            {data.points.map((p, i) => {
              const c = colorBy === 'dLST' ? deltaColor(p.dLST) : (PLACEMENT_COLORS[p.option] || '#e879f9');
              return (
                <CircleMarker key={i} center={[p.lat, p.lon]} radius={2.5} pathOptions={{ fillColor: c, fillOpacity: 0.85, weight: 0 }}>
                  <Popup>
                    <div className="text-xs space-y-1 min-w-[180px]">
                      <div className="font-bold text-orange-400">{p.option}</div>
                      <div>ΔLST {fmt(p.dLST, 2, true)} °C (80%: {fmt(p.lo80, 2)} to {fmt(p.hi80, 2)})</div>
                      <div>Observed LST {fmt(p.LST, 1)} °C{p.hottest20pct ? ' · hottest 20 %' : ''}</div>
                      <div>R{p.region} · {fmtInt(p.population)} residents</div>
                    </div>
                  </Popup>
                </CircleMarker>
              );
            })}
          </MapContainer>
        )}
        {data && colorBy === 'option' && (
          <div className="absolute bottom-3 right-3 z-[400] bg-slate-950/90 border border-slate-700 rounded-lg p-2 text-[10px] text-slate-300 space-y-0.5">
            {data.options.map((o) => (
              <div key={o} className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-sm" style={{ background: PLACEMENT_COLORS[o] || '#e879f9' }} />{o}</div>
            ))}
          </div>
        )}
      </div>
      {data && <p className="text-[10px] text-slate-400 mt-2">{data.points_note} {fmtInt(data.points.length)} cells shown.</p>}

      {data?.single_option_estimates?.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-5">
          <div>
            <h4 className="text-xs font-semibold text-white mb-2">Each option on its own, every cell (mean ΔLST, °C)</h4>
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={data.single_option_estimates} layout="vertical" margin={{ left: 50 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis type="number" stroke="#94a3b8" fontSize={10} />
                <YAxis type="category" dataKey="option" stroke="#94a3b8" fontSize={9} width={150} />
                <Tooltip {...chartTooltipStyle} formatter={(v) => `${fmt(v, 2, true)} °C`} />
                <Bar dataKey="mean_dLST_C" name="Mean ΔLST">
                  {data.single_option_estimates.map((o, i) => <Cell key={i} fill={deltaColor(o.mean_dLST_C)} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <Table dense rows={data.single_option_estimates} columns={[
            { key: 'option', label: 'Option' },
            { key: 'mean_dLST_C', label: 'Mean ΔLST', align: 'right', render: (r) => fmt(r.mean_dLST_C, 2, true) },
            { key: 'best_dLST_C', label: 'Best cell', align: 'right', render: (r) => fmt(r.best_dLST_C, 2, true) },
            { key: 'cells_with_estimate', label: 'Cells', align: 'right', render: (r) => fmtInt(r.cells_with_estimate) }
          ]} />
        </div>
      )}
    </Card>
  );
}
