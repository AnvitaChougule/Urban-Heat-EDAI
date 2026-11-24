const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');
const { db, inMemoryStore } = require('../config/db');
const { JWT_SECRET } = require('../middleware/auth');

exports.register = async (req, res) => {
  try {
    const { username, email, password, full_name, organization, role } = req.body;

    if (!username || !email || !password || !full_name) {
      return res.status(400).json({ success: false, message: 'Please provide username, email, password, and full name' });
    }

    if (password.length < 6) {
      return res.status(400).json({ success: false, message: 'Password must be at least 6 characters long' });
    }

    // Check MySQL or in-memory store
    if (db.isMySQLConnected()) {
      const [existing] = await db.query('SELECT id FROM users WHERE email = ? OR username = ?', [email, username]);
      if (existing && existing.length > 0) {
        return res.status(400).json({ success: false, message: 'User with this email or username already exists' });
      }

      const passwordHash = await bcrypt.hash(password, 10);
      const [result] = await db.query(
        'INSERT INTO users (username, email, password_hash, full_name, organization, role) VALUES (?, ?, ?, ?, ?, ?)',
        [username, email, passwordHash, full_name, organization || 'Pune Urban Planning', role || 'researcher']
      );

      const user = { id: result.insertId, username, email, full_name, role: role || 'researcher' };
      const token = jwt.sign(user, JWT_SECRET, { expiresIn: '7d' });
      return res.status(201).json({ success: true, token, user });
    } else {
      // In-memory fallback
      const found = inMemoryStore.users.find(u => u.email === email || u.username === username);
      if (found) {
        return res.status(400).json({ success: false, message: 'User with this email or username already exists' });
      }

      const passwordHash = await bcrypt.hash(password, 10);
      const newUser = {
        id: inMemoryStore.users.length + 1,
        username,
        email,
        password_hash: passwordHash,
        full_name,
        organization: organization || 'Pune Urban Planning',
        role: role || 'researcher',
        created_at: new Date()
      };
      inMemoryStore.users.push(newUser);

      const user = { id: newUser.id, username, email, full_name, role: newUser.role };
      const token = jwt.sign(user, JWT_SECRET, { expiresIn: '7d' });
      return res.status(201).json({ success: true, token, user });
    }
  } catch (err) {
    console.error('Register error:', err);
    res.status(500).json({ success: false, message: 'Server error during registration' });
  }
};

exports.login = async (req, res) => {
  try {
    const { emailOrUsername, password } = req.body;
    if (!emailOrUsername || !password) {
      return res.status(400).json({ success: false, message: 'Please provide email/username and password' });
    }

    let userRecord = null;
    if (db.isMySQLConnected()) {
      const [rows] = await db.query(
        'SELECT * FROM users WHERE email = ? OR username = ?',
        [emailOrUsername, emailOrUsername]
      );
      if (rows && rows.length > 0) userRecord = rows[0];
    } else {
      userRecord = inMemoryStore.users.find(
        u => u.email === emailOrUsername || u.username === emailOrUsername
      );
    }

    if (!userRecord) {
      return res.status(401).json({ success: false, message: 'Invalid credentials' });
    }

    const isMatch = await bcrypt.compare(password, userRecord.password_hash);
    if (!isMatch) {
      return res.status(401).json({ success: false, message: 'Invalid credentials' });
    }

    const user = {
      id: userRecord.id,
      username: userRecord.username,
      email: userRecord.email,
      full_name: userRecord.full_name,
      role: userRecord.role,
      organization: userRecord.organization
    };

    const token = jwt.sign(user, JWT_SECRET, { expiresIn: '7d' });
    res.json({ success: true, token, user });
  } catch (err) {
    console.error('Login error:', err);
    res.status(500).json({ success: false, message: 'Server error during login' });
  }
};

exports.getMe = async (req, res) => {
  try {
    res.json({ success: true, user: req.user });
  } catch (err) {
    res.status(500).json({ success: false, message: err.message });
  }
};
