const express = require('express');
const router = express.Router();
const predictionController = require('../controllers/predictionController');
const { optionalAuth } = require('../middleware/auth');

router.post('/run', optionalAuth, predictionController.runPrediction);
router.get('/', predictionController.getPredictionList);
router.get('/:id/status', predictionController.getPredictionStatus);
router.get('/:id/summary', predictionController.getPredictionSummary);
router.get('/:id/map-data', predictionController.getMapData);

module.exports = router;
