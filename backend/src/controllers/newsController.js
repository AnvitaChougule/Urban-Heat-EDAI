const mlClient = require('../services/mlClient');

exports.getNewsEvents = async (req, res) => {
  try {
    const { region_id } = req.query;
    const data = await mlClient.getNewsEvents(region_id);
    res.json(data);
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.refreshNews = async (req, res) => {
  try {
    const data = await mlClient.refreshNews();
    res.json(data);
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};
