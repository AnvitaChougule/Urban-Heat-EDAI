const express = require('express');
const router = express.Router();
const v6 = require('../controllers/v6Controller');

router.get('/status', v6.getStatus);
router.get('/heat-stress', v6.getHeatStress);
router.get('/hotspot-cells', v6.getHotspotCells);
router.get('/drivers', v6.getDrivers);
router.get('/scenarios', v6.getScenarios);
router.get('/plan', v6.getPlan);
router.get('/validation', v6.getValidation);
router.get('/plan/placement', v6.getPlanPlacement);
router.get('/heat-index', v6.getHeatIndex);
router.get('/holdout-2025', v6.getHoldout2025);
router.get('/holdout-2025/map', v6.getHoldout2025Map);
router.get('/model-vs-actual', v6.getModelVsActual);
router.get('/heatmap/info', v6.getHeatmapInfo);
router.get('/report', v6.getReport);
router.get('/report.html', v6.getReportHtml);
router.get('/report.md', v6.getReportMd);
router.get('/export/tables.zip', v6.getTablesZip);
router.get('/heatmap/:season/:kind.png', v6.getHeatmapImage);
router.get('/trends', v6.getTrends);
router.get('/seasonal-zones', v6.getSeasonalZones);
router.get('/simulator/options', v6.getSimulatorOptions);
router.get('/simulator/status', v6.getSimulatorStatus);
router.post('/simulator/run', v6.runSimulation);

module.exports = router;
