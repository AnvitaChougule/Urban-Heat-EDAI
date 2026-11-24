import React from 'react';
import { useAuth } from '../context/AuthContext';
import { LogOut, User, Bell, Activity } from 'lucide-react';
import { Link } from 'react-router-dom';

export default function Navbar({ title = 'Pune Urban Heat Intelligence Platform' }) {
  const { user, logout, isAuthenticated } = useAuth();

  return (
    <header className="h-16 bg-slate-900/90 backdrop-blur border-b border-slate-800 px-6 flex items-center justify-between sticky top-0 z-20">
      <div>
        <h2 className="text-base font-semibold text-white tracking-tight">{title}</h2>
        <p className="text-xs text-slate-400">Physics-Informed Land Surface Temperature Analytics (PMC)</p>
      </div>

      <div className="flex items-center gap-4">
        {/* Live Status Indicator */}
        <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-800/80 border border-slate-700/60 text-xs text-slate-300">
          <Activity className="w-3.5 h-3.5 text-orange-400 animate-pulse" />
          <span>Forecast Horizon: <strong className="text-orange-400 font-mono">2025</strong></span>
        </div>

        {/* User Pill / Login Link */}
        {isAuthenticated ? (
          <div className="flex items-center gap-3">
            <Link
              to="/profile"
              className="flex items-center gap-2.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200 transition-colors"
            >
              <div className="w-5 h-5 rounded-full bg-orange-500/20 text-orange-400 flex items-center justify-center font-bold text-[10px]">
                {user?.full_name ? user.full_name[0].toUpperCase() : 'U'}
              </div>
              <span className="font-medium">{user?.full_name || user?.username}</span>
              <span className="text-[10px] text-slate-400 font-normal">({user?.role})</span>
            </Link>

            <button
              onClick={logout}
              title="Logout"
              className="p-2 rounded-lg bg-slate-800 hover:bg-rose-950/40 text-slate-400 hover:text-rose-400 border border-slate-700 hover:border-rose-800 transition-colors"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-2">
            <Link
              to="/login"
              className="px-3.5 py-1.5 rounded-lg text-xs font-medium text-slate-200 hover:text-white hover:bg-slate-800 transition-colors"
            >
              Login
            </Link>
            <Link
              to="/register"
              className="px-3.5 py-1.5 rounded-lg text-xs font-medium bg-orange-500 hover:bg-orange-600 text-white transition-colors shadow-sm"
            >
              Register
            </Link>
          </div>
        )}
      </div>
    </header>
  );
}
