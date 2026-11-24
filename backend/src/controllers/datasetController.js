const mlClient = require('../services/mlClient');

exports.getMetadata = async (req, res) => {
  try {
    const data = await mlClient.getDatasetMetadata();
    res.json({ success: true, metadata: data });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.getYears = async (req, res) => {
  try {
    const data = await mlClient.getDatasetYears();
    res.json({ success: true, ...data });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.getRegions = async (req, res) => {
  try {
    const data = await mlClient.getDatasetRegions();
    res.json({ success: true, ...data });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.getRecords = async (req, res) => {
  try {
    const { year, region_id, limit, offset } = req.query;
    const data = await mlClient.getDatasetRecords({
      year: year ? parseInt(year, 10) : 2024,
      region_id,
      limit: limit ? parseInt(limit, 10) : 50,
      offset: offset ? parseInt(offset, 10) : 0
    });
    res.json({ success: true, ...data });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};
