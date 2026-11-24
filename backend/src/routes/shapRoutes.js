const express = require('express');
const router = express.Router();
const shapController = require('../controllers/shapController');

router.get('/global', shapController.getGlobalShap);
router.post('/local', shapController.getLocalShap);

module.exports = router;
