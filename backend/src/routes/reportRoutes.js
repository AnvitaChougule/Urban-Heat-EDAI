const express = require('express');
const router = express.Router();
const reportController = require('../controllers/reportController');

router.get('/:predictionId', reportController.getReport);
router.get('/:predictionId/download', reportController.downloadReport);

module.exports = router;
