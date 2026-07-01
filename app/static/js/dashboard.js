/* ── State ── */
const state = {
  window: 'last_7_days',
  category: 'all',
  dark: false,
  loaded: false,
  datasets: 0,
  categories: [],

  // uploaded files metadata
  detectedFiles: [],

  // current dimension subtab
  dimTab: 'country',
  dimSort: { col: 'revenue_cy', dir: 'desc' },

  // cross dimension
  crossTab: 'country-vendor',
  crossRows: [],
  crossFilter1: '',
  crossFilter2: '',
};

const WINDOWS = {
  yesterday: 'Yesterday',
  last_7_days: 'Last 7 Days',
  last_15_days: 'Last 15 Days',
  last_30_days: 'Last 30 Days',
  wow_7_days: 'WoW (7-day)',
};

const DIM_TABS = {
  country:    { label: 'Country',     col: 'country' },
  vendor:     { label: 'Vendor',      col: 'vendor_name' },
  subcategory:{ label: 'Subcategory', col: 'subcategory' },
  'app-source':{ label: 'App Source', col: 'app_source' },
  'utm-source':{ label: 'UTM Source', col: 'utm_source' },
};

const CROSS_TABS = {
  'country-vendor':      { label: 'Country × Vendor',     d1: 'country',    d2: 'vendor_name' },
  'country-subcategory': { label: 'Country × Subcategory',d1: 'country',    d2: 'subcategory' },
  'country-app':         { label: 'Country × App Source', d1: 'country',    d2: 'app_source' },
  'country-utm':         { label: 'Country × UTM',        d1: 'country',    d2: 'utm_source' },
  'vendor-subcategory':  { label: 'Vendor × Subcategory', d1: 'vendor_name',d2: 'subcategory' },
  'app-utm':             { label: 'App × UTM',            d1: 'app_source', d2: 'utm_source' },
};

/* ── Helpers ── */
const fmt = {
  inr(v) {
    v = Number(v) || 0;
    if (v >= 1e7) return `₹${(v/1e7).toFixed(1)}Cr`;
    if (v >= 1e5) return `₹${(v/1e5).toFixed(1)}L`;
    if (v >= 1e3) return `₹${(v/1e3).toFixed(1)}K`;
    return `₹${v.toFixed(0)}`;
  },
  pct(v) {
    if (v === null || v === undefined || v === 0) return 'N/A';
    const n = Number(v);
    return (n >= 0 ? '+' : '') + n.toFixed(1) + '%';
  },
  num(v) { return Number(v || 0).toLocaleString('en-IN'); },
};

function growth(v) {
  if (v === null || v === undefined) return '<span class="growth-na">N/A</span>';
  const n = Number(v);
  const cls = n > 0 ? 'growth-pos' : n < 0 ? 'growth-neg' : 'growth-na';
  return `<span class="${cls}">${fmt.pct(n)}</span>`;
}

function badge(perf) {
  const labels = {
    top_performer: 'Top Performer',
    stable: 'Stable',
    underperforming: 'Underperforming',
    worst_performing: 'Worst Performing',
    new: '✦ New',
  };
  return `<span class="badge badge-${perf}">${labels[perf] || perf}</span>`;
}

function markdownBold(text) {
  return String(text).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
}

async function api(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`API error ${r.status}: ${path}`);
  return r.json();
}

/* ── Theme helper ── */
function currentTheme() {
  return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
}

/* ── Plotly render ── */
function renderChart(divId, figJson) {
  const div = document.getElementById(divId);
  if (!div) return;
  if (!figJson || !figJson.data) {
    div.innerHTML = '<div class="loading-placeholder" style="min-height:160px">No data</div>';
    return;
  }
  // Move the figure title into a card header (design style)
  const title = (figJson.layout && figJson.layout.title && figJson.layout.title.text)
    ? figJson.layout.title.text : '';
  if (figJson.layout) delete figJson.layout.title;

  div.innerHTML = `${title ? `<div class="chart-title">${title}</div>` : ''}<div class="chart-plot" id="${divId}-plot"></div>`;
  Plotly.newPlot(`${divId}-plot`, figJson.data, figJson.layout, { responsive: true, displayModeBar: false });
}

/* ── Dark Mode ── */
function toggleDark() {
  state.dark = !state.dark;
  document.documentElement.setAttribute('data-theme', state.dark ? 'dark' : 'light');
  document.getElementById('darkBtn').textContent = state.dark ? '☀️ Light' : '🌙 Dark';
  // Charts are baked server-side per theme — re-fetch them so colors follow the theme
  if (state.loaded && document.getElementById('page-overview').classList.contains('active')) {
    loadCharts(state.window, state.category);
  }
}

/* ── Nav Tabs ── */
function showTab(tabId) {
  // Never show a data tab before a workbook has been uploaded + analysed
  if (!state.loaded && tabId !== 'upload') tabId = 'upload';

  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-tab').forEach(t => t.classList.remove('active'));
  document.getElementById('page-' + tabId).classList.add('active');
  document.getElementById('tab-' + tabId).classList.add('active');

  // Show/hide global controls bar
  const gc = document.getElementById('globalControls');
  if (gc) gc.style.display = tabId === 'upload' ? 'none' : 'flex';

  // Sync action plan category dropdown whenever switching to action tab
  if (tabId === 'action' && state.categories.length) {
    const sel = document.getElementById('actionCatSelect');
    if (sel) {
      const prev = sel.value;
      sel.innerHTML = '<option value="all">All Categories</option>';
      state.categories.forEach(c => {
        const o = document.createElement('option');
        o.value = c.toLowerCase();
        o.textContent = c;
        sel.appendChild(o);
      });
      sel.value = prev || 'all';
    }
  }

  if (!state.loaded) return;

  if (tabId === 'overview')  loadOverview();
  if (tabId === 'dimension') loadDimension();
  if (tabId === 'cross')     loadCross();
  if (tabId === 'action')    loadActions();
}

