const mlClient = require('../services/mlClient');

exports.getOverview = async (req, res) => {
  try {
    const data = await mlClient.getEnvironmentOverview();
    res.json({ success: true, ...data });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.getCorrelation = async (req, res) => {
  try {
    const { feature } = req.query;
    const data = await mlClient.getEnvironmentCorrelation(feature || 'NDVI');
    res.json({ success: true, ...data });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};

exports.getFeatures = async (req, res) => {
  try {
    const features = [
      { id: 'NDVI', name: 'Normalized Difference Vegetation Index', category: 'Vegetation', unit: 'Index [-1, 1]' },
      { id: 'NDBI', name: 'Normalized Difference Built-up Index', category: 'Built Environment', unit: 'Index [-1, 1]' },
      { id: 'MNDWI', name: 'Modified Normalized Difference Water Index', category: 'Hydrology', unit: 'Index [-1, 1]' },
      { id: 'albedo', name: 'Surface Shortwave Albedo (Solar Reflectance)', category: 'Radiative', unit: 'Fraction [0, 1]' },
      { id: 'wc_tree', name: 'WorldCover Tree Canopy Fraction', category: 'Vegetation', unit: 'Fraction [0, 1]' },
      { id: 'impervious_frac', name: 'Impervious Surface Fraction', category: 'Built Environment', unit: 'Fraction [0, 1]' },
      { id: 'bldg_frac', name: 'Building Footprint Density', category: 'Morphology', unit: 'Fraction [0, 1]' },
      { id: 'wind_speed', name: '10m Surface Wind Speed', category: 'Meteorology', unit: 'm/s' },
      { id: 'rh', name: 'Relative Humidity', category: 'Meteorology', unit: '%' },
      { id: 'era5_ssrd_wm2', name: 'Downward Solar Radiation', category: 'Radiative', unit: 'W/m²' },
      { id: 'era5_strd_wm2', name: 'Downward Longwave Thermal Radiation', category: 'Radiative', unit: 'W/m²' },
      { id: 'canyon_hw', name: 'Street Canyon Height-to-Width Ratio', category: 'Morphology', unit: 'Ratio' }
    ];
    res.json({ success: true, features });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};
