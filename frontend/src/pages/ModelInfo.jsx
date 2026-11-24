import React from 'react';
import Navbar from '../components/Navbar';
import StatCard from '../components/StatCard';
import { Cpu, Award, Binary, CheckCircle2, ShieldCheck, Database, Layers } from 'lucide-react';

export default function ModelInfo() {
  const modelMetrics = [
    { model: 'Physics_Only (Ts_phys)', mae: 3.1386, rmse: 3.8947, r2: 0.5428, bias: -2.2307 },
    { model: 'Ts_phys + XGBoost_GPU', mae: 2.4358, rmse: 3.1558, r2: 0.6998, bias: -0.1035 },
    { model: 'Ts_phys + LightGBM', mae: 2.4502, rmse: 3.1695, r2: 0.6972, bias: -0.0903 },
    { model: 'Ts_phys + CatBoost_GPU (Current)', mae: 1.4776, rmse: 1.9079, r2: 0.8903, bias: 0.2691, active: true },
    { model: 'Ts_phys + 3-Model Ensemble', mae: 1.9330, rmse: 2.4888, r2: 0.8133, bias: 0.0251 }
  ];

  const physParams = [
    { param: 'c_tree', value: 0.690323, desc: 'Evaporative latent cooling fraction for tree canopy' },
    { param: 'c_grass', value: 0.244550, desc: 'Evaporative cooling fraction for grassland' },
    { param: 'c_water', value: 0.949999, desc: 'Latent heat sink coefficient for open water surfaces' },
    { param: 'a_drag', value: 59.161784, desc: 'Surface aerodynamic drag coefficient (s/m)' },
    { param: 'c_morph', value: 1.143123, desc: 'Urban morphological aerodynamic roughness multiplier' }
  ];

  return (
    <div className="flex-1 flex flex-col min-h-screen bg-slate-900">
      <Navbar title="CatBoost Model Architecture & Physics Verification" />

      <main className="p-6 space-y-6 max-w-7xl mx-auto w-full">
        {/* Model Spec Overview */}
        <div className="p-6 rounded-xl bg-slate-950/80 border border-slate-800 shadow-xl space-y-4">
          <div className="flex items-center justify-between pb-4 border-b border-slate-800">
            <div>
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Cpu className="w-5 h-5 text-orange-400" />
                Model Specifications: cb_res_mean.cbm
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Pre-trained Gradient Boosted Decision Tree (GBDT) predicting empirical residual corrections to linearized surface energy balance.
              </p>
            </div>
            <span className="text-xs font-mono px-3 py-1 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-semibold">
              Verified Production Weights
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs font-mono">
            <div className="p-3.5 rounded-lg bg-slate-900 border border-slate-800">
              <span className="text-[10px] text-slate-400 font-sans uppercase">Total Trees</span>
              <p className="text-xl font-bold text-white mt-1">508</p>
            </div>
            <div className="p-3.5 rounded-lg bg-slate-900 border border-slate-800">
              <span className="text-[10px] text-slate-400 font-sans uppercase">Features</span>
              <p className="text-xl font-bold text-orange-400 mt-1">68</p>
            </div>
            <div className="p-3.5 rounded-lg bg-slate-900 border border-slate-800">
              <span className="text-[10px] text-slate-400 font-sans uppercase">Tree Depth</span>
              <p className="text-xl font-bold text-white mt-1">7</p>
            </div>
            <div className="p-3.5 rounded-lg bg-slate-900 border border-slate-800">
              <span className="text-[10px] text-slate-400 font-sans uppercase">Loss Function</span>
              <p className="text-xl font-bold text-emerald-400 mt-1">RMSE</p>
            </div>
          </div>
        </div>

        {/* Model Benchmark Accuracy Table */}
        <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 shadow-xl space-y-3">
          <div>
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Award className="w-4 h-4 text-orange-400" />
              Comparative Accuracy Evaluation (Pune 2025 Test Set)
            </h3>
            <p className="text-xs text-slate-400">From verified benchmark in <code className="text-orange-300">pune_v6_model_summary.json</code></p>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-slate-300">
              <thead className="bg-slate-900 text-slate-400 uppercase text-[10px] font-semibold border-b border-slate-800">
                <tr>
                  <th className="py-2.5 px-4">Architecture</th>
                  <th className="py-2.5 px-4">MAE (°C)</th>
                  <th className="py-2.5 px-4">RMSE (°C)</th>
                  <th className="py-2.5 px-4">R² Score</th>
                  <th className="py-2.5 px-4">Bias (°C)</th>
                  <th className="py-2.5 px-4">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80 font-mono">
                {modelMetrics.map((m, idx) => (
                  <tr key={idx} className={m.active ? 'bg-orange-500/10 font-bold' : 'hover:bg-slate-900/40'}>
                    <td className="py-2.5 px-4 font-sans text-slate-200">{m.model}</td>
                    <td className="py-2.5 px-4 text-emerald-400">{m.mae.toFixed(4)}</td>
                    <td className="py-2.5 px-4 text-white">{m.rmse.toFixed(4)}</td>
                    <td className="py-2.5 px-4 text-orange-400">{m.r2.toFixed(4)}</td>
                    <td className="py-2.5 px-4 text-slate-400">{m.bias.toFixed(4)}</td>
                    <td className="py-2.5 px-4 font-sans">
                      {m.active ? (
                        <span className="text-[10px] px-2 py-0.5 rounded bg-orange-500/20 text-orange-400 border border-orange-500/30">
                          Active Model
                        </span>
                      ) : (
                        <span className="text-[10px] text-slate-500">Benchmark</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Physics Formulation & Constants */}
        <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 shadow-xl space-y-4">
          <div>
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
              Surface Energy Balance Physical Parameters
            </h3>
            <p className="text-xs text-slate-400">Calibrated physics baseline coefficients (Ts_phys)</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-2 text-xs">
              {physParams.map((p, idx) => (
                <div key={idx} className="p-3 rounded-lg bg-slate-900 border border-slate-800 flex items-center justify-between">
                  <div>
                    <span className="font-mono text-orange-400 font-bold">{p.param}</span>
                    <p className="text-[11px] text-slate-400 mt-0.5">{p.desc}</p>
                  </div>
                  <span className="font-mono text-white text-xs font-bold pl-3">{p.value}</span>
                </div>
              ))}
            </div>

            <div className="p-4 rounded-lg bg-slate-900/60 border border-slate-800 text-xs space-y-2 text-slate-300">
              <h4 className="font-semibold text-white">Linearized Surface Energy Balance Formulation</h4>
              <p className="text-[11px] font-mono text-slate-400 leading-relaxed">
                T_s,phys = T_a + (abs_sw + net_lw + latent) / (4·ε·σ·T_a³ + ρ·c_p / r_a)
              </p>
              <ul className="list-disc list-inside space-y-1 text-[11px] text-slate-400 pt-1">
                <li><strong className="text-slate-300">σ</strong>: Stefan-Boltzmann Constant (5.67037 × 10⁻⁸ W/m²K⁴)</li>
                <li><strong className="text-slate-300">ρ·c_p</strong>: Volumetric Heat Capacity of Air (1225.0 J/m³K)</li>
                <li><strong className="text-slate-300">r_a</strong>: Aerodynamic Resistance based on wind and canyon morphology</li>
                <li><strong className="text-slate-300">f_evap</strong>: Latent evaporative cooling fraction</li>
              </ul>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