/* ── Session Info ── */
async function checkSession() {
  try {
    const info = await api('/api/session/info');
    state.loaded      = info.loaded;
    state.datasets    = info.dataset_count;
    state.categories  = info.categories || [];

    updateSessionDisplay();
    updateCategoryDropdown();

    if (state.loaded) {
      enableDataTabs();
    }
  } catch {}
}

function updateSessionDisplay() {
  const el = document.getElementById('sessionInfo');
  if (el) {
    el.innerHTML = state.loaded
      ? `session · <span>${state.datasets}</span> datasets`
      : 'session · no data';
  }
}

function updateCategoryDropdown() {
  const sel = document.getElementById('categorySelect');
  if (!sel) return;
  const prev = sel.value;
  sel.innerHTML = '<option value="all">All Categories</option>';
  state.categories.forEach(c => {
    const opt = document.createElement('option');
    opt.value = c.toLowerCase();
    opt.textContent = c;
    sel.appendChild(opt);
  });
  sel.value = prev || 'all';
}

function enableDataTabs() {
  ['overview', 'dimension', 'cross', 'action'].forEach(id => {
    const btn = document.getElementById('tab-' + id);
    if (btn) btn.disabled = false;
  });
}

/* ── Window & Category change ── */
function onWindowChange(w) {
  state.window = w;
  document.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
  document.querySelectorAll(`.pill[data-window="${w}"]`).forEach(p => p.classList.add('active'));

  const active = document.querySelector('.page.active');
  if (!active || !state.loaded) return;
  const tabId = active.id.replace('page-', '');
  if (tabId === 'overview')  loadOverview();
  if (tabId === 'dimension') loadDimension();
  if (tabId === 'cross')     loadCross();
}

function onCategoryChange(cat) {
  state.category = cat;
  const active = document.querySelector('.page.active');
  if (!active || !state.loaded) return;
  const tabId = active.id.replace('page-', '');
  if (tabId === 'overview')  loadOverview();
  if (tabId === 'dimension') loadDimension();
  if (tabId === 'cross')     loadCross();
}

/* ═══════════════════════════════════════════════════════════
   UPLOAD
═══════════════════════════════════════════════════════════ */
let uploadedFiles = [];

function initUpload() {
  const dz    = document.getElementById('dropzone');
  const input = document.getElementById('fileInput');

  dz.addEventListener('click', () => input.click());
  dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('dragover'); });
  dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
  dz.addEventListener('drop', e => {
    e.preventDefault();
    dz.classList.remove('dragover');
    handleWorkbook(e.dataTransfer.files[0]);
  });

  input.addEventListener('change', () => handleWorkbook(input.files[0]));
}

let workbookFile = null;

async function handleWorkbook(file) {
  if (!file) return;
  if (!/\.(xlsx|xls)$/i.test(file.name)) {
    document.getElementById('fileCount').innerHTML =
      '<span style="color:var(--neg)">Please select an .xlsx workbook</span>';
    return;
  }
  workbookFile = file;
  const fc = document.getElementById('fileCount');
  fc.innerHTML = '<span class="spinner"></span> Reading workbook…';
  document.getElementById('analyseBtn').disabled = true;

  try {
    const fd = new FormData();
    fd.append('file', file);
    const r = await fetch('/api/detect-workbook', { method: 'POST', body: fd });
    if (!r.ok) throw new Error('detect failed');
    const sheets = await r.json();        // [{filename(=tab), category, type, status}]
    state.detectedFiles = sheets;
    renderDetectionTable();
    updateWorkbookCount();
    document.getElementById('analyseBtn').disabled = sheets.length === 0;
  } catch (e) {
    fc.innerHTML = '<span style="color:var(--neg)">Could not read workbook — check it is a valid .xlsx</span>';
  }
}

function updateWorkbookCount() {
  const n = state.detectedFiles.length;
  document.getElementById('fileCount').innerHTML = n
    ? `<span class="dot"></span> ${workbookFile ? workbookFile.name + ' · ' : ''}${n} tab${n !== 1 ? 's' : ''} detected`
    : '';
}

function toggleHelp() {
  const body  = document.getElementById('helpBody');
  const caret = document.getElementById('helpCaret');
  const open  = body.style.display === 'none';
  body.style.display = open ? 'block' : 'none';
  caret.textContent  = open ? '▾' : '▸';
}

function recheckRow(i) {
  const f = state.detectedFiles[i];
  f.status = (f.category && f.type) ? 'ready' : 'unknown';
  renderDetectionTable();
}

function detectFilename(name) {
  const n = name.toLowerCase().replace(/[-_]/g, ' ');
  const cats = ['lehenga','salwar','islamic','kids','men','saree','kurti','jewellery'];
  const catLabels = ['Lehenga','Salwar','Islamic','Kids','Men','Saree','Kurti','Jewellery'];

  let category = '', type = '';
  for (let i = 0; i < cats.length; i++) {
    if (n.includes(cats[i])) { category = catLabels[i]; break; }
  }
  if (n.includes('spend')) type = 'Spends';
  else if (n.includes('overall') || n.includes('order')) type = 'Orders';

  return { filename: name, category, type, status: (category && type) ? 'ready' : 'unknown' };
}

