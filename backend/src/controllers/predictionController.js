const mlClient = require('../services/mlClient');
const { db, inMemoryStore } = require('../config/db');

exports.runPrediction = async (req, res) => {
  try {
    const { target_year, anchor_year, sample_frac, compute_shap } = req.body;
    const year = target_year ? parseInt(target_year, 10) : 2025;
    const anchor = anchor_year ? parseInt(anchor_year, 10) : 2024;

    const mlResponse = await mlClient.runPrediction({
      target_year: year,
      anchor_year: anchor,
      sample_frac: sample_frac ? parseFloat(sample_frac) : null,
      compute_shap: compute_shap !== false
    });

    const runId = mlResponse.job_id;
    const userId = req.user ? req.user.id : null;

    // Record in DB
    if (db.isMySQLConnected()) {
      await db.query(
        `INSERT INTO prediction_runs (id, user_id, prediction_year, anchor_year, status, current_step)
         VALUES (?, ?, ?, ?, 'pending', 'Initiated via API')`,
        [runId, userId, year, anchor]
      );
    } else {
      inMemoryStore.prediction_runs.push({
        id: runId,
        user_id: userId,
        prediction_year: year,
        anchor_year: anchor,
        status: 'pending',
        progress_pct: 0,
        current_step: 'Initiated via API',
        created_at: new Date()
      });
    }

    res.json({
      success: true,
      job_id: runId,
      status: 'pending',
      message: mlResponse.message
    });
  } catch (err) {
    console.error('Run prediction error:', err);
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.getPredictionStatus = async (req, res) => {
  try {
    const { id } = req.params;
    const statusData = await mlClient.getPredictionStatus(id);

    // Update DB status if completed or failed
    if (db.isMySQLConnected() && (statusData.status === 'completed' || statusData.status === 'failed')) {
      await db.query(
        'UPDATE prediction_runs SET status = ?, progress_pct = ?, current_step = ? WHERE id = ?',
        [statusData.status, statusData.progress, statusData.current_step, id]
      );
    }

    res.json({ success: true, ...statusData });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.getPredictionList = async (req, res) => {
  try {
    if (db.isMySQLConnected()) {
      const [runs] = await db.query('SELECT * FROM prediction_runs ORDER BY created_at DESC LIMIT 50');
      return res.json({ success: true, runs: runs || [] });
    }
    res.json({ success: true, runs: inMemoryStore.prediction_runs });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.getPredictionSummary = async (req, res) => {
  try {
    const { id } = req.params;
    const summaryData = await mlClient.getPredictionSummary(id);
    res.json({ success: true, summary: summaryData });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.getMapData = async (req, res) => {
  try {
    const { id } = req.params;
    const { max_points, region_id } = req.query;
    const mapData = await mlClient.getMapData(id, {
      max_points: max_points ? parseInt(max_points, 10) : 2500,
      region_id
    });
    res.json({ success: true, ...mapData });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};
