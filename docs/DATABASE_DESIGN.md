# Database Architecture & Schema Design

**Database**: MySQL 8.0+  
**Database Name**: `pune_urban_heat`  
**Charset / Collation**: `utf8mb4` / `utf8mb4_unicode_ci`  

---

> **MySQL is optional.** By default the backend uses its in-memory store (`USE_MYSQL` unset or `false`): the preset
> `admin` / `researcher` logins work, and registered users and prediction-run history last until the backend
> restarts. Everything else in the app (data, models, maps, simulator) is file-based and does not use the database.
> To persist users and runs, follow the steps below and set `USE_MYSQL=true` in `backend/.env`.

## 1. Architectural Strategy

The database architecture is designed with strict separation of relational metadata from high-volume geospatial analytics:
- **Relational Storage in MySQL**: Users, authentication credentials, prediction run audit trails, regional and ward summary aggregations, user preferences, and saved custom analyses.
- **Columnar Storage in Parquet**: The 3.58M row historical dataset (`pune_dataset.parquet`) and high-density point predictions remain in optimized Parquet files with fast zero-copy memory mapping and spatial indexing in the Python ML microservice.
- **Resilient Fallback Mode**: If MySQL is not running or credentials are not yet configured in local development, the Node.js backend seamlessly persists session data, prediction runs, and users in an active in-memory store so the application remains 100% operational.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ prediction_runs : initiates
    users ||--o{ saved_analyses : creates
    users ||--|| user_preferences : configures
    prediction_runs ||--o{ prediction_summaries : aggregates
    prediction_runs ||--o{ saved_analyses : references

    users {
        int id PK
        string username UK
        string email UK
        string password_hash
        string full_name
        enum role
        string organization
        timestamp created_at
        timestamp updated_at
    }

    prediction_runs {
        string id PK
        int user_id FK
        int prediction_year
        int anchor_year
        string model_identifier
        string dataset_identifier
        enum status
        decimal progress_pct
        string current_step
        int point_count
        decimal mean_lst
        decimal median_lst
        decimal min_lst
        decimal max_lst
        decimal std_lst
        decimal p10_lst
        decimal p90_lst
        string output_parquet_path
        string output_summary_csv
        string output_shap_csv
        decimal execution_time_seconds
        text error_details
        timestamp created_at
        timestamp completed_at
    }

    prediction_summaries {
        int id PK
        string prediction_run_id FK
        string region_id
        enum region_type
        int point_count
        decimal mean_lst
        decimal median_lst
        decimal min_lst
        decimal max_lst
        decimal std_lst
        decimal p10_lst
        decimal p90_lst
        decimal mean_physics_lst
        decimal mean_catboost_residual
        decimal observed_2024_mean_lst
        decimal forecast_minus_2024
        timestamp created_at
    }

    saved_analyses {
        int id PK
        int user_id FK
        string prediction_run_id FK
        string title
        text description
        enum analysis_type
        json filters_json
        json charts_config_json
        text notes
        boolean is_favorite
        timestamp created_at
        timestamp updated_at
    }

    user_preferences {
        int id PK
        int user_id FK
        enum theme
        string default_map_layer
        enum default_temperature_unit
        json preferred_regions
        boolean notification_enabled
        timestamp created_at
        timestamp updated_at
    }
```

---

## 3. Data Dictionary

### Table: `users`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INT` | PK, AUTO_INCREMENT | Unique user identifier |
| `username` | `VARCHAR(64)` | NOT NULL, UNIQUE | User handle |
| `email` | `VARCHAR(128)` | NOT NULL, UNIQUE | User email address |
| `password_hash` | `VARCHAR(255)` | NOT NULL | Salted bcrypt hash |
| `full_name` | `VARCHAR(128)` | NOT NULL | Full name |
| `role` | `ENUM` | NOT NULL, DEFAULT 'researcher' | Roles: `'admin'`, `'researcher'`, `'planner'`, `'viewer'` |
| `organization` | `VARCHAR(128)` | NULL | Associated municipal department or institution |
| `created_at` | `TIMESTAMP` | DEFAULT CURRENT_TIMESTAMP | Registration timestamp |
| `updated_at` | `TIMESTAMP` | ON UPDATE CURRENT_TIMESTAMP | Modification timestamp |

### Table: `prediction_runs`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `VARCHAR(64)` | PK | Formatted execution ID (e.g. `run_2025_9b7a4d1f`) |
| `user_id` | `INT` | FK -> `users.id`, NULL | User who initiated run |
| `prediction_year` | `INT` | NOT NULL | Target prediction horizon (e.g. 2025) |
| `anchor_year` | `INT` | NOT NULL, DEFAULT 2024 | Base anchor year for dynamic OLS trends |
| `model_identifier` | `VARCHAR(128)` | NOT NULL | Model filename (`cb_res_mean.cbm`) |
| `dataset_identifier` | `VARCHAR(128)` | NOT NULL | Dataset filename (`pune_dataset.parquet`) |
| `status` | `ENUM` | NOT NULL | `'pending'`, `'processing'`, `'completed'`, `'failed'` |
| `progress_pct` | `DECIMAL(5, 2)` | NOT NULL, DEFAULT 0.00 | Real-time progress (0% - 100%) |
| `current_step` | `VARCHAR(128)` | NULL | Active execution stage description |
| `point_count` | `INT` | DEFAULT 0 | Valid points analyzed |
| `mean_lst` | `DECIMAL(6, 3)` | NULL | City-wide mean predicted LST (°C) |
| `std_lst` | `DECIMAL(6, 3)` | NULL | Standard deviation (°C) |
| `output_parquet_path` | `VARCHAR(512)` | NULL | File path to point-level predictions |
| `created_at` | `TIMESTAMP` | DEFAULT CURRENT_TIMESTAMP | Job creation timestamp |
| `completed_at` | `TIMESTAMP` | NULL | Job completion timestamp |

### Table: `prediction_summaries`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INT` | PK, AUTO_INCREMENT | Summary row ID |
| `prediction_run_id` | `VARCHAR(64)` | FK -> `prediction_runs.id` | Associated prediction run |
| `region_id` | `VARCHAR(32)` | NOT NULL | Region code (`'R1'` - `'R8'`) or ward name |
| `region_type` | `ENUM` | NOT NULL | `'analysis_region'` or `'admin_ward'` |
| `point_count` | `INT` | NOT NULL | Points inside region |
| `mean_lst` | `DECIMAL(6, 3)` | NOT NULL | Mean predicted LST (°C) |
| `median_lst` | `DECIMAL(6, 3)` | NOT NULL | Median predicted LST (°C) |
| `std_lst` | `DECIMAL(6, 3)` | NOT NULL | Standard deviation (°C) |
| `mean_physics_lst` | `DECIMAL(6, 3)` | NULL | First-principles energy balance baseline |
| `mean_catboost_residual` | `DECIMAL(6, 3)` | NULL | CatBoost empirical residual |
| `forecast_minus_2024` | `DECIMAL(6, 3)` | NULL | Thermal anomaly relative to 2024 baseline |