function renderDetectionTable() {
  const wrap = document.getElementById('detectTableWrap');
  if (!state.detectedFiles.length) { wrap.innerHTML = ''; return; }

  const catOptions = ['Lehenga','Salwar','Islamic','Kids','Men','Saree','Kurti','Jewellery'];
  const typeOptions = ['Orders','Spends'];

  const rows = state.detectedFiles.map((f, i) => {
    const ready = f.status === 'ready';
    const catCell = f.category
      ? `<span class="dt-cell">${f.category}</span>`
      : `<select class="dt-select" onchange="state.detectedFiles[${i}].category=this.value; recheckRow(${i})">
           <option value="">—</option>
           ${catOptions.map(c => `<option value="${c}" ${f.category===c?'selected':''}>${c}</option>`).join('')}
         </select>`;
    const typeCell = f.type
      ? `<span class="dt-cell">${f.type}</span>`
      : `<select class="dt-select" onchange="state.detectedFiles[${i}].type=this.value; recheckRow(${i})">
           <option value="">—</option>
           ${typeOptions.map(t => `<option value="${t}" ${f.type===t?'selected':''}>${t}</option>`).join('')}
         </select>`;
    const pill = ready
      ? `<span class="pill-tag pill-pos">✓ Ready</span>`
      : `<span class="pill-tag pill-warn">⚠ Could not detect</span>`;
    return `
      <div class="dt-row">
        <span class="dt-name" title="${f.filename}">${f.filename}</span>
        ${catCell}
        ${typeCell}
        <span>${pill}</span>
        <button class="dt-remove" onclick="removeFile(${i})" title="Remove">×</button>
      </div>`;
  }).join('');

  wrap.innerHTML = `
    <div class="dt-card">
      <div class="dt-head"><span class="t">Detection preview</span><span class="s">Confirm before processing</span></div>
      <div class="dt-grid-head"><span>Tab</span><span>Category</span><span>Type</span><span>Status</span><span></span></div>
      ${rows}
    </div>`;
}

function removeFile(i) {
  state.detectedFiles.splice(i, 1);
  renderDetectionTable();
  updateWorkbookCount();
  document.getElementById('analyseBtn').disabled = state.detectedFiles.length === 0;
}

async function analyseFiles() {
  const btn = document.getElementById('analyseBtn');
  if (!workbookFile) return;
  btn.disabled = true;
  btn.textContent = 'Processing…';

  const fd = new FormData();
  const meta = state.detectedFiles.map(f => ({
    filename: f.filename,
    category: f.category,
    type:     f.type,
  }));
  fd.append('file', workbookFile);
  fd.append('metadata', JSON.stringify(meta));

  try {
    const r = await fetch('/api/upload-workbook', { method: 'POST', body: fd });
    const data = await r.json();

    if (data.success) {
      state.loaded     = true;
      state.datasets   = data.dataset_count;
      state.categories = data.categories || [];
      updateSessionDisplay();
      updateCategoryDropdown();
      enableDataTabs();

      btn.textContent = '✓ Done — switching to Overview…';
      btn.disabled = true;
      // Small delay so the user sees the success message, then auto-navigate
      setTimeout(() => showTab('overview'), 800);
    } else {
      btn.textContent = 'Error — try again';
      btn.disabled = false;
    }
  } catch (e) {
    btn.textContent = 'Upload failed — try again';
    btn.disabled = false;
  }
}

/* ═══════════════════════════════════════════════════════════
   OVERVIEW
═══════════════════════════════════════════════════════════ */
async function loadOverview() {
  const w   = state.window;
  const cat = state.category;

  // KPI Cards
  try {
    const summary = await api(`/api/summary?category=${cat}`);
    renderKPIs(summary[w] || {});
  } catch (e) {
    document.getElementById('kpiGrid').innerHTML = `<div style="color:var(--red);grid-column:1/-1">Error loading KPIs</div>`;
  }

  // Category Health Strip
  try {
    const snap = await api(`/api/category-snapshot?window=${w}`);
    renderHealthStrip(snap);
  } catch {}

  // Charts
  loadCharts(w, cat);

  // AI Overview (async)
  loadAIOverview(cat);
}

function renderKPIs(d) {
  const cards = [
    { label: 'Revenue',      cy: d.revenue_cy,   py: d.revenue_py,   growth: d.revenue_growth,  fmt: fmt.inr },
    { label: 'Orders',       cy: d.orders_cy,    py: d.orders_py,    growth: d.orders_growth,   fmt: fmt.num },
    { label: 'Margin',       cy: d.margin_cy,    py: d.margin_py,    growth: d.margin_growth,   fmt: fmt.inr },
    { label: 'ASP',          cy: d.asp_cy,       py: d.asp_py,       growth: d.asp_growth,      fmt: fmt.inr },
    { label: 'Total Spends', cy: d.spend_cy,     py: d.spend_py,     growth: d.spend_growth,    fmt: fmt.inr },
    { label: 'ROAS',         cy: d.roas_cy,      py: d.roas_py,      growth: d.roas_growth,     fmt: v => (v||0).toFixed(2) + 'x' },
  ];

  document.getElementById('kpiGrid').innerHTML = cards.map(c => {
    const g = c.growth;
    const cls = g === null ? 'na' : g >= 0 ? 'up' : 'down';
    const gtext = g === null ? '—' : (g >= 0 ? '+' : '') + g.toFixed(1) + '%';
    return `
      <div class="kpi-card">
        <div class="kpi-label">${c.label}</div>
        <div class="kpi-value">${c.fmt(c.cy)}</div>
        <div class="kpi-foot">
          <span class="kpi-py">PY ${c.fmt(c.py)}</span>
          <span class="kpi-growth ${cls}">${gtext}</span>
        </div>
      </div>
    `;
  }).join('');
}

function renderHealthStrip(data) {
  const cats = data.categories || [];
  const sum  = data.summary || {};

  const summaryEl = document.getElementById('healthSummary');
  if (summaryEl) {
    summaryEl.textContent = `${sum.growing||0} categories growing · ${sum.dropping||0} dropping · ${sum.flat||0} flat`;
  }

  document.getElementById('healthStrip').innerHTML = cats.map(c => {
    const g   = c.growth_pct;
    const cls = c.status === 'growing' ? 'up' : c.status === 'dropping' ? 'down' : 'flat';
    const arrow = c.status === 'growing' ? '▲' : c.status === 'dropping' ? '▼' : '→';
    const pillCls = c.status === 'growing' ? 'pill-pos' : c.status === 'dropping' ? 'pill-neg' : 'pill-warn';
    const dotCol  = c.status === 'growing' ? 'var(--pos)' : c.status === 'dropping' ? 'var(--neg)' : 'var(--warn)';
    const label   = c.status.charAt(0).toUpperCase() + c.status.slice(1);
    return `
      <div class="hc-card">
        <div class="hc-top"><span class="hc-name">${c.category}</span><span class="hc-dot" style="color:${dotCol}">${arrow}</span></div>
        <div class="hc-rev">${fmt.inr(c.revenue_cy)}</div>
        <div class="hc-bot"><span class="hc-growth ${cls}">${fmt.pct(g)}</span><span class="pill-tag ${pillCls}">${arrow} ${label}</span></div>
      </div>
    `;
  }).join('');
}

