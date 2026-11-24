import React from 'react';
import Navbar from '../components/Navbar';
import { useAuth } from '../context/AuthContext';
import { User, Shield, Building, Mail, Key, Calendar } from 'lucide-react';

export default function UserProfile() {
  const { user } = useAuth();

  return (
    <div className="flex-1 flex flex-col min-h-screen bg-slate-900">
      <Navbar title="User Profile & System Access" />

      <main className="p-6 space-y-6 max-w-4xl mx-auto w-full">
        {/* Profile Card */}
        <div className="p-6 rounded-xl bg-slate-950/80 border border-slate-800 shadow-xl space-y-6">
          <div className="flex items-center gap-4 pb-6 border-b border-slate-800">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-orange-600 to-amber-500 text-white flex items-center justify-center font-bold text-2xl shadow-lg shadow-orange-500/20">
              {user?.full_name ? user.full_name[0].toUpperCase() : 'U'}
            </div>
            <div>
              <h3 className="text-lg font-bold text-white">{user?.full_name || 'Climate Researcher'}</h3>
              <p className="text-xs text-slate-400 mt-0.5">@{user?.username || 'user'}</p>
              <div className="mt-2 flex items-center gap-2">
                <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded bg-orange-500/20 text-orange-400 border border-orange-500/30">
                  Role: {user?.role || 'researcher'}
                </span>
                <span className="text-[10px] px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                  Authenticated JWT Session
                </span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="p-4 rounded-lg bg-slate-900 border border-slate-800 space-y-1">
              <span className="text-slate-400 flex items-center gap-1.5">
                <Mail className="w-3.5 h-3.5 text-orange-400" /> Email Address
              </span>
              <p className="text-slate-200 font-medium font-mono text-sm">{user?.email || 'user@puneheat.gov.in'}</p>
            </div>

            <div className="p-4 rounded-lg bg-slate-900 border border-slate-800 space-y-1">
              <span className="text-slate-400 flex items-center gap-1.5">
                <Building className="w-3.5 h-3.5 text-orange-400" /> Organization
              </span>
              <p className="text-slate-200 font-medium text-sm">{user?.organization || 'Pune Municipal Corporation'}</p>
            </div>

            <div className="p-4 rounded-lg bg-slate-900 border border-slate-800 space-y-1">
              <span className="text-slate-400 flex items-center gap-1.5">
                <Shield className="w-3.5 h-3.5 text-emerald-400" /> Access Privileges
              </span>
              <p className="text-slate-200 font-medium text-sm">Full Model Inference, SHAP Explainability & Policy Reports</p>
            </div>

            <div className="p-4 rounded-lg bg-slate-900 border border-slate-800 space-y-1">
              <span className="text-slate-400 flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-blue-400" /> Default Unit
              </span>
              <p className="text-slate-200 font-medium text-sm">Celsius (°C) | Coordinate Grid EPSG:4326</p>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
