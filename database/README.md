# Pune Urban Heat Web Application - MySQL Database Guide

This guide documents the database architecture, schema setup, seed data execution, and configuration instructions for the Pune Urban Heat Web Application.

---

> **MySQL is optional.** By default the backend uses its in-memory store (`USE_MYSQL` unset or `false`): the preset
> `admin` / `researcher` logins work, and registered users and prediction-run history last until the backend
> restarts. Everything else in the app (data, models, maps, simulator) is file-based and does not use the database.
> To persist users and runs, follow the steps below and set `USE_MYSQL=true` in `backend/.env`.

## 1. Database Architecture & Design Rationale

The database architecture is designed with strict separation of concerns:
- **Relational Metadata in MySQL**: Users, authentication, prediction run tracking, regional/ward summary statistics, saved user analyses, and user preferences.
- **High-Volume Geospatial Data in Parquet/GeoJSON**: The 3.58M row historical dataset and high-density point predictions remain in optimized Parquet files with fast columnar reading, spatial filtering, and caching in the Python ML service.
- **Why?**: Storing 3.58M rows $\times$ 91 columns in MySQL would degrade database query performance and require massive relational indexing without any transactional benefit. Parquet provides instant vectorized reading in milliseconds.

---

## 2. Table Descriptions

| Table Name | Primary Key | Description |
|---|---|---|
| `users` | `id` (INT Auto-Increment) | Authentication, JWT user credentials, hashed passwords (`bcrypt`), and system roles (`admin`, `researcher`, `planner`, `viewer`). |
| `prediction_runs` | `id` (VARCHAR UUID) | Tracks prediction batch executions, target year (2025), anchor year (2024), model version, execution status (`pending`, `processing`, `completed`, `failed`), progress percentage, and file paths to point outputs. |
| `prediction_summaries` | `id` (INT Auto-Increment) | Regional statistics ($R_1 \dots R_8$) and administrative ward summaries: mean LST, median, standard deviation, $P_{10}$, $P_{90}$, physics baseline, and residual values. |
| `saved_analyses` | `id` (INT Auto-Increment) | User-saved custom analysis views, filters, and planning notes with JSON configuration storage. |
| `user_preferences` | `id` (INT Auto-Increment) | Per-user customization: map layer preferences, temperature units, theme, and saved regions. |

---

## 3. Manual Database Setup Instructions

You can set up the complete database manually in MySQL 8.0+ by following these steps:

### Step 1: Connect to MySQL Server
Open PowerShell or Command Prompt:
```bash
mysql -u root -p
```
*(Enter your MySQL root password when prompted)*

### Step 2: Execute Schema Script
Run the `schema.sql` file:
```sql
SOURCE D:/edai/database/schema.sql;
```
Or execute via command line directly:
```bash
mysql -u root -p < D:/edai/database/schema.sql
```

### Step 3: Execute Seed Data Script (Optional for Development)
```sql
SOURCE D:/edai/database/seed.sql;
```
Or execute via command line:
```bash
mysql -u root -p < D:/edai/database/seed.sql
```

### Step 4: Verify Database and Tables
```sql
USE pune_urban_heat;
SHOW TABLES;
SELECT id, username, email, role FROM users;
SELECT id, prediction_year, status, point_count, mean_lst FROM prediction_runs;
SELECT region_id, mean_lst, mean_physics_lst, mean_catboost_residual FROM prediction_summaries;
```

---

## 4. Environment Configuration

Set `USE_MYSQL=true` in `backend/.env` (without it the backend never connects to MySQL).


Configure your credentials in `backend/.env`:
```env
PORT=5000
NODE_ENV=development

MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_password_here
MYSQL_DATABASE=pune_urban_heat

JWT_SECRET=super_secret_jwt_key_pune_urban_heat_2025_mitigation
JWT_EXPIRES_IN=7d

ML_SERVICE_URL=http://localhost:8000
```