async function loadCharts(w, cat) {
  const th = currentTheme();
  const charts = [
    { id: 'chartRevenue',   url: `/api/charts/revenue?window=${w}&category=${cat}&theme=${th}` },
    { id: 'chartMargin',    url: `/api/charts/margin?window=${w}&category=${cat}&theme=${th}` },
    { id: 'chartCountry',   url: `/api/charts/country?window=${w}&category=${cat}&theme=${th}` },
    { id: 'chartVendor',    url: `/api/charts/vendor?window=${w}&category=${cat}&theme=${th}` },
    { id: 'chartAppSource', url: `/api/charts/app-source?window=${w}&category=${cat}&theme=${th}` },
    { id: 'chartUtm',       url: `/api/charts/utm-source?window=${w}&category=${cat}&theme=${th}` },
  ];

  // Show spinners
  charts.forEach(c => {
    const el = document.getElementById(c.id);
    if (el) el.innerHTML = '<div class="loading-placeholder"><span class="spinner"></span> Loading chart…</div>';
  });

  await Promise.all(charts.map(async c => {
    try {
      const fig = await api(c.url);
      renderChart(c.id, fig);
    } catch {
      const el = document.getElementById(c.id);
      if (el) el.innerHTML = '<div class="loading-placeholder">Chart unavailable</div>';
    }
  }));
}

async function loadAIOverview(cat) {
  const card = document.getElementById('aiOverviewCard');
  if (!card) return;
  card.innerHTML = '<div class="loading-placeholder"><span class="spinner"></span> Generating AI overview…</div>';

  try {
    const ai = await api(`/api/ai/overview?category=${cat}`);
    card.innerHTML = renderAICard(ai, 'Period summary');
  } catch {
    card.innerHTML = '<div class="loading-placeholder">AI unavailable — check API keys</div>';
  }
}

function renderAICard(ai, title) {
  const sections = [
    { key: 'insights',        label: "What's happening", tone: '' },
    { key: 'root_cause',      label: 'Root cause',       tone: 'warn' },
    { key: 'issues',          label: 'Issues',           tone: 'warn' },
    { key: 'recommendations', label: 'Recommendations',  tone: 'pos' },
  ].filter(s => (ai[s.key] || []).length);

  return `
    <div class="ai-card-head"><span class="ai-badge">✦ AI</span><span class="ai-title">${title}</span></div>
    ${sections.map(s => `
      <div class="ai-sec">
        <div class="ai-sec-label">${s.label}</div>
        ${(ai[s.key]||[]).map(b => `<div class="ai-bullet ${s.tone}"><span class="arrow">›</span><span>${markdownBold(b)}</span></div>`).join('')}
      </div>
    `).join('')}
  `;
}

/* ═══════════════════════════════════════════════════════════
   SINGLE DIMENSION
═══════════════════════════════════════════════════════════ */
let dimRows     = [];
let dimSortCol  = 'revenue_cy';
let dimSortDir  = 'desc';
let openDrill   = null;

function initDimension() {
  // Search box is rendered inline inside the table card (see renderDimTable).
}

async function loadDimension(dimKey) {
  if (dimKey) state.dimTab = dimKey;
  const dim = state.dimTab;
  const w   = state.window;
  const cat = state.category;

  // Activate subtab
  document.querySelectorAll('#page-dimension .subtab').forEach(t => t.classList.remove('active'));
  const activeTab = document.getElementById(`dimtab-${dim}`);
  if (activeTab) activeTab.classList.add('active');
  const titleEl = document.getElementById('dimTitle');
  if (titleEl) titleEl.textContent = DIM_TABS[dim].label;

  document.getElementById('dimTableWrap').innerHTML = '<div class="loading-placeholder"><span class="spinner"></span> Loading…</div>';
  document.getElementById('dimStats').textContent = '';
  document.getElementById('dimAICard').innerHTML = '';

  try {
    dimRows    = await api(`/api/dimension/${dim}?window=${w}&category=${cat}`);
    dimSortCol = 'revenue_cy';
    dimSortDir = 'desc';
    openDrill  = null;

    const total   = dimRows.length;
    const growing = dimRows.filter(r => (r.growth_pct||0) > 0).length;
    const drop    = dimRows.filter(r => (r.growth_pct||0) < 0).length;
    document.getElementById('dimStats').textContent =
      `${total} ${DIM_TABS[dim].label.toLowerCase()}s active · ${Math.round(growing/total*100)||0}% growing · ${Math.round(drop/total*100)||0}% dropping`;

    renderDimTable();
  } catch (e) {
    document.getElementById('dimTableWrap').innerHTML = `<div style="padding:20px;color:var(--red)">Error: ${e.message}</div>`;
  }

  // AI narrative (async)
  loadDimAI(dim, cat);
}

function getColField(dim, col) {
  // map vendor -> vendor_name etc for actual column name
  const m = { vendor: 'vendor_name', 'app-source': 'app_source', 'utm-source': 'utm_source' };
  return m[dim] || dim;
}

