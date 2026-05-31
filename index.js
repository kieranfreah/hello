/* LinkedIn Company Search — frontend logic */

// ── State ──────────────────────────────────────────────────────────────────
let currentStart = 0;
let currentTotal = 0;
let currentQuery = {};
const PAGE_SIZE = 10;

// ── DOM refs ───────────────────────────────────────────────────────────────
const $ = id => document.getElementById(id);

const screens = {
  login: $('screen-login'),
  app:   $('screen-app'),
};
const states = {
  idle:    $('state-idle'),
  loading: $('state-loading'),
  error:   $('state-error'),
  empty:   $('state-empty'),
};

// ── Boot ───────────────────────────────────────────────────────────────────
(async function init() {
  const params = new URLSearchParams(location.search);
  const errorParam = params.get('error');
  if (errorParam) {
    history.replaceState({}, '', '/');
  }

  try {
    const status = await fetch('/config/status').then(r => r.json());
    if (!status.authenticated) {
      showScreen('login');
      renderAuthBar(false);
      if (!status.configured) {
        $('config-notice').classList.remove('hidden');
      }
      if (errorParam) {
        $('error-notice').classList.remove('hidden');
        $('error-notice-text').textContent = decodeURIComponent(errorParam);
      }
    } else {
      showScreen('app');
      renderAuthBar(true);
    }
  } catch {
    showScreen('login');
    $('config-notice').classList.remove('hidden');
  }
})();

// ── Screens ────────────────────────────────────────────────────────────────
function showScreen(name) {
  Object.values(screens).forEach(s => s.classList.add('hidden'));
  screens[name].classList.remove('hidden');
}

function showState(name) {
  Object.values(states).forEach(s => s.classList.add('hidden'));
  $('results-grid').classList.add('hidden');
  $('results-toolbar').classList.add('hidden');
  if (name) states[name].classList.remove('hidden');
}

// ── Auth bar ───────────────────────────────────────────────────────────────
function renderAuthBar(authenticated) {
  const bar = $('auth-bar');
  if (authenticated) {
    bar.innerHTML = `
      <span class="auth-user">Connecté</span>
      <a href="/auth/logout" class="btn btn-ghost btn-sm">Déconnexion</a>
    `;
  } else {
    bar.innerHTML = `<a href="/auth/linkedin" class="btn btn-primary btn-sm">
      <span class="li-icon">in</span> Se connecter
    </a>`;
  }
}

// ── Search form ────────────────────────────────────────────────────────────
$('search-form').addEventListener('submit', e => {
  e.preventDefault();
  currentStart = 0;
  doSearch();
});

$('btn-reset').addEventListener('click', () => {
  $('search-form').reset();
  showState('idle');
  $('results-toolbar').classList.add('hidden');
  currentStart = 0;
});

$('btn-prev').addEventListener('click', () => {
  if (currentStart >= PAGE_SIZE) {
    currentStart -= PAGE_SIZE;
    doSearch(true);
  }
});

$('btn-next').addEventListener('click', () => {
  if (currentStart + PAGE_SIZE < currentTotal) {
    currentStart += PAGE_SIZE;
    doSearch(true);
  }
});

// ── Search ─────────────────────────────────────────────────────────────────
async function doSearch(paginating = false) {
  // Gather filters
  const keywords = $('f-keywords').value.trim();
  const industry = $('f-industry').value.trim();
  const location = $('f-location').value.trim();

  // Combine text filters into one keywords string
  const allKeywords = [keywords, industry, location].filter(Boolean).join(' ');

  const checkedSizes = [...document.querySelectorAll('#f-sizes input:checked')]
    .map(cb => cb.value)
    .join(',');

  currentQuery = { keywords: allKeywords, sizes: checkedSizes };

  showState('loading');
  $('results-toolbar').classList.add('hidden');

  const params = new URLSearchParams({ start: currentStart });
  if (allKeywords) params.set('keywords', allKeywords);
  if (checkedSizes) params.set('sizes', checkedSizes);

  try {
    const res = await fetch(`/api/search?${params}`);
    const data = await res.json();

    if (!res.ok) {
      showError(data.error || 'Erreur inconnue', data.status);
      return;
    }

    const elements = data.elements || [];
    currentTotal = data.paging?.total ?? elements.length;

    if (elements.length === 0) {
      showState('empty');
      return;
    }

    renderResults(elements, currentTotal);
  } catch (err) {
    showError(err.message);
  }
}

