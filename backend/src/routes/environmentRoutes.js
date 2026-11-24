const express = require('express');
const router = express.Router();
const environmentController = require('../controllers/environmentController');

router.get('/overview', environmentController.getOverview);
router.get('/correlation', environmentController.getCorrelation);
router.get('/features', environmentController.getFeatures);

module.exports = router;