function renderDimTable() {
  const dim  = state.dimTab;
  const colF = DIM_TABS[dim].col;
  const rows = [...dimRows].sort((a, b) => {
    let va = a[dimSortCol], vb = b[dimSortCol];
    if (va === null) va = dimSortDir === 'asc' ? Infinity : -Infinity;
    if (vb === null) vb = dimSortDir === 'asc' ? Infinity : -Infinity;
    return dimSortDir === 'asc' ? va - vb : vb - va;
  });

  const total = rows.length;
  const mark  = k => dimSortCol === k ? (dimSortDir === 'asc' ? ' ↑' : ' ↓') : '';

  const head = `
    <div class="gt-head">
      <span></span>
      <span>${DIM_TABS[dim].label}</span>
      <span class="num sortable" onclick="sortDimTable('revenue_cy')">Rev CY${mark('revenue_cy')}</span>
      <span class="num sortable" onclick="sortDimTable('revenue_py')">Rev PY${mark('revenue_py')}</span>
      <span class="num sortable" onclick="sortDimTable('growth_pct')">Growth${mark('growth_pct')}</span>
      <span class="num sortable" onclick="sortDimTable('sell_count_cy')">Orders${mark('sell_count_cy')}</span>
      <span class="num sortable" onclick="sortDimTable('margin_pct_cy')">Margin${mark('margin_pct_cy')}</span>
      <span class="num sortable" onclick="sortDimTable('asp_cy')">ASP${mark('asp_cy')}</span>
      <span class="num">Status</span>
    </div>`;

  const body = rows.map((r, i) => {
    const name  = r[colF] || '—';
    const g     = growthCell(r.growth_pct);
    const isNew = r.performance === 'new' || !r.revenue_py;
    return `
      <div class="gt-row" id="dimrow-${i}" onclick="toggleDrill(${i})">
        <span class="gt-caret" id="caret-${i}">▸</span>
        <span class="gt-name">${name}</span>
        <span class="gt-num">${fmt.inr(r.revenue_cy)}</span>
        <span class="gt-num muted">${isNew ? '—' : fmt.inr(r.revenue_py)}</span>
        <span class="gt-growth ${g.cls}">${g.disp}</span>
        <span class="gt-num muted">${fmt.num(r.sell_count_cy)}</span>
        <span class="gt-num muted">${Number(r.margin_pct_cy || 0).toFixed(1)}%</span>
        <span class="gt-num muted">${fmt.inr(r.asp_cy)}</span>
        <span class="gt-status">${dimBadge(r.performance)}</span>
      </div>
      <div class="gt-drill" id="drill-${i}" style="display:none"></div>`;
  }).join('');

  document.getElementById('dimTableWrap').innerHTML = `
    <div class="gt-card gt-dim">
      <div class="gt-toolbar">
        <input class="gt-search" placeholder="Search ${DIM_TABS[dim].label}…" oninput="filterDimTable(this.value)">
        <span class="gt-count" id="dimCount">Showing ${total} of ${total}</span>
      </div>
      ${head}
      ${body}
    </div>`;
}

/* growth value → {disp, cls} ; performance → status pill */
function growthCell(g) {
  if (g === null || g === undefined || Number.isNaN(Number(g))) return { disp: '—', cls: 'na' };
  g = Number(g);
  return { disp: (g >= 0 ? '+' : '−') + Math.abs(g).toFixed(1) + '%', cls: g >= 0 ? 'up' : 'down' };
}
const PERF_PILL = {
  top_performer:   ['Top',   'pill-gold'],
  stable:          ['Stable','pill-pos'],
  underperforming: ['Under', 'pill-warn'],
  worst_performing:['Worst', 'pill-neg'],
  new:             ['✦ New', 'pill-new'],
};
function dimBadge(perf) {
  const p = PERF_PILL[perf] || ['—', 'pill-warn'];
  return `<span class="pill-tag ${p[1]}">${p[0]}</span>`;
}

function filterDimTable(query) {
  const q = query.toLowerCase();
  let shown = 0, total = 0;
  document.querySelectorAll('#dimTableWrap .gt-row').forEach(r => {
    total++;
    const match = r.textContent.toLowerCase().includes(q);
    r.style.display = match ? '' : 'none';
    const drill = r.nextElementSibling;
    if (drill && drill.classList.contains('gt-drill') && !match) drill.style.display = 'none';
    if (match) shown++;
  });
  const cnt = document.getElementById('dimCount');
  if (cnt) cnt.textContent = `Showing ${shown} of ${total}`;
}

function sortDimTable(col) {
  if (dimSortCol === col) dimSortDir = dimSortDir === 'asc' ? 'desc' : 'asc';
  else { dimSortCol = col; dimSortDir = 'desc'; }
  openDrill = null;
  renderDimTable();
}

async function toggleDrill(i) {
  const drillRow = document.getElementById(`drill-${i}`);
  const caret    = document.getElementById(`caret-${i}`);
  if (!drillRow) return;

  if (openDrill === i) {
    drillRow.style.display = 'none';
    if (caret) caret.textContent = '▸';
    openDrill = null;
    return;
  }

  if (openDrill !== null) {
    const prev  = document.getElementById(`drill-${openDrill}`);
    const prevC = document.getElementById(`caret-${openDrill}`);
    if (prev)  prev.style.display = 'none';
    if (prevC) prevC.textContent = '▸';
  }

  openDrill = i;
  drillRow.style.display = '';
  if (caret) caret.textContent = '▾';
  drillRow.innerHTML = '<div class="loading-placeholder"><span class="spinner"></span> Loading drilldown…</div>';

  const dim   = state.dimTab;
  const colF  = DIM_TABS[dim].col;
  const row   = dimRows[i];
  const value = row[colF];
  const w     = state.window;

  try {
    const data = await api(`/api/drilldown?dimension=${dim}&value=${encodeURIComponent(value)}&window=${w}`);
    data.value = value;
    drillRow.innerHTML = renderDrilldown(data, dim);
  } catch (e) {
    drillRow.innerHTML = `<div style="padding:12px;color:var(--neg)">Drilldown error: ${e.message}</div>`;
  }
}

