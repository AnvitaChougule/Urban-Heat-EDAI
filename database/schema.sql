-- ============================================================================
-- Pune Urban Heat Prediction, Analysis and Mitigation Web Application
-- Database Schema (MySQL 8.0+)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS pune_urban_heat
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE pune_urban_heat;

-- 1. Users Table
CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(64) NOT NULL UNIQUE,
  email VARCHAR(128) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  full_name VARCHAR(128) NOT NULL,
  role ENUM('admin', 'researcher', 'planner', 'viewer') NOT NULL DEFAULT 'researcher',
  organization VARCHAR(128) DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_users_email (email),
  INDEX idx_users_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Prediction Runs Table
CREATE TABLE IF NOT EXISTS prediction_runs (
  id VARCHAR(64) PRIMARY KEY, -- UUID or formatted string like run_2025_...
  user_id INT DEFAULT NULL,
  prediction_year INT NOT NULL,
  anchor_year INT NOT NULL DEFAULT 2024,
  model_identifier VARCHAR(128) NOT NULL DEFAULT 'cb_res_mean.cbm',
  dataset_identifier VARCHAR(128) NOT NULL DEFAULT 'pune_dataset.parquet',
  status ENUM('pending', 'processing', 'completed', 'failed') NOT NULL DEFAULT 'pending',
  progress_pct DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
  current_step VARCHAR(128) DEFAULT NULL,
  point_count INT DEFAULT 0,
  mean_lst DECIMAL(6, 3) DEFAULT NULL,
  median_lst DECIMAL(6, 3) DEFAULT NULL,
  min_lst DECIMAL(6, 3) DEFAULT NULL,
  max_lst DECIMAL(6, 3) DEFAULT NULL,
  std_lst DECIMAL(6, 3) DEFAULT NULL,
  p10_lst DECIMAL(6, 3) DEFAULT NULL,
  p90_lst DECIMAL(6, 3) DEFAULT NULL,
  output_parquet_path VARCHAR(512) DEFAULT NULL,
  output_summary_csv VARCHAR(512) DEFAULT NULL,
  output_shap_csv VARCHAR(512) DEFAULT NULL,
  execution_time_seconds DECIMAL(8, 2) DEFAULT NULL,
  error_details TEXT DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  completed_at TIMESTAMP NULL DEFAULT NULL,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_pred_runs_status (status),
  INDEX idx_pred_runs_year (prediction_year),
  INDEX idx_pred_runs_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Prediction Summaries Table (Regional / Ward-level aggregations)
CREATE TABLE IF NOT EXISTS prediction_summaries (
  id INT AUTO_INCREMENT PRIMARY KEY,
  prediction_run_id VARCHAR(64) NOT NULL,
  region_id VARCHAR(32) NOT NULL, -- e.g., 'R1', 'Admin Ward 01 Aundh'
  region_type ENUM('analysis_region', 'admin_ward') NOT NULL DEFAULT 'analysis_region',
  point_count INT NOT NULL DEFAULT 0,
  mean_lst DECIMAL(6, 3) NOT NULL,
  median_lst DECIMAL(6, 3) NOT NULL,
  min_lst DECIMAL(6, 3) DEFAULT NULL,
  max_lst DECIMAL(6, 3) DEFAULT NULL,
  std_lst DECIMAL(6, 3) NOT NULL,
  p10_lst DECIMAL(6, 3) DEFAULT NULL,
  p90_lst DECIMAL(6, 3) DEFAULT NULL,
  mean_physics_lst DECIMAL(6, 3) DEFAULT NULL,
  mean_catboost_residual DECIMAL(6, 3) DEFAULT NULL,
  observed_2024_mean_lst DECIMAL(6, 3) DEFAULT NULL,
  forecast_minus_2024 DECIMAL(6, 3) DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (prediction_run_id) REFERENCES prediction_runs(id) ON DELETE CASCADE,
  INDEX idx_summary_run (prediction_run_id),
  INDEX idx_summary_region (region_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Saved Analyses Table
CREATE TABLE IF NOT EXISTS saved_analyses (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  prediction_run_id VARCHAR(64) DEFAULT NULL,
  title VARCHAR(128) NOT NULL,
  description TEXT DEFAULT NULL,
  analysis_type ENUM('heat_risk', 'regional_comparison', 'shap_explainability', 'environmental_correlation', 'mitigation_plan') NOT NULL,
  filters_json JSON DEFAULT NULL,
  charts_config_json JSON DEFAULT NULL,
  notes TEXT DEFAULT NULL,
  is_favorite BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (prediction_run_id) REFERENCES prediction_runs(id) ON DELETE SET NULL,
  INDEX idx_analyses_user (user_id),
  INDEX idx_analyses_type (analysis_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. User Preferences Table
CREATE TABLE IF NOT EXISTS user_preferences (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  theme ENUM('light', 'dark', 'system') NOT NULL DEFAULT 'system',
  default_map_layer VARCHAR(64) NOT NULL DEFAULT 'heatmap',
  default_temperature_unit ENUM('celsius', 'fahrenheit', 'kelvin') NOT NULL DEFAULT 'celsius',
  preferred_regions JSON DEFAULT NULL,
  notification_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
