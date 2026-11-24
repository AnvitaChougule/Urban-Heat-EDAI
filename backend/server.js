const express = require('express');
const cors = require('cors');
require('dotenv').config();

const { initDB } = require('./src/config/db');
const authRoutes = require('./src/routes/authRoutes');
const dashboardRoutes = require('./src/routes/dashboardRoutes');
const datasetRoutes = require('./src/routes/datasetRoutes');
const predictionRoutes = require('./src/routes/predictionRoutes');
const shapRoutes = require('./src/routes/shapRoutes');
const environmentRoutes = require('./src/routes/environmentRoutes');
const recommendationRoutes = require('./src/routes/recommendationRoutes');
const reportRoutes = require('./src/routes/reportRoutes');
const newsRoutes = require('./src/routes/newsRoutes');
const heatmapRoutes = require('./src/routes/heatmapRoutes');
const v6Routes = require('./src/routes/v6Routes');

const app = express();
const PORT = process.env.PORT || 5000;

// Middleware
app.use(cors());
app.use(express.json());

// Routes
app.use('/api/auth', authRoutes);
app.use('/api/dashboard', dashboardRoutes);
app.use('/api/dataset', datasetRoutes);
app.use('/api/predictions', predictionRoutes);
app.use('/api/shap', shapRoutes);
app.use('/api/environment', environmentRoutes);
app.use('/api/recommendations', recommendationRoutes);
app.use('/api/reports', reportRoutes);
app.use('/api/news', newsRoutes);
app.use('/api/heatmap', heatmapRoutes);
app.use('/api/v6', v6Routes);

app.get('/api/health', (req, res) => {
  res.json({
    status: 'healthy',
    service: 'Pune Urban Heat Node.js Backend',
    timestamp: new Date().toISOString()
  });
});

// Error handling middleware
app.use((err, req, res, next) => {
  console.error('[Error Handler]', err);
  res.status(500).json({ success: false, message: err.message || 'Internal server error' });
});

async function startServer() {
  await initDB();
  app.listen(PORT, () => {
    console.log(`[Express] Backend server running on http://localhost:${PORT}`);
  });
}

startServer();