function showError(message, status) {
  showState('error');
  $('state-error-text').textContent = message;
  const isAccessError = status === 403 || status === 401 ||
    message.toLowerCase().includes('permission') ||
    message.toLowerCase().includes('access');
  $('state-error-hint').classList.toggle('hidden', !isAccessError);
}

// ── Render results ─────────────────────────────────────────────────────────
function renderResults(elements, total) {
  const grid = $('results-grid');
  grid.innerHTML = '';

  elements.forEach(el => {
    const org = el.organizationSearch ?? el;
    const card = buildCard(org);
    grid.appendChild(card);
  });

  // Toolbar
  const page = Math.floor(currentStart / PAGE_SIZE) + 1;
  const totalPages = Math.ceil(total / PAGE_SIZE);

  $('results-title').textContent = 'Résultats';
  $('results-badge').textContent = `${total} entreprise${total > 1 ? 's' : ''}`;
  $('page-info').textContent = `Page ${page} / ${totalPages}`;
  $('btn-prev').disabled = currentStart === 0;
  $('btn-next').disabled = currentStart + PAGE_SIZE >= total;

  showState(null);
  grid.classList.remove('hidden');
  $('results-toolbar').classList.remove('hidden');
}

// ── Card builder ───────────────────────────────────────────────────────────
function buildCard(org) {
  const id = org.id ?? '';
  const name = org.localizedName ?? org.name ?? `Entreprise #${id}`;
  const desc = org.localizedDescription ?? org.description ?? '';
  const staffCount = org.staffCount;
  const logoUrl = extractLogo(org);

  const initials = name
    .split(/\s+/)
    .slice(0, 2)
    .map(w => w[0]?.toUpperCase() ?? '')
    .join('');

  const card = document.createElement('div');
  card.className = 'company-card';
  card.innerHTML = `
    <div class="card-header">
      <div class="card-logo">
        ${logoUrl
          ? `<img src="${esc(logoUrl)}" alt="${esc(name)}" loading="lazy">`
          : `<span>${esc(initials || '?')}</span>`
        }
      </div>
      <div>
        <div class="card-title">${esc(name)}</div>
        ${id ? `<div class="card-id">ID: ${esc(String(id))}</div>` : ''}
      </div>
    </div>
    <div class="card-meta">
      ${staffCount ? `<span class="tag tag-blue">👥 ${formatStaff(staffCount)}</span>` : ''}
    </div>
    ${desc ? `<p class="card-desc">${esc(desc)}</p>` : ''}
    ${id ? `<a class="card-link" href="https://www.linkedin.com/company/${esc(String(id))}" target="_blank" rel="noopener">Voir sur LinkedIn →</a>` : ''}
  `;
  return card;
}

// ── Helpers ────────────────────────────────────────────────────────────────
function extractLogo(org) {
  try {
    return org.logoV2?.['original~']?.elements?.[0]?.identifiers?.[0]?.identifier
      ?? org.logoV2?.cropped?.['~']?.elements?.[0]?.identifiers?.[0]?.identifier
      ?? null;
  } catch { return null; }
}

function formatStaff(n) {
  if (n >= 10000) return `${Math.round(n / 1000)}k+ employés`;
  if (n >= 1000)  return `${(n / 1000).toFixed(1)}k employés`;
  return `${n} employés`;
}

function esc(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
