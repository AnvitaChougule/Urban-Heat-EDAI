import React, { useState, useEffect } from 'react';
import Navbar from '../components/Navbar';
import { environmentAPI } from '../services/api';
import { Leaf, TrendingUp, TrendingDown, Layers, BarChart3, HelpCircle } from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  LineChart,
  Line
} from 'recharts';

export default function EnvironmentalAnalysis() {
  const [correlations, setCorrelations] = useState([]);
  const [selectedFeature, setSelectedFeature] = useState('NDVI');
  const [binnedData, setBinnedData] = useState([]);
  const [loading, setLoading] = useState(true);

  const [overviewError, setOverviewError] = useState('');
  const [curveError, setCurveError] = useState('');
  const [curveLoading, setCurveLoading] = useState(false);

  const describeError = (err) =>
    err?.response?.data?.detail || err?.response?.data?.error || err?.response?.data?.message || err?.message || 'Request failed';

  // No made-up numbers on failure: show the error instead, so a broken ML service can't pass for real data.
  useEffect(() => {
    environmentAPI.getOverview()
      .then((res) => {
        if (res.data.success && res.data.correlations) {
          setCorrelations(res.data.correlations);
          setOverviewError('');
        } else {
          setOverviewError('The ML service returned no correlation data.');
        }
      })
      .catch((err) => {
        console.warn('Environment overview failed:', err);
        setCorrelations([]);
        setOverviewError(describeError(err));
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    setCurveLoading(true);
    environmentAPI.getCorrelation(selectedFeature)
      .then((res) => {
        const rows = res.data.success ? res.data.binned_distribution : null;
        if (rows && rows.length) {
          setBinnedData(rows);
          setCurveError('');
        } else {
          setBinnedData([]);
          setCurveError(`No decile data available for ${selectedFeature}.`);
        }
      })
      .catch((err) => {
        console.warn('Decile curve failed:', err);
        setBinnedData([]);
        setCurveError(describeError(err));
      })
      .finally(() => setCurveLoading(false));
  }, [selectedFeature]);

  const ErrorNote = ({ msg }) => (
    <div className="h-full w-full flex items-center justify-center text-center text-xs text-rose-300 px-6">
      <div>
        <p className="font-semibold">Could not load data from the ML service.</p>
        <p className="text-slate-400 mt-1 font-mono break-all">{msg}</p>
        <p className="text-slate-500 mt-2">Check that the ML service is running and can find data/v6/dataset/pune_dataset.parquet, then reload.</p>
      </div>
    </div>
  );

  return (
    <div className="flex-1 flex flex-col min-h-screen bg-slate-900">
      <Navbar title="Pune Environmental & Morphological Analysis" />

      <main className="p-6 space-y-6 max-w-7xl mx-auto w-full">
        {/* Informational Guidance */}
        <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 text-xs text-slate-300 flex items-start gap-3">
          <HelpCircle className="w-5 h-5 text-orange-400 shrink-0 mt-0.5" />
          <div>
            <h4 className="font-semibold text-white">Biophysical Index & Morphological Correlation Analysis</h4>
            <p className="text-slate-400 mt-0.5">
              Quantifies empirical linear associations between environmental indicators and Land Surface Temperature in Pune. Negative correlations identify natural cooling buffers (tree canopy, vegetation vigor, high albedo); positive correlations identify urban heat entrapment drivers (built-up density, impervious surfaces, street canyon aspect ratio).
            </p>
          </div>
        </div>

        {/* Correlations Bar Chart */}
        <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 shadow-xl space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-orange-400" />
                Pearson Correlation with Land Surface Temperature (LST)
              </h3>
              <p className="text-xs text-slate-400">Values range from −1.0 (strongest cooling) to +1.0 (strongest heating)</p>
            </div>
            <div className="flex items-center gap-4 text-xs">
              <span className="flex items-center gap-1.5 text-rose-400">
                <span className="w-2.5 h-2.5 rounded-sm bg-rose-500"></span> Positive (Heating)
              </span>
              <span className="flex items-center gap-1.5 text-emerald-400">
                <span className="w-2.5 h-2.5 rounded-sm bg-emerald-500"></span> Negative (Cooling)
              </span>
            </div>
          </div>

          <div className="h-72 w-full">
            {overviewError ? <ErrorNote msg={overviewError} /> : loading ? (
              <div className="h-full flex items-center justify-center text-xs text-slate-500">Loading correlations…</div>
            ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={correlations}
                margin={{ top: 10, right: 10, left: -20, bottom: 20 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="feature" stroke="#64748b" tick={{ fontSize: 11 }} angle={-30} textAnchor="end" />
                <YAxis domain={[-1, 1]} stroke="#64748b" tick={{ fontSize: 11 }} />
                <Tooltip
                  formatter={(val) => [`Correlation: ${val}`, 'r']}
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '0.5rem', fontSize: '12px' }}
                />
                <Bar dataKey="correlation" radius={[4, 4, 0, 0]}>
                  {correlations.map((entry, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={entry.correlation > 0 ? '#f43f5e' : '#10b981'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Feature Decile vs Mean LST Curve */}
        <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 shadow-xl space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h3 className="text-sm font-semibold text-white">Feature Decile Response Curve (Feature Value vs Mean LST)</h3>
              <p className="text-xs text-slate-400">Observe non-linear thermal responses across deciles of urban indicators</p>
            </div>

            <div className="flex items-center gap-2 text-xs">
              <span className="text-slate-400">Select Feature:</span>
              <select
                value={selectedFeature}
                onChange={(e) => setSelectedFeature(e.target.value)}
                className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-200 font-mono focus:border-orange-500 focus:outline-none"
              >
                {['NDVI', 'NDBI', 'albedo', 'wc_tree', 'impervious_frac', 'wind_speed', 'canyon_hw'].map((f) => (
                  <option key={f} value={f}>{f}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="h-64 w-full">
            {curveError ? <ErrorNote msg={curveError} /> : curveLoading && !binnedData.length ? (
              <div className="h-full flex items-center justify-center text-xs text-slate-500">Loading decile curve…</div>
            ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={binnedData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="feature_value" stroke="#64748b" tick={{ fontSize: 11 }} />
                <YAxis domain={['auto', 'auto']} stroke="#64748b" tick={{ fontSize: 11 }} unit="°C" />
                <Tooltip
                  formatter={(val) => [`${val}°C`, 'Mean LST']}
                  labelFormatter={(lbl) => `${selectedFeature} Value: ${lbl}`}
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '0.5rem', fontSize: '12px' }}
                />
                <Line
                  type="monotone"
                  dataKey="mean_lst"
                  stroke="#f97316"
                  strokeWidth={2.5}
                  dot={{ fill: '#f97316', r: 4 }}
                />
              </LineChart>
            </ResponsiveContainer>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
