const express = require('express');
const router = express.Router();
const datasetController = require('../controllers/datasetController');

router.get('/metadata', datasetController.getMetadata);
router.get('/years', datasetController.getYears);
router.get('/regions', datasetController.getRegions);
router.get('/records', datasetController.getRecords);

module.exports = router;
