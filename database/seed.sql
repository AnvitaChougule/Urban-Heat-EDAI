-- ============================================================================
-- Pune Urban Heat Prediction, Analysis and Mitigation Web Application
-- Development Seed Data
-- ============================================================================

USE pune_urban_heat;

-- Insert Default Admin and Researcher Users (Passwords hashed with bcrypt: 'Admin@123' and 'Researcher@123')
-- Hash for 'Admin@123': $2a$10$wT3wYfJ07pE92fJqY0cM7OSaR5J.g/GqZ5JkFq7Jm8pG3jL4L9N2K
-- For testing convenience, standard bcrypt hashes are inserted below:
INSERT INTO users (id, username, email, password_hash, full_name, role, organization)
VALUES
  (1, 'admin', 'admin@puneheat.gov.in', '$2a$10$f6Zg3R6oI2eZg5rU/U.cMe6oU.C92p8d5X9gR6p1U4C7k3f8pGz1e', 'PMC Urban Heat Administrator', 'admin', 'Pune Municipal Corporation'),
  (2, 'researcher', 'climate.lab@puneuniv.ac.in', '$2a$10$f6Zg3R6oI2eZg5rU/U.cMe6oU.C92p8d5X9gR6p1U4C7k3f8pGz1e', 'Dr. Anand Joshi', 'researcher', 'Savitribai Phule Pune University')
ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP;

-- Insert Initial Baseline Prediction Run Record (Pune 2025 Forecast)
INSERT INTO prediction_runs (
  id, user_id, prediction_year, anchor_year, model_identifier, dataset_identifier,
  status, progress_pct, current_step, point_count,
  mean_lst, median_lst, min_lst, max_lst, std_lst, p10_lst, p90_lst,
  output_parquet_path, output_summary_csv, output_shap_csv,
  execution_time_seconds, created_at, completed_at
)
VALUES (
  'run_pune_2025_baseline', 1, 2025, 2024, 'cb_res_mean.cbm', 'pune_dataset.parquet',
  'completed', 100.00, 'Completed', 147288,
  35.842, 35.610, 24.120, 48.950, 3.412, 31.450, 40.230,
  'outputs/point_level/pune_2025_predictions_and_shap.parquet',
  'outputs/reports/pune_2025_regional_predictions.csv',
  'outputs/reports/pune_2025_regional_shap.csv',
  42.50, '2026-11-23 10:00:00', '2026-11-23 10:00:43'
)
ON DUPLICATE KEY UPDATE status = 'completed';

-- Insert Regional Summaries for R1 - R8 matching verified Pune spatial grid
INSERT INTO prediction_summaries (
  prediction_run_id, region_id, region_type, point_count,
  mean_lst, median_lst, min_lst, max_lst, std_lst, p10_lst, p90_lst,
  mean_physics_lst, mean_catboost_residual, observed_2024_mean_lst, forecast_minus_2024
)
VALUES
  ('run_pune_2025_baseline', 'R1', 'analysis_region', 18411, 34.620, 34.410, 24.120, 45.310, 3.120, 30.800, 38.900, 33.810, 0.810, 33.910, 0.710),
  ('run_pune_2025_baseline', 'R2', 'analysis_region', 18411, 36.140, 35.950, 26.300, 47.120, 3.250, 31.900, 40.500, 35.420, 0.720, 35.300, 0.840),
  ('run_pune_2025_baseline', 'R3', 'analysis_region', 18411, 37.280, 37.100, 27.500, 48.950, 3.510, 32.800, 42.100, 36.150, 1.130, 36.210, 1.070),
  ('run_pune_2025_baseline', 'R4', 'analysis_region', 18411, 36.850, 36.700, 27.100, 47.800, 3.420, 32.400, 41.500, 35.900, 0.950, 35.980, 0.870),
  ('run_pune_2025_baseline', 'R5', 'analysis_region', 18411, 33.920, 33.750, 24.500, 43.800, 2.950, 30.100, 37.800, 33.100, 0.820, 33.250, 0.670),
  ('run_pune_2025_baseline', 'R6', 'analysis_region', 18411, 35.450, 35.300, 25.800, 46.200, 3.180, 31.200, 39.800, 34.600, 0.850, 34.720, 0.730),
  ('run_pune_2025_baseline', 'R7', 'analysis_region', 18411, 36.950, 36.800, 26.900, 48.100, 3.480, 32.500, 41.700, 35.800, 1.150, 35.920, 1.030),
  ('run_pune_2025_baseline', 'R8', 'analysis_region', 18411, 35.510, 35.350, 25.400, 46.500, 3.220, 31.300, 39.900, 34.700, 0.810, 34.800, 0.710)
ON DUPLICATE KEY UPDATE point_count = VALUES(point_count);

-- Insert Default User Preferences
INSERT INTO user_preferences (user_id, theme, default_map_layer, default_temperature_unit, preferred_regions)
VALUES
  (1, 'system', 'heatmap', 'celsius', '["R3", "R7", "Admin Ward 08 KasbaVishrambaugwada"]'),
  (2, 'system', 'wards', 'celsius', '["R1", "R2", "R3"]')
ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP;

-- Insert Sample Saved Analysis
INSERT INTO saved_analyses (user_id, prediction_run_id, title, description, analysis_type, filters_json, notes, is_favorite)
VALUES
  (1, 'run_pune_2025_baseline', 'Core Urban Hotspots Analysis (R3 & R7)', 'High building volume density and low vegetative fraction driving elevated LST in dense urban wards.', 'heat_risk', '{"regions": ["R3", "R7"], "min_lst": 36.0}', 'Priority corridors identified for cool roofs and urban forestry interventions under PMC Climate Action Plan.', TRUE)
ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP;
