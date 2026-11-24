import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import Sidebar from './components/Sidebar';

// Pages
import Dashboard from './pages/Dashboard';
import HeatMap from './pages/HeatMap';
import Predictions from './pages/Predictions';
import HistoricalExplorer from './pages/HistoricalExplorer';
import ShapExplainability from './pages/ShapExplainability';
import EnvironmentalAnalysis from './pages/EnvironmentalAnalysis';
import MitigationRecommendations from './pages/MitigationRecommendations';
import Reports from './pages/Reports';
import ModelInfo from './pages/ModelInfo';
import UserProfile from './pages/UserProfile';
import CoolingSimulator from './pages/CoolingSimulator';
import HeatStressHotspots from './pages/HeatStressHotspots';
import HeatDrivers from './pages/HeatDrivers';
import OptimalPlan from './pages/OptimalPlan';
import TrendsZones from './pages/TrendsZones';
import ModelValidation from './pages/ModelValidation';
import Login from './pages/Login';
import Register from './pages/Register';

function Layout({ children }) {
  return (
    <div className="flex min-h-screen bg-slate-900 text-slate-100">
      <Sidebar />
      <div className="flex-1 ml-64 flex flex-col min-w-0">
        {children}
      </div>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Auth Routes */}
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />

          {/* Main App Routes with Sidebar */}
          <Route path="/" element={<Layout><Dashboard /></Layout>} />
          <Route path="/map" element={<Layout><HeatMap /></Layout>} />
          <Route path="/predictions" element={<Layout><Predictions /></Layout>} />
          <Route path="/explorer" element={<Layout><HistoricalExplorer /></Layout>} />
          <Route path="/shap" element={<Layout><ShapExplainability /></Layout>} />
          <Route path="/environment" element={<Layout><EnvironmentalAnalysis /></Layout>} />
          <Route path="/recommendations" element={<Layout><MitigationRecommendations /></Layout>} />
          <Route path="/hotspots" element={<Layout><HeatStressHotspots /></Layout>} />
          <Route path="/drivers" element={<Layout><HeatDrivers /></Layout>} />
          <Route path="/trends" element={<Layout><TrendsZones /></Layout>} />
          <Route path="/simulator" element={<Layout><CoolingSimulator /></Layout>} />
          <Route path="/plan" element={<Layout><OptimalPlan /></Layout>} />
          <Route path="/validation" element={<Layout><ModelValidation /></Layout>} />
          <Route path="/reports" element={<Layout><Reports /></Layout>} />
          <Route path="/model-info" element={<Layout><ModelInfo /></Layout>} />
          <Route path="/profile" element={<Layout><UserProfile /></Layout>} />

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
