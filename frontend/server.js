/**
 * frontend/server.js
 * FraudSentinel — Node.js Express server
 *
 * Serves the dashboard HTML with the backend URL injected at runtime.
 * Cloud Run sets PORT automatically.
 *
 * Environment variables:
 *   PORT              — set by Cloud Run automatically
 *   BACKEND_URL       — URL of the Python backend Cloud Run service
 */

const express = require('express');
const path    = require('path');
const fs      = require('fs');

const app  = express();
const PORT = process.env.PORT || 3000;

// Backend URL — injected by Cloud Run env var
// Falls back to localhost for local dev
const BACKEND_URL = (process.env.BACKEND_URL || 'http://localhost:8080').replace(/\/$/, '');

console.log(`[FraudSentinel Frontend] Backend URL: ${BACKEND_URL}`);
console.log(`[FraudSentinel Frontend] Serving on port: ${PORT}`);

// ── Health check endpoint (Cloud Run startup probe) ─────────────────────────
app.get('/health', (req, res) => {
  res.json({ status: 'ok', backend: BACKEND_URL });
});

// ── Serve dashboard with BACKEND_URL injected into HTML ────────────────────
app.get('/', (req, res) => {
  try {
    let html = fs.readFileSync(path.join(__dirname, 'public', 'index.html'), 'utf8');
    // Replace the hardcoded localhost with real backend URL
    html = html.replace(
      "const API = 'http://localhost:8080'",
      `const API = '${BACKEND_URL}'`
    );
    res.setHeader('Content-Type', 'text/html');
    res.send(html);
  } catch (err) {
    res.status(500).send('Error loading dashboard: ' + err.message);
  }
});

// ── Serve static assets (if any) ───────────────────────────────────────────
app.use(express.static(path.join(__dirname, 'public')));

// ── Start ───────────────────────────────────────────────────────────────────
app.listen(PORT, '0.0.0.0', () => {
  console.log(`✓ FraudSentinel Dashboard running at http://0.0.0.0:${PORT}`);
  console.log(`✓ Proxying API calls to: ${BACKEND_URL}`);
});
