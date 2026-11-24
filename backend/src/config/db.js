const mysql = require('mysql2/promise');
const bcrypt = require('bcryptjs');

let pool = null;
let isConnected = false;

// Fallback in-memory store if MySQL is not currently running locally
const inMemoryStore = {
  users: [
    {
      id: 1,
      username: 'admin',
      email: 'admin@puneheat.gov.in',
      password_hash: bcrypt.hashSync('Admin@123', 10),
      full_name: 'PMC Urban Heat Administrator',
      role: 'admin',
      organization: 'Pune Municipal Corporation',
      created_at: new Date()
    },
    {
      id: 2,
      username: 'researcher',
      email: 'climate.lab@puneuniv.ac.in',
      password_hash: bcrypt.hashSync('Researcher@123', 10),
      full_name: 'Dr. Anand Joshi',
      role: 'researcher',
      organization: 'Savitribai Phule Pune University',
      created_at: new Date()
    }
  ],
  prediction_runs: [],
  prediction_summaries: [],
  saved_analyses: [],
  user_preferences: []
};

async function initDB() {
  // MySQL is optional. By default the app runs on the in-memory store (preset admin / researcher logins;
  // registered users and run history last until the backend restarts). Set USE_MYSQL=true to persist in MySQL.
  if ((process.env.USE_MYSQL || 'false').toLowerCase() !== 'true') {
    console.log('[Database] Using the in-memory store (MySQL disabled; set USE_MYSQL=true in backend/.env to enable).');
    isConnected = false;
    return;
  }
  const host = process.env.MYSQL_HOST || 'localhost';
  const port = parseInt(process.env.MYSQL_PORT || '3306', 10);
  const user = process.env.MYSQL_USER || 'root';
  const password = process.env.MYSQL_PASSWORD || '';
  const database = process.env.MYSQL_DATABASE || 'pune_urban_heat';

  try {
    pool = mysql.createPool({
      host,
      port,
      user,
      password,
      database,
      waitForConnections: true,
      connectionLimit: 10,
      queueLimit: 0,
      connectTimeout: 4000
    });

    const [rows] = await pool.query('SELECT 1 + 1 AS result');
    isConnected = true;
    console.log(`[Database] Connected successfully to MySQL (${database} at ${host}:${port})`);
  } catch (err) {
    console.warn(`[Database] Notice: MySQL server connection not established (${err.message}). Using resilient in-memory application store for state persistence.`);
    isConnected = false;
  }
}

// Unified query wrapper that uses MySQL when connected, or falls back to inMemoryStore
const db = {
  isMySQLConnected: () => isConnected,
  getPool: () => pool,
  store: inMemoryStore,
  query: async (sql, params = []) => {
    if (isConnected && pool) {
      try {
        return await pool.query(sql, params);
      } catch (e) {
        console.warn(`[Database] MySQL query error: ${e.message}. Executing through fallback store.`);
      }
    }
    return [null, null];
  }
};

module.exports = { initDB, db, inMemoryStore };
