const express = require('express');
const router = express.Router();
const newsController = require('../controllers/newsController');

router.get('/', newsController.getNewsEvents);
router.post('/refresh', newsController.refreshNews);

module.exports = router;
