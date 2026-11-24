import React, { useState } from 'react';
import Navbar from '../components/Navbar';
import StatCard from '../components/StatCard';
import { predictionAPI } from '../services/api';
import { Play, CheckCircle2, AlertCircle, RefreshCw, Layers, Binary, ShieldCheck } from 'lucide-react';
import V6Holdout2025Panel from '../components/V6Holdout2025Panel';

export default function Predictions() {
  const [targetYear, setTargetYear] = useState(2025);
  const [anchorYear, setAnchorYear] = useState(2024);
  const [sampleFraction, setSampleFraction] = useState('0.10');
  const [computeShap, setComputeShap] = useState(true);

  const [isRunning, setIsRunning] = useState(false);
  const [status, setStatus] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const handleStartPrediction = async () => {
    setIsRunning(true);
    setError(null);
    setStatus({ progress: 10, step: 'Sending request to Python ML Engine...' });

    try {
      const res = await predictionAPI.run({
        target_year: parseInt(targetYear, 10),
        anchor_year: parseInt(anchorYear, 10),
        sample_frac: parseFloat(sampleFraction),
        compute_shap: computeShap
      });

      if (res.data.success) {
        const jobId = res.data.job_id;
        setStatus({ progress: 30, step: 'Running vectorized dynamic feature trends & energy balance...' });

        // Poll status until completion
        const pollInterval = setInterval(async () => {
          try {
            const stRes = await predictionAPI.getStatus(jobId);
            if (stRes.data.status === 'completed') {
              clearInterval(pollInterval);
              setStatus({ progress: 100, step: 'Prediction completed successfully!' });
              setIsRunning(false);

              // Fetch final summary
              const sumRes = await predictionAPI.getSummary(jobId);
              if (sumRes.data.success) {
                setResult(sumRes.data.summary);
              }
            } else if (stRes.data.status === 'failed') {
              clearInterval(pollInterval);
              setError(stRes.data.error || 'Prediction job failed.');
              setIsRunning(false);
            } else {
              setStatus({
                progress: stRes.data.progress || 50,
                step: stRes.data.current_step || 'Inference in progress...'
              });
            }
          } catch (pollErr) {
            // keep polling
          }
        }, 1500);
      }
    } catch (err) {
      setError(err.response?.data?.message || err.message);
      setIsRunning(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col min-h-screen bg-slate-900">
      <Navbar title="Pune Climate Intelligence Prediction Engine" />

      <main className="p-6 space-y-6 max-w-7xl mx-auto w-full">
        {/* v6 model: the recommended 2025 numbers (out-of-sample) */}
        <V6Holdout2025Panel />

        <div className="p-3 rounded-lg bg-amber-500/5 border border-amber-500/25 text-[11px] text-amber-200">
          <strong>Legacy CatBoost pipeline (below), kept for comparison.</strong> For 2025 it does not forecast weather: it takes
          each 2024 Landsat date (including a hot 2 May) and adds per-cell trends, so it describes “2025 with 2024’s weather”.
          On 2025 its hottest 10 % (P90) comes out about 5–6 °C above the measured value. Use the v6 results above for 2025.
        </div>

        {/* Configuration Card */}
        <div className="p-6 rounded-xl bg-slate-950/80 border border-slate-800 shadow-xl">
          <div className="flex items-center justify-between mb-4 pb-4 border-b border-slate-800">
            <div>
              <h3 className="text-base font-semibold text-white flex items-center gap-2">
                <Binary className="w-5 h-5 text-orange-400" />
                Legacy: Physics + CatBoost LST Prediction
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Calculates linearized energy balance baseline (<code className="text-orange-300">Ts_phys</code>) and predicts empirical residual correction (<code className="text-orange-300">ΔTs</code>).
              </p>
            </div>
            <span className="text-xs font-mono px-2.5 py-1 rounded bg-slate-800 text-slate-300 border border-slate-700">
              Model: cb_res_mean.cbm
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Target Year</label>
              <select
                value={targetYear}
                onChange={(e) => setTargetYear(e.target.value)}
                disabled={isRunning}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-orange-500"
              >
                <option value={2025}>2025 (2024 weather replayed + trend)</option>
                <option value={2024}>2024 (Historical Observed)</option>
                <option value={2023}>2023 (Historical Observed)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Anchor Year</label>
              <input
                type="text"
                disabled
                value={anchorYear}
                className="w-full bg-slate-900/60 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-400 cursor-not-allowed font-mono"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Data Sampling</label>
              <select
                value={sampleFraction}
                onChange={(e) => setSampleFraction(e.target.value)}
                disabled={isRunning}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-orange-500"
              >
                <option value="0.05">Fast Preview (5% - ~30,000 points)</option>
                <option value="0.10">Standard Evaluation (10% - ~60,000 points)</option>
                <option value="0.25">High Density (25% - ~150,000 points)</option>
                <option value="1.0">Complete Dataset (100% - Full Scale)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">TreeSHAP Calculation</label>
              <label className="flex items-center gap-2 mt-2 cursor-pointer text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={computeShap}
                  onChange={(e) => setComputeShap(e.target.checked)}
                  disabled={isRunning}
                  className="rounded bg-slate-900 border-slate-700 text-orange-500 focus:ring-0"
                />
                <span>Exact Feature SHAP (Additivity Check)</span>
              </label>
            </div>
          </div>

          <div className="mt-6 flex items-center justify-between pt-4 border-t border-slate-800">
            <span className="text-xs text-slate-400 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
              Verified formula: <code className="text-slate-200">Final LST = Ts_phys + CatBoost_Residual</code>
            </span>

            <button
              onClick={handleStartPrediction}
              disabled={isRunning}
              className={`px-5 py-2.5 rounded-lg text-xs font-semibold flex items-center gap-2 transition-all ${
                isRunning
                  ? 'bg-slate-800 text-slate-400 cursor-not-allowed'
                  : 'bg-orange-500 hover:bg-orange-600 text-white shadow-lg shadow-orange-500/20'
              }`}
            >
              {isRunning ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Processing Pipeline...
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 fill-current" />
                  Execute Prediction Pipeline
                </>
              )}
            </button>
          </div>
        </div>

        {/* Real-Time Progress Bar */}
        {status && (
          <div className="p-4 rounded-xl bg-slate-950/70 border border-slate-800 space-y-2">
            <div className="flex justify-between text-xs">
              <span className="text-slate-300 font-medium">{status.step}</span>
              <span className="font-mono text-orange-400 font-bold">{Math.round(status.progress)}%</span>
            </div>
            <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-orange-500 to-amber-400 transition-all duration-300"
                style={{ width: `${status.progress}%` }}
              />
            </div>
          </div>
        )}

        {/* Error Alert */}
        {error && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2.5">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>Prediction Execution Error: {error}</span>
          </div>
        )}

        {/* Results Overview (if completed) */}
        {result?.metrics && (
          <div className="space-y-6">
            <h3 className="text-sm font-semibold text-white uppercase tracking-wider text-slate-400">
              CatBoost Output Metrics ({result.metrics.prediction_year}{result.metrics.prediction_year === 2025 ? ' — 2024 weather replayed + trend' : ''})
            </h3>

            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <span className="text-[10px] text-slate-400 uppercase">Mean LST</span>
                <p className="text-lg font-bold font-mono text-white mt-1">{result.metrics.mean_predicted_lst_C}°C</p>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <span className="text-[10px] text-slate-400 uppercase">Median LST</span>
                <p className="text-lg font-bold font-mono text-white mt-1">{result.metrics.median_predicted_lst_C}°C</p>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <span className="text-[10px] text-slate-400 uppercase">10th Percentile (P10)</span>
                <p className="text-lg font-bold font-mono text-emerald-400 mt-1">{result.metrics.p10_predicted_lst_C}°C</p>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <span className="text-[10px] text-slate-400 uppercase">90th Percentile (P90)</span>
                <p className="text-lg font-bold font-mono text-rose-400 mt-1">{result.metrics.p90_predicted_lst_C}°C</p>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <span className="text-[10px] text-slate-400 uppercase">Mean Physics LST</span>
                <p className="text-lg font-bold font-mono text-slate-300 mt-1">{result.metrics.mean_physics_lst_C}°C</p>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <span className="text-[10px] text-slate-400 uppercase">Mean CatBoost Residual</span>
                <p className="text-lg font-bold font-mono text-orange-400 mt-1">{result.metrics.mean_residual_C}°C</p>
              </div>
            </div>

            {/* Regional Summaries Table */}
            {result.regional_summaries && (
              <div className="p-5 rounded-xl bg-slate-950/70 border border-slate-800">
                <h4 className="text-sm font-semibold text-white mb-3">Regional Aggregations (R1–R8)</h4>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs text-slate-300">
                    <thead className="bg-slate-900 text-slate-400 uppercase text-[10px]">
                      <tr>
                        <th className="p-2.5">Region ID</th>
                        <th className="p-2.5">Point Count</th>
                        <th className="p-2.5">Mean LST</th>
                        <th className="p-2.5">Std Dev</th>
                        <th className="p-2.5">Physics LST</th>
                        <th className="p-2.5">Residual</th>
                        <th className="p-2.5">Min / Max</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800 font-mono">
                      {result.regional_summaries.map((r, i) => (
                        <tr key={i} className="hover:bg-slate-900/50">
                          <td className="p-2.5 font-bold text-orange-400">{r.region_id}</td>
                          <td className="p-2.5 text-slate-200">{r.point_count?.toLocaleString()}</td>
                          <td className="p-2.5 text-white font-bold">{r.mean_predicted_lst_C}°C</td>
                          <td className="p-2.5 text-slate-400">{r.std_predicted_lst_C}°C</td>
                          <td className="p-2.5 text-slate-300">{r.mean_physics_lst_C}°C</td>
                          <td className="p-2.5 text-orange-300">{r.mean_catboost_residual_C}°C</td>
                          <td className="p-2.5 text-slate-400">{r.min_predicted_lst_C}°C - {r.max_predicted_lst_C}°C</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