function renderDrilldown(d, dim) {
  const g = growthCell(d.growth_pct);
  const chips = [
    ['Revenue CY', fmt.inr(d.revenue_cy)],
    ['Revenue PY', d.revenue_py ? fmt.inr(d.revenue_py) : '—'],
    ['Growth',     g.disp],
    ['Margin',     Number(d.margin_pct || 0).toFixed(1) + '%'],
    ['Orders',     fmt.num(d.orders)],
    ['ASP',        fmt.inr(d.asp)],
  ];
  const chipsHtml = chips.map(c =>
    `<div class="drill-chip"><div class="label">${c[0]}</div><div class="value">${c[1]}</div></div>`).join('');

  const topVendors   = d.top_vendors   || [];
  const topCountries = d.top_countries || [];
  const splits = [];
  if (topVendors.length   && dim !== 'vendor')  splits.push(barListBlock('Top vendors',   topVendors,   'vendor_name', 'var(--accent)'));
  if (topCountries.length && dim !== 'country') splits.push(barListBlock('Top countries', topCountries, 'country',      'var(--pos)'));

  const key = (d.value || '').toString().replace(/\W/g, '');
  setTimeout(() => loadDrillAI(d, dim), 10);

  return `
    <div class="drill-chips">${chipsHtml}</div>
    ${splits.length ? `<div class="drill-grid" style="margin-bottom:16px">${splits.join('')}</div>` : ''}
    <div id="dd-ai-${key}" class="ai-card ai-inset">
      <div class="loading-placeholder"><span class="spinner"></span> Generating AI insight…</div>
    </div>`;
}

function barListBlock(title, rows, labelField, color) {
  const max = Math.max.apply(null, rows.map(r => r.revenue_cy || 0)) || 1;
  const items = rows.map(r => {
    const v = r.revenue_cy || 0;
    return `<div class="split-row">
      <span class="split-label">${r[labelField] || '—'}</span>
      <span class="split-track"><span class="split-fill" style="width:${(v / max * 100).toFixed(1)}%;background:${color}"></span></span>
      <span class="split-val">${fmt.inr(v)}</span>
    </div>`;
  }).join('');
  return `<div><div class="drill-split-title">${title}</div>${items}</div>`;
}

async function loadDrillAI(d, dim) {
  const key = (d.value || '').toString().replace(/\W/g, '');
  const el  = document.getElementById(`dd-ai-${key}`);
  if (!el) return;

  // instant templated fallback if the LLM call fails or returns nothing
  const g = growthCell(d.growth_pct);
  const fallback = {
    insights:   [`${d.value} has ${fmt.inr(d.revenue_cy)} CY revenue (${g.disp} vs PY).`],
    root_cause: d.revenue_py
      ? [`Prior-year revenue was ${fmt.inr(d.revenue_py)}; the move reflects demand and spend-mix shifts.`]
      : ['No prior-year baseline — this is a newly active entry.'],
    recommendations: [`${(d.growth_pct || 0) >= 0 ? 'Scale investment in' : 'Investigate the decline for'} ${d.value}.`],
  };

  try {
    const ai = await api(`/api/drilldown-ai?dimension=${dim}&value=${encodeURIComponent(d.value)}&window=${state.window}`);
    const hasContent = (ai.insights || []).length || (ai.root_cause || []).length || (ai.recommendations || []).length;
    el.innerHTML = renderAICard(hasContent ? ai : fallback, 'Insight');
  } catch {
    el.innerHTML = renderAICard(fallback, 'Insight');
  }
}

async function loadDimAI(dim, cat) {
  const card = document.getElementById('dimAICard');
  if (!card) return;
  card.innerHTML = '<div class="ai-card"><div class="loading-placeholder"><span class="spinner"></span> Generating dimension narrative…</div></div>';

  try {
    const level = dim.replace('-', '_');
    const ai = await api(`/api/ai/dimension/${level}?category=${cat}`);
    card.innerHTML = `<div class="ai-card">${renderAICard(ai, `${DIM_TABS[dim]?.label || dim} narrative`)}</div>`;
  } catch {
    card.innerHTML = '';
  }
}

/* ═══════════════════════════════════════════════════════════
   CROSS DIMENSION
═══════════════════════════════════════════════════════════ */
let crossRows = [];
let openCross = null;

async function loadCross(pair) {
  if (pair) state.crossTab = pair;
  const tab = state.crossTab;
  const w   = state.window;
  const cat = state.category;
  const info = CROSS_TABS[tab];

  document.querySelectorAll('#page-cross .subtab').forEach(t => t.classList.remove('active'));
  const activeTab = document.getElementById(`crosstab-${tab}`);
  if (activeTab) activeTab.classList.add('active');

  // Reset filters
  state.crossFilter1 = '';
  state.crossFilter2 = '';
  document.getElementById('crossFilter1').value = '';
  document.getElementById('crossFilter2').value = '';
  document.getElementById('crossFilter1').options.length = 1;
  document.getElementById('crossFilter2').options.length = 1;
  document.getElementById('crossFilter1').options[0].text = `All ${info.d1.replace('_',' ')}s`;
  document.getElementById('crossFilter2').options[0].text = `All ${info.d2.replace('_',' ')}s`;

  document.getElementById('crossTableWrap').innerHTML =
    '<div class="loading-placeholder"><span class="spinner"></span> Loading…</div>';

  try {
    crossRows = await api(`/api/cross/${tab}?window=${w}&category=${cat}`);
    openCross = null;
    renderCrossTable();
    populateCrossFilters();
  } catch (e) {
    document.getElementById('crossTableWrap').innerHTML =
      `<div style="padding:20px;color:var(--red)">Error: ${e.message}</div>`;
  }

  // AI combination narrative (async)
  loadCrossAI(tab, cat);
}

async function loadCrossAI(tab, cat) {
  const card = document.getElementById('crossAICard');
  if (!card) return;
  card.innerHTML = '<div class="ai-card"><div class="loading-placeholder"><span class="spinner"></span> Generating combination narrative…</div></div>';
  try {
    const level = 'cross_' + tab.replace(/-/g, '_');
    const ai = await api(`/api/ai/dimension/${level}?category=${cat}`);
    const label = (CROSS_TABS[tab]?.label) || tab;
    card.innerHTML = `<div class="ai-card">${renderAICard(ai, label + ' narrative')}</div>`;
  } catch {
    card.innerHTML = '';
  }
}

