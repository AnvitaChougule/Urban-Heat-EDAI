import React, { useEffect, useMemo, useState } from 'react';
import Navbar from '../components/Navbar';
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend, ReferenceLine } from 'recharts';
import { ShieldCheck, Sigma, Gauge, Activity } from 'lucide-react';
import { v6API } from '../services/api';
import StatCard from '../components/StatCard';
import ModelVsActual from '../components/ModelVsActual';
import { Card, Loading, ErrorBox, Limits, Pill, Table, fmt, fmtInt, chartTooltipStyle, errMsg } from '../components/V6Common';

const SHORT = {
  'date level only (no spatial model)': 'Date level only',
  'physics baseline only': 'Physics only',
  'v5-style XGBoost (free, on LST)': 'v5 XGBoost (free)',
  'constrained XGBoost (anomaly, no physics)': 'Constrained XGB',
  'baseline + constrained residual (main)': 'Physics + residual (main)'
};

export default function ModelValidation() {
  const [v, setV] = useState(null);
  const [err, setErr] = useState(null);
  const [aleFeat, setAleFeat] = useState(null);

  useEffect(() => {
    v6API.getValidation().then((r) => {
      setV(r.data);
      const feats = Object.keys(r.data.ale || {});
      if (feats.length) setAleFeat(feats[0]);
    }).catch((e) => setErr(errMsg(e)));
  }, []);

  const ablation = useMemo(() => {
    if (!v?.ablation) return [];
    const by = {};
    v.ablation.forEach((r) => {
      const k = SHORT[r.model] || r.model;
      by[k] = by[k] || { model: k };
      by[k][`${r.set}_R2`] = r.R2;
      by[k][`${r.set}_R2_spatial`] = r.R2_spatial;
      by[k][`${r.set}_RMSE`] = r.RMSE;
    });
    return Object.values(by);
  }, [v]);

  const aleData = useMemo(() => {
    const a = v?.ale?.[aleFeat];
    if (!a) return [];
    return a.ale_C.map((y, i) => ({ x: a.edges[i], ale: y }));
  }, [v, aleFeat]);

  const h = v?.headline || {};

  return (
    <div className="flex flex-col min-h-screen">
      <Navbar title="Model Validation — physics-informed v6 model" />
      <main className="p-6 space-y-6">
        {err && <ErrorBox message={err} />}
        {!v && !err && <Loading />}
        {v && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard title="Temporal hold-out RMSE" value={fmt(h.RMSE, 2)} unit="°C" icon={Gauge} color="orange" subtitle={h.test} />
              <StatCard title="Temporal R²" value={fmt(h.R2, 3)} icon={Activity} color="emerald" subtitle={`MAE ${fmt(h.MAE, 2)} °C · bias ${fmt(h.bias, 2, true)}`} />
              <StatCard title="Spatial-block R²" value={fmt(h.spatial_R2, 3)} icon={ShieldCheck} color="blue" subtitle={h.spatial_test} />
              <StatCard title="Spatial-block RMSE" value={fmt(h.spatial_RMSE, 2)} unit="°C" icon={Sigma} color="rose" subtitle="within-date pattern" />
            </div>

            <ModelVsActual />

            <Card title="Ablation: is physics costing or gaining accuracy?" icon={Activity}
              subtitle="R² of the within-city pattern under spatial-block CV and on the 2025 temporal hold-out">
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={ablation}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="model" stroke="#94a3b8" fontSize={10} />
                  <YAxis stroke="#94a3b8" fontSize={10} domain={[-0.1, 1]} />
                  <ReferenceLine y={0} stroke="#64748b" />
                  <Tooltip {...chartTooltipStyle} formatter={(x) => fmt(x, 3)} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="spatial_R2_spatial" name="Spatial CV — pattern R²" fill="#3b82f6" />
                  <Bar dataKey="temporal_R2_spatial" name="2025 hold-out — pattern R²" fill="#f97316" />
                  <Bar dataKey="temporal_R2" name="2025 hold-out — absolute R²" fill="#22c55e" />
                </BarChart>
              </ResponsiveContainer>
              <div className="mt-4">
                <Table dense rows={v.ablation || []} columns={[
                  { key: 'set', label: 'Test' },
                  { key: 'model', label: 'Model', render: (r) => SHORT[r.model] || r.model },
                  { key: 'n', label: 'Rows', align: 'right', render: (r) => fmtInt(r.n) },
                  { key: 'MAE', label: 'MAE', align: 'right', render: (r) => fmt(r.MAE, 2) },
                  { key: 'RMSE', label: 'RMSE', align: 'right', render: (r) => fmt(r.RMSE, 2) },
                  { key: 'bias', label: 'Bias', align: 'right', render: (r) => fmt(r.bias, 2, true) },
                  { key: 'R2', label: 'R²', align: 'right', render: (r) => fmt(r.R2, 3) },
                  { key: 'RMSE_spatial', label: 'Pattern RMSE', align: 'right', render: (r) => fmt(r.RMSE_spatial, 2) },
                  { key: 'R2_spatial', label: 'Pattern R²', align: 'right', render: (r) => fmt(r.R2_spatial, 3) }
                ]} />
              </div>
            </Card>

            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              {v.physics && (
                <Card title="Physics baseline (fitted energy balance)" icon={Sigma} subtitle={v.physics.fitted_on}>
                  <div className="p-3 rounded bg-slate-950 border border-slate-800 font-mono text-[11px] text-orange-200 mb-3">{v.physics.formula}</div>
                  <Table dense rows={Object.entries(v.physics.coefficients || {}).map(([k, val]) => ({ k, val }))} columns={[
                    { key: 'k', label: 'Coefficient' },
                    { key: 'val', label: 'Value', align: 'right', render: (r) => fmt(r.val, 4) },
                    { key: 'b', label: 'At bound', render: (r) => (v.physics.at_bound || []).includes(r.k) ? <Pill color="amber">yes</Pill> : '—' }
                  ]} />
                </Card>
              )}
              {v.monotone_constraints && (
                <Card title="Monotonic constraints" icon={ShieldCheck} subtitle="+1 = LST can only rise with the feature; −1 = only fall">
                  <div className="flex flex-wrap gap-1.5">
                    {v.monotone_constraints.map((c) => (
                      <Pill key={c.feature} color={c.direction > 0 ? 'rose' : 'blue'}>{c.feature} {c.direction > 0 ? '↑' : '↓'}</Pill>
                    ))}
                  </div>
                  {v.interval_coverage && (
                    <div className="mt-4">
                      <h4 className="text-xs font-semibold text-white mb-2">80 % interval coverage (target 0.80)</h4>
                      <Table dense rows={v.interval_coverage} columns={[
                        { key: 'set', label: 'Test' },
                        { key: 'scored_on', label: 'Scored on' },
                        { key: 'coverage_raw', label: 'Raw', align: 'right', render: (r) => fmt(r.coverage_raw, 3) },
                        { key: 'coverage_calibrated', label: 'Conformal', align: 'right', render: (r) => fmt(r.coverage_calibrated, 3) }
                      ]} />
                    </div>
                  )}
                </Card>
              )}
            </div>

            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              {aleData.length > 0 && (
                <Card title="Accumulated local effects (ALE)" subtitle="Robust to correlated features: how LST changes across a driver's range"
                  right={
                    <select value={aleFeat || ''} onChange={(e) => setAleFeat(e.target.value)} className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white">
                      {Object.keys(v.ale).map((f) => <option key={f}>{f}</option>)}
                    </select>
                  }>
                  <ResponsiveContainer width="100%" height={260}>
                    <LineChart data={aleData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="x" stroke="#94a3b8" fontSize={10} tickFormatter={(x) => fmt(x, 2)} />
                      <YAxis stroke="#94a3b8" fontSize={10} unit=" °C" />
                      <ReferenceLine y={0} stroke="#64748b" />
                      <Tooltip {...chartTooltipStyle} formatter={(x) => `${fmt(x, 2, true)} °C`} labelFormatter={(x) => `${aleFeat} = ${fmt(x, 3)}`} />
                      <Line type="monotone" dataKey="ale" stroke="#f97316" strokeWidth={2} dot={{ r: 3 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </Card>
              )}
              {v.shap_residual_global && (
                <Card title="Global SHAP of the residual model" subtitle="Mean |SHAP| (°C) — what the residual XGBoost uses on top of physics">
                  <ResponsiveContainer width="100%" height={260}>
                    <BarChart data={v.shap_residual_global.slice(0, 12)} layout="vertical" margin={{ left: 30 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis type="number" stroke="#94a3b8" fontSize={10} />
                      <YAxis type="category" dataKey="feature" stroke="#94a3b8" fontSize={9} width={110} />
                      <Tooltip {...chartTooltipStyle} formatter={(x) => fmt(x, 3)} />
                      <Bar dataKey="mean_abs_shap" name="Mean |SHAP|" fill="#a855f7" />
                    </BarChart>
                  </ResponsiveContainer>
                </Card>
              )}
            </div>

            <Limits title="Validation notes" items={v.notes} />
          </>
        )}
      </main>
    </div>
  );
}
