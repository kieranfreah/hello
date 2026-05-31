require('dotenv').config();
const express = require('express');
const axios = require('axios');
const session = require('express-session');
const { randomUUID } = require('crypto');

const app = express();
const PORT = process.env.PORT || 3000;
const CLIENT_ID = process.env.LINKEDIN_CLIENT_ID || '';
const CLIENT_SECRET = process.env.LINKEDIN_CLIENT_SECRET || '';
const REDIRECT_URI = process.env.REDIRECT_URI || `http://localhost:${PORT}/auth/callback`;

app.use(express.json());
app.use(session({
  secret: process.env.SESSION_SECRET || 'dev-secret-change-in-production',
  resave: false,
  saveUninitialized: false,
  cookie: { maxAge: 8 * 60 * 60 * 1000 }
}));
app.use(express.static(__dirname));

// ─── Config status ────────────────────────────────────────────────────────────
app.get('/config/status', (req, res) => {
  res.json({
    configured: !!(CLIENT_ID && CLIENT_SECRET),
    authenticated: !!req.session.token
  });
});

// ─── OAuth Step 1: redirect to LinkedIn ──────────────────────────────────────
app.get('/auth/linkedin', (req, res) => {
  if (!CLIENT_ID) return res.redirect('/?error=config');
  const state = randomUUID();
  req.session.oauthState = state;

  const url = new URL('https://www.linkedin.com/oauth/v2/authorization');
  url.searchParams.set('response_type', 'code');
  url.searchParams.set('client_id', CLIENT_ID);
  url.searchParams.set('redirect_uri', REDIRECT_URI);
  // r_organization_social gives read access; rw_organization_admin gives search access
  url.searchParams.set('scope', 'r_organization_social rw_organization_admin');
  url.searchParams.set('state', state);
  res.redirect(url.toString());
});

// ─── OAuth Step 2: handle callback ───────────────────────────────────────────
app.get('/auth/callback', async (req, res) => {
  const { code, state, error } = req.query;
  if (error) return res.redirect(`/?error=${encodeURIComponent(error)}`);
  if (state !== req.session.oauthState) return res.redirect('/?error=state_mismatch');

  try {
    const { data } = await axios.post(
      'https://www.linkedin.com/oauth/v2/accessToken',
      new URLSearchParams({
        grant_type: 'authorization_code',
        code,
        redirect_uri: REDIRECT_URI,
        client_id: CLIENT_ID,
        client_secret: CLIENT_SECRET,
      }).toString(),
      { headers: { 'Content-Type': 'application/x-www-form-urlencoded' } }
    );
    req.session.token = data.access_token;
    delete req.session.oauthState;
    res.redirect('/');
  } catch (err) {
    const msg = err.response?.data?.error_description || err.message;
    res.redirect(`/?error=${encodeURIComponent(msg)}`);
  }
});

// ─── Logout ───────────────────────────────────────────────────────────────────
app.get('/auth/logout', (req, res) => {
  req.session.destroy(() => res.redirect('/'));
});

// ─── Company search (proxied to LinkedIn API) ────────────────────────────────
app.get('/api/search', async (req, res) => {
  if (!req.session.token) return res.status(401).json({ error: 'Non authentifié' });

  const { keywords, sizes, start = 0 } = req.query;

  // Build LinkedIn query filters
  const filters = [];
  if (keywords?.trim()) {
    // Encode special chars; LinkedIn expects the keyword unquoted in this context
    filters.push(`keywords:${keywords.trim().replace(/[(),:]/g, ' ')}`);
  }
  if (sizes) {
    const rangeUrns = sizes.split(',')
      .filter(Boolean)
      .map(s => `urn:li:staffCountRange:${s}`)
      .join(',');
    if (rangeUrns) filters.push(`staffCountRanges:List(${rangeUrns})`);
  }

  const params = { q: 'companiesV2', start: parseInt(start, 10), count: 10 };
  if (filters.length > 0) params.query = `(${filters.join(',')})`;

  try {
    const { data } = await axios.get('https://api.linkedin.com/v2/organizationSearch', {
      params,
      headers: {
        Authorization: `Bearer ${req.session.token}`,
        'X-Restli-Protocol-Version': '2.0.0',
      },
    });
    res.json(data);
  } catch (err) {
    const status = err.response?.status || 500;
    const message = err.response?.data?.message || err.response?.data?.serviceErrorCode
      ? `LinkedIn API erreur ${err.response.data.serviceErrorCode}: ${err.response.data.message}`
      : err.message;
    res.status(status).json({ error: message, status });
  }
});

// ─── Fetch a single company's details ────────────────────────────────────────
app.get('/api/company/:id', async (req, res) => {
  if (!req.session.token) return res.status(401).json({ error: 'Non authentifié' });

  try {
    const { data } = await axios.get(
      `https://api.linkedin.com/v2/organizations/${req.params.id}`,
      {
        params: {
          projection: '(id,localizedName,localizedDescription,staffCount,industries,locations,logoV2)',
        },
        headers: {
          Authorization: `Bearer ${req.session.token}`,
          'X-Restli-Protocol-Version': '2.0.0',
        },
      }
    );
    res.json(data);
  } catch (err) {
    res.status(err.response?.status || 500).json({ error: err.message });
  }
});

app.listen(PORT, () => {
  console.log(`\nServeur démarré → http://localhost:${PORT}\n`);
  if (!CLIENT_ID || !CLIENT_SECRET) {
    console.log('⚠️  Variables d\'environnement manquantes. Créez un fichier .env :');
    console.log('   LINKEDIN_CLIENT_ID=your_client_id');
    console.log('   LINKEDIN_CLIENT_SECRET=your_client_secret\n');
  }
});
