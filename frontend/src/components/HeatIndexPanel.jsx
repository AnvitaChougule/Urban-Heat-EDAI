import React, { useEffect, useState } from 'react';
import { ComposedChart, Bar, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend, Cell, ReferenceLine } from 'recharts';
import { ThermometerSun } from 'lucide-react';
import { v6API } from '../services/api';
import { Card, Loading, ErrorBox, Pill, Table, fmt, fmtInt, chartTooltipStyle, errMsg } from './V6Common';

// NOAA heat-index warning categories
const CAT_COLORS = {
  'No warning': '#64748b',
  'Caution': '#eab308',
  'Extreme caution': '#f97316',
  'Danger': '#dc2626',
  'Extreme danger': '#7f1d1d'
};
const catColor = (c) => CAT_COLORS[c] || '#64748b';

export default function HeatIndexPanel() {
  const [year, setYear] = useState('');
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);

  useEffect(() => {
    setData(null);
    v6API.getHeatIndex(year || undefined).then((r) => setData(r.data)).catch((e) => setErr(errMsg(e)));
  }, [year]);

  if (err) return <ErrorBox message={`Heat index: ${err}`} />;
  if (data && data.available === false) return null; // heat_index_by_date.csv not present: page keeps its other sections

  return (
    <Card title="Heat index on Landsat dates (NOAA, from ERA5)" icon={ThermometerSun}
      subtitle={data?.note}
      right={
        <select value={year} onChange={(e) => setYear(e.target.value)} className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white">
          <option value="">All years</option>
          {(data?.years || []).map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
      }>
      {!data ? <Loading /> : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
            {data.by_season.map((s) => (
              <div key={s.season} className="rounded-lg border border-slate-800 bg-slate-950/40 p-3 text-[11px] space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white text-xs">{s.season}</span>
                  <span className="text-slate-400">{s.dates} dates</span>
                </div>
                <div className="font-mono text-lg text-white">{fmt(s.max_heat_index_peak_C, 1)} °C</div>
                <div className="text-slate-400">max at daily peak · {s.worst_date}</div>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold" style={{ background: `${catColor(s.worst_category_peak)}33`, color: catColor(s.worst_category_peak) }}>
                  {s.worst_category_peak}
                </span>
                <div className="text-slate-400">mean air temp {fmt(s.mean_t2m_C, 1)} °C · danger days {s.days_danger_or_worse_peak}</div>
              </div>
            ))}
          </div>

          <ResponsiveContainer width="100%" height={280}>
            <ComposedChart data={data.dates}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="scene_id" stroke="#94a3b8" fontSize={9} angle={-35} textAnchor="end" height={55} />
              <YAxis stroke="#94a3b8" fontSize={10} unit=" °C" domain={['auto', 'auto']} />
              <ReferenceLine y={32} stroke="#f97316" strokeDasharray="3 3" label={{ value: 'Extreme caution 32 °C', fill: '#f97316', fontSize: 9, position: 'insideTopLeft' }} />
              <ReferenceLine y={41} stroke="#dc2626" strokeDasharray="3 3" label={{ value: 'Danger 41 °C', fill: '#dc2626', fontSize: 9, position: 'insideTopLeft' }} />
              <Tooltip {...chartTooltipStyle} formatter={(v, n) => [`${fmt(v, 1)} °C`, n]} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="heat_index_peak_C" name="Heat index at daily peak">
                {data.dates.map((d, i) => <Cell key={i} fill={catColor(d.category_peak)} />)}
              </Bar>
              <Line type="monotone" dataKey="heat_index_overpass_C" name="Heat index at overpass" stroke="#38bdf8" dot={{ r: 2 }} />
              <Line type="monotone" dataKey="LST_mean_C" name="City mean LST" stroke="#f43f5e" strokeDasharray="4 3" dot={false} />
            </ComposedChart>
          </ResponsiveContainer>

          <div className="flex flex-wrap gap-2 mt-2 text-[10px]">
            {data.categories.map((c) => (
              <span key={c} className="flex items-center gap-1 text-slate-400"><span className="w-3 h-3 rounded-sm" style={{ background: catColor(c) }} />{c}</span>
            ))}
          </div>

          <details className="mt-4">
            <summary className="text-xs text-slate-400 cursor-pointer">Date table ({data.dates.length})</summary>
            <div className="mt-2">
              <Table dense rows={data.dates} columns={[
                { key: 'scene_id', label: 'Date' },
                { key: 'season', label: 'Season' },
                { key: 't2m_C', label: 'Air °C', align: 'right', render: (r) => fmt(r.t2m_C, 1) },
                { key: 'rh_pct', label: 'RH %', align: 'right', render: (r) => fmt(r.rh_pct, 0) },
                { key: 'heat_index_overpass_C', label: 'HI overpass', align: 'right', render: (r) => fmt(r.heat_index_overpass_C, 1) },
                { key: 't2m_daymax_C', label: 'Day max °C', align: 'right', render: (r) => fmt(r.t2m_daymax_C, 1) },
                { key: 'heat_index_peak_C', label: 'HI peak', align: 'right', render: (r) => fmt(r.heat_index_peak_C, 1) },
                { key: 'category_peak', label: 'Category', render: (r) => <span style={{ color: catColor(r.category_peak) }}>{r.category_peak}</span> },
                { key: 'LST_mean_C', label: 'City LST', align: 'right', render: (r) => fmt(r.LST_mean_C, 1) },
                { key: 'hotspot_cells_citywide', label: 'Hotspot cells', align: 'right', render: (r) => fmtInt(r.hotspot_cells_citywide) }
              ]} />
            </div>
          </details>
        </>
      )}
    </Card>
  );
}
