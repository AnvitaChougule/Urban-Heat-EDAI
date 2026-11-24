const mlClient = require('../services/mlClient');

exports.getGlobalShap = async (req, res) => {
  try {
    const data = await mlClient.getGlobalShap();
    res.json({ success: true, ...data });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.getLocalShap = async (req, res) => {
  try {
    const { lat, lon, year } = req.body;
    if (lat === undefined || lon === undefined) {
      return res.status(400).json({ success: false, message: 'Please provide lat and lon coordinates' });
    }
    const data = await mlClient.getLocalShap({
      lat: parseFloat(lat),
      lon: parseFloat(lon),
      year: year ? parseInt(year, 10) : 2025
    });
    res.json({ success: true, explanation: data });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};
