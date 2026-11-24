const mlClient = require('../services/mlClient');

exports.getReport = async (req, res) => {
  try {
    const { predictionId } = req.params;
    const data = await mlClient.getMarkdownReport(predictionId);
    res.json({ success: true, ...data });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.downloadReport = async (req, res) => {
  try {
    const { predictionId } = req.params;
    const data = await mlClient.getMarkdownReport(predictionId);
    res.setHeader('Content-Type', 'text/markdown');
    res.setHeader('Content-Disposition', `attachment; filename="pune_heat_report_${predictionId}.md"`);
    res.send(data.markdown || '# Pune Heat Report');
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};
