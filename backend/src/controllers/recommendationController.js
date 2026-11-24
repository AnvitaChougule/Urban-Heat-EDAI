const mlClient = require('../services/mlClient');

exports.getRecommendations = async (req, res) => {
  try {
    const { predictionId } = req.params;
    const data = await mlClient.getRecommendations(predictionId);
    res.json({ success: true, ...data });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};
