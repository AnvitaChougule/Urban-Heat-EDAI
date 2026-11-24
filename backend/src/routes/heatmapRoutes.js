const express = require('express');
const router = express.Router();
const heatmapController = require('../controllers/heatmapController');

router.get('/data', heatmapController.getHeatmapData);
router.get('/metrics', heatmapController.getHeatmapMetrics);
router.get('/forecast', heatmapController.getForecastImage);
router.get('/observed', heatmapController.getObservedImage);
router.get('/comparison', heatmapController.getComparisonImage);

module.exports = router;
