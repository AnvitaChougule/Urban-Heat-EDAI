import React, { useEffect, useMemo, useState } from 'react';
import { ScatterChart, Scatter, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, ReferenceLine } from 'recharts';
import { Crosshair } from 'lucide-react';
import { v6API } from '../services/api';
import { Card, Loading, ErrorBox, Pill, Table, fmt, fmtInt, chartTooltipStyle, errMsg } from './V6Common';

/** Every model version against measured LST on the held-out CV sets (cv_predictions.parquet). */
export default function ModelVsActual() {
  const [d, setD] = useState(null);
  const [err, setErr] = useState(null);
  const [set, setSet] = useState('temporal');

  useEffect(() => {
    v6API.getModelVsActual().then((r) => setD(r.data)).catch((e) => setErr(errMsg(e)));
  }, []);

  const cur = useMemo(() => d?.sets?.find((s) => s.set === set), [d, set]);
  const range = useMemo(() => {
    if (!cur) return [0, 1];
    const v = cur.scatter.flatMap((p) => [p.obs, p.pred]).filter((x) => x != null);
    return [Math.floor(Math.min(...v)), Math.ceil(Math.max(...v))];
  }, [cur]);

  if (err) return <ErrorBox message={`Model vs actual: ${err}`} />;
  if (!d) return <Card><Loading label="Loading out-of-sample predictions…" /></Card>;
  if (!d.available) return null;   // cv_predictions.parquet not present

  const unit = cur?.target === 'anomaly' ? '°C vs date mean' : '°C';
  return (
    <Card title="Model vs actual — held-out predictions (cv_predictions.parquet)" icon={Crosshair}
      subtitle={cur?.label}
      right={
        <select value={set} onChange={(e) => setSet(e.target.value)} className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white">
          {d.sets.map((s) => <option key={s.set} value={s.set}>{s.set}</option>)}
        </select>
      }>
      {cur && (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <div>
            <Table dense rows={cur.models} columns={[
              { key: 'model', label: 'Model', render: (r) => r.model.includes('v6 main') ? <span className="text-orange-300 font-semibold">{r.model}</span> : r.model },
              { key: 'R2', label: 'R²', align: 'right', render: (r) => fmt(r.R2, 3) },
              { key: 'MAE', label: 'MAE', align: 'right', render: (r) => fmt(r.MAE, 2) },
              { key: 'RMSE', label: 'RMSE', align: 'right', render: (r) => fmt(r.RMSE, 2) },
              { key: 'bias', label: 'Bias', align: 'right', render: (r) => fmt(r.bias, 2, true) }
            ]} />
            <p className="text-[10px] text-slate-400 mt-2">{fmtInt(cur.rows)} unique cell × date rows. Errors in °C.</p>
            <h4 className="text-xs font-semibold text-white mt-4 mb-2">v6 main model by season</h4>
            <Table dense rows={cur.by_season} columns={[
              { key: 'season', label: 'Season' },
              { key: 'n', label: 'Rows', align: 'right', render: (r) => fmtInt(r.n) },
              { key: 'R2', label: 'R²', align: 'right', render: (r) => fmt(r.R2, 3) },
              { key: 'MAE', label: 'MAE', align: 'right', render: (r) => fmt(r.MAE, 2) },
              { key: 'bias', label: 'Bias', align: 'right', render: (r) => fmt(r.bias, 2, true) }
            ]} />
            {cur.target === 'anomaly' && (
              <div className="mt-3"><Pill color="blue">Spatial CV scores the within-date pattern (each date's city mean removed)</Pill></div>
            )}
          </div>
          <div>
            <h4 className="text-xs font-semibold text-white mb-2">v6 predicted vs measured ({unit}, 1,500-row sample)</h4>
            <ResponsiveContainer width="100%" height={320}>
              <ScatterChart margin={{ top: 10, right: 10, bottom: 20, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis type="number" dataKey="obs" name="Measured" domain={range} stroke="#94a3b8" fontSize={10}
                  label={{ value: 'Measured', position: 'insideBottom', offset: -10, fill: '#94a3b8', fontSize: 10 }} />
                <YAxis type="number" dataKey="pred" name="v6 predicted" domain={range} stroke="#94a3b8" fontSize={10} />
                <ReferenceLine segment={[{ x: range[0], y: range[0] }, { x: range[1], y: range[1] }]} stroke="#64748b" strokeDasharray="4 3" />
                <Tooltip {...chartTooltipStyle} formatter={(v) => `${fmt(v, 2)}`} />
                <Scatter data={cur.scatter} fill="#f97316" fillOpacity={0.35} isAnimationActive={false} shape="circle" />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </Card>
  );
}