function populateCrossFilters() {
  const tab  = state.crossTab;
  const info = CROSS_TABS[tab];

  const vals1 = [...new Set(crossRows.map(r => r[info.d1]))].filter(Boolean).sort();
  const vals2 = [...new Set(crossRows.map(r => r[info.d2]))].filter(Boolean).sort();

  const sel1 = document.getElementById('crossFilter1');
  const sel2 = document.getElementById('crossFilter2');

  vals1.forEach(v => { const o = document.createElement('option'); o.value = v; o.textContent = v; sel1.appendChild(o); });
  vals2.forEach(v => { const o = document.createElement('option'); o.value = v; o.textContent = v; sel2.appendChild(o); });
}

function onCrossFilter() {
  state.crossFilter1 = document.getElementById('crossFilter1').value;
  state.crossFilter2 = document.getElementById('crossFilter2').value;
  openCross = null;
  renderCrossTable();
}

function resetCrossFilters() {
  state.crossFilter1 = '';
  state.crossFilter2 = '';
  document.getElementById('crossFilter1').value = '';
  document.getElementById('crossFilter2').value = '';
  openCross = null;
  renderCrossTable();
}

function renderCrossTable() {
  const tab  = state.crossTab;
  const info = CROSS_TABS[tab];

  let filtered = crossRows;
  if (state.crossFilter1) filtered = filtered.filter(r => r[info.d1] === state.crossFilter1);
  if (state.crossFilter2) filtered = filtered.filter(r => r[info.d2] === state.crossFilter2);

  document.getElementById('crossRowCount').textContent =
    `Showing ${filtered.length} of ${crossRows.length} combinations`;

  const head = `
    <div class="gt-head">
      <span></span>
      <span>${info.d1.replace('_',' ')}</span>
      <span>${info.d2.replace('_',' ')}</span>
      <span class="num">Rev CY</span>
      <span class="num">Rev PY</span>
      <span class="num">Growth</span>
      <span class="num">Units</span>
      <span class="num">Status</span>
    </div>`;

  const rows = filtered.slice(0, 500).map((r, i) => {
    const g     = growthCell(r.growth_pct);
    const isNew = r.performance === 'new' || !r.revenue_py;
    const v1    = (r[info.d1] || '').toString().replace(/'/g, "\\'");
    const v2    = (r[info.d2] || '').toString().replace(/'/g, "\\'");
    return `
      <div class="gt-row" id="crossrow-${i}" onclick="toggleCrossDrill(${i}, '${v1}', '${v2}')">
        <span class="gt-caret" id="cross-caret-${i}">▸</span>
        <span class="gt-name">${r[info.d1] || '—'}</span>
        <span class="gt-sub">${r[info.d2] || '—'}</span>
        <span class="gt-num">${fmt.inr(r.revenue_cy)}</span>
        <span class="gt-num muted">${isNew ? '—' : fmt.inr(r.revenue_py)}</span>
        <span class="gt-growth ${g.cls}">${g.disp}</span>
        <span class="gt-num muted">${fmt.num(r.sell_count_cy)}</span>
        <span class="gt-status">${dimBadge(r.performance)}</span>
      </div>
      <div class="gt-drill" id="cross-drill-${i}" style="display:none"></div>`;
  }).join('');

  document.getElementById('crossTableWrap').innerHTML = head + rows;
}

async function toggleCrossDrill(i, v1, v2) {
  const row   = document.getElementById(`cross-drill-${i}`);
  const caret = document.getElementById(`cross-caret-${i}`);
  if (!row) return;

  if (openCross === i) {
    row.style.display = 'none';
    if (caret) caret.textContent = '▸';
    openCross = null;
    return;
  }
  if (openCross !== null) {
    const prev  = document.getElementById(`cross-drill-${openCross}`);
    const prevC = document.getElementById(`cross-caret-${openCross}`);
    if (prev)  prev.style.display = 'none';
    if (prevC) prevC.textContent = '▸';
  }

  openCross = i;
  row.style.display = '';
  if (caret) caret.textContent = '▾';
  row.innerHTML = '<div class="loading-placeholder"><span class="spinner"></span> Loading AI insight…</div>';

  try {
    const data = await api(
      `/api/cross-drilldown?pair=${state.crossTab}&value1=${encodeURIComponent(v1)}&value2=${encodeURIComponent(v2)}&window=${state.window}`
    );
    row.innerHTML = renderCrossDrill(data, v1, v2);
  } catch (e) {
    row.innerHTML = `<div style="padding:12px;color:var(--neg)">Error: ${e.message}</div>`;
  }
}

function renderCrossDrill(d, v1, v2) {
  const g = growthCell(d.growth_pct);
  const chips = [
    ['Revenue CY', fmt.inr(d.revenue_cy)],
    ['Revenue PY', d.revenue_py ? fmt.inr(d.revenue_py) : '—'],
    ['Growth',     g.disp],
    ['Units',      fmt.num(d.units)],
    ['Margin',     Number(d.margin_pct || 0).toFixed(1) + '%'],
  ];
  const chipsHtml = chips.map(c =>
    `<div class="drill-chip"><div class="label">${c[0]}</div><div class="value">${c[1]}</div></div>`).join('');

  const hasAI = ['insights','root_cause','recommendations'].some(k => (d[k] || []).length);
  const aiHtml = hasAI ? `<div class="ai-card ai-inset">${renderAICard(d, `${v1} × ${v2}`)}</div>` : '';

  return `
    <div class="drill-chips">${chipsHtml}</div>
    ${aiHtml}`;
}

/* ═══════════════════════════════════════════════════════════
   ACTION PLAN
═══════════════════════════════════════════════════════════ */
async function loadActions() {
  const cat = document.getElementById('actionCatSelect')?.value || state.category;

  document.getElementById('actionPriority').innerHTML =
    '<div class="loading-placeholder"><span class="spinner"></span> Generating plan…</div>';
  document.getElementById('teamToggle').style.display = 'none';
  document.getElementById('actionRecs').innerHTML  = '';
  document.getElementById('actionWatch').innerHTML = '';
  document.getElementById('recsLabel').style.display  = 'none';
  document.getElementById('watchLabel').style.display = 'none';
  document.getElementById('actionMeta').textContent = '';

  try {
    const data = await api(`/api/actions?category=${cat}`);
    const norm = normalizeActions(data);

    const meta = data.meta || {};
    document.getElementById('actionMeta').textContent =
      `${norm.priority.length} priority actions · ${norm.watch.length} risks flagged${meta.generated_at ? ' · ' + meta.generated_at : ''}${meta.source ? ' · ' + meta.source : ''}`;

    actionPriorityAll = norm.priority;
    actionTeam = 'all';
    document.querySelectorAll('#teamToggle .team-btn').forEach(b => b.classList.toggle('active', b.dataset.team === 'all'));
    document.getElementById('teamToggle').style.display = norm.priority.length ? 'flex' : 'none';
    renderPriorityFiltered();

    document.getElementById('actionRecs').innerHTML = renderDimRecs(norm.recs);
    document.getElementById('recsLabel').style.display = norm.recs.length ? '' : 'none';

    document.getElementById('actionWatch').innerHTML = renderWatchOut(norm.watch);
    document.getElementById('watchLabel').style.display = norm.watch.length ? '' : 'none';
  } catch (e) {
    document.getElementById('actionPriority').innerHTML =
      `<div style="color:var(--neg);padding:8px">Error: ${e.message}</div>`;
  }
}

/* Adapt either the new {priority_actions, dimension_recs, watch_out} shape
   or the legacy {marketing, category} shape into one normalized form. */
function normalizeActions(data) {
  if (data.priority_actions || data.dimension_recs || data.watch_out) {
    let recs = data.dimension_recs || [];
    if (!Array.isArray(recs)) recs = Object.entries(recs).map(([name, items]) => ({ name, items }));
    return {
      priority: data.priority_actions || [],
      recs,
      watch: data.watch_out || [],
    };
  }
  // legacy: merge marketing + category into priority cards
  const priority = [...(data.marketing || []), ...(data.category || [])].map(a => ({
    p: a.priority, title: a.action, why: a.rationale, impact: a.target, dim: a.tag,
  }));
  return { priority, recs: [], watch: [] };
}

let actionPriorityAll = [];
let actionTeam = 'all';

function inferTeam(a) {
  if (a.team === 'marketing' || a.team === 'category') return a.team;
  const d = (a.dim || a.tag || '').toLowerCase();
  if (/vendor|subcategory|inventory|stock|pricing|catalog/.test(d)) return 'category';
  return 'marketing';
}

function setTeam(t) {
  actionTeam = t;
  document.querySelectorAll('#teamToggle .team-btn').forEach(b => b.classList.toggle('active', b.dataset.team === t));
  renderPriorityFiltered();
}

function renderPriorityFiltered() {
  const items = actionTeam === 'all'
    ? actionPriorityAll
    : actionPriorityAll.filter(a => inferTeam(a) === actionTeam);
  document.getElementById('actionPriority').innerHTML = renderPriorityActions(items);
}

function renderPriorityActions(items) {
  if (!items.length) return '<div class="empty-state"><p>No actions for this team in the current view.</p></div>';
  return items.map(a => {
    const p    = (a.p || a.priority || 'P3').toString().toUpperCase();
    const pill = p === 'P1' ? 'pill-neg' : p === 'P2' ? 'pill-warn' : 'pill-acc';
    const title  = a.title  || a.action   || '';
    const why    = a.why    || a.rationale || '';
    const impact = a.impact || a.target    || '';
    const dim    = a.dim    || a.tag       || '';
    const team   = inferTeam(a);
    const teamLabel = team === 'category' ? '🏷️ Category' : '📢 Marketing';
    return `
      <div class="pa-card">
        <div class="pa-top">
          <span class="pill-tag ${pill}">${p}</span>
          <span class="pa-tags"><span class="pa-team ${team}">${teamLabel}</span>${dim ? `<span class="pa-dim">${dim}</span>` : ''}</span>
        </div>
        <div class="pa-title">${markdownBold(title)}</div>
        ${why ? `<div class="pa-label">Why</div><div class="pa-why">${markdownBold(why)}</div>` : ''}
        ${impact ? `<div class="pa-impact"><span class="up-arrow">▲</span><span>${markdownBold(impact)}</span></div>` : ''}
      </div>`;
  }).join('');
}

function renderDimRecs(recs) {
  if (!recs.length) return '';
  return recs.map((r, idx) => `
    <div class="rec-card">
      <button class="rec-toggle" onclick="toggleRec(${idx})"><span class="caret" id="rec-caret-${idx}">▾</span>${r.name || ''}</button>
      <div class="rec-body" id="rec-body-${idx}">
        ${(r.items || []).map(i => `<div class="rec-item"><span class="arrow">›</span><span>${markdownBold(i)}</span></div>`).join('')}
      </div>
    </div>`).join('');
}

function toggleRec(idx) {
  const body  = document.getElementById(`rec-body-${idx}`);
  const caret = document.getElementById(`rec-caret-${idx}`);
  if (!body) return;
  const open = body.style.display !== 'none';
  body.style.display = open ? 'none' : '';
  if (caret) caret.textContent = open ? '▸' : '▾';
}

function renderWatchOut(items) {
  if (!items.length) return '';
  return items.map(w => `
    <div class="watch-card">
      <span class="watch-ic">⚠</span>
      <div>
        <div class="watch-title">${markdownBold(w.title || '')}</div>
        ${w.sub ? `<div class="watch-sub">${markdownBold(w.sub)}</div>` : ''}
      </div>
    </div>`).join('');
}

/* ── Init ── */
document.addEventListener('DOMContentLoaded', async () => {
  // Restore dark mode preference
  const darkPref = localStorage.getItem('drishti-dark');
  if (darkPref === 'true') { state.dark = true; document.documentElement.setAttribute('data-theme','dark'); document.getElementById('darkBtn').textContent = '☀️ Light'; }

  initUpload();
  initDimension();

  await checkSession();

  // Show upload tab by default
  showTab('upload');
  if (state.loaded) {
    showTab('overview');
  }
});
