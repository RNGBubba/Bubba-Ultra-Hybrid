/* Pass 138 part C: Skills Marketplace and MCP Marketplace (read-only lists + local private entries).
   Get/Setup opens the server's own page in a new tab. Nothing is installed, run or connected here.
   Downloads save plain files only, after one confirm screen with warnings and a SHA-256 hash. */

function marketSetNote(id, text, isError = false) {
  const n = document.getElementById(id);
  if (!n) return;
  n.textContent = text || '';
  n.className = 'skills-note' + (isError ? ' is-error' : '');
}

function marketTabState() {
  if (!state.marketTabs) state.marketTabs = {};
  return state.marketTabs;
}

function marketTabsShow(tabs, activeId) {
  for (const [b, p] of tabs) {
    const bb = document.getElementById(b);
    const pp = document.getElementById(p);
    const on = b === activeId;
    if (bb) {
      bb.classList.toggle('is-active', on);
      bb.setAttribute('aria-selected', on ? 'true' : 'false');
    }
    if (pp) pp.hidden = !on;
  }
}

function bindMarketTabs(key, tabs) {
  const saved = marketTabState()[key];
  if (saved && tabs.some(([b]) => b === saved)) marketTabsShow(tabs, saved);
  for (const [btnId] of tabs) {
    const btn = document.getElementById(btnId);
    if (!btn) continue;
    btn.addEventListener('click', () => {
      marketTabState()[key] = btnId;
      marketTabsShow(tabs, btnId);
    });
  }
}

/* Pass 141e: keyword filter shared by both marketplaces. Every word must match. */
function marketWords(query) {
  return String(query || '').toLowerCase().split(/\s+/).filter(Boolean);
}

function marketHaystack(r) {
  const bits = [r.name, r.title, r.description];
  const tags = Array.isArray(r.tags) ? r.tags : [];
  for (const t of tags) bits.push(String(t));
  return bits.join(' ').toLowerCase();
}

function marketMatches(r, words) {
  if (!words.length) return true;
  const hay = marketHaystack(r);
  for (const w of words) {
    if (hay.indexOf(w) < 0) return false;
  }
  return true;
}

function marketFilterList(rows, query) {
  const words = marketWords(query);
  const out = [];
  for (const r of (rows || [])) {
    if (marketMatches(r, words)) out.push(r);
  }
  return out;
}

function marketFormatNum(n) {
  const s = String(n);
  let out = '';
  for (let i = 0; i < s.length; i++) {
    if (i > 0 && (s.length - i) % 3 === 0) out += ',';
    out += s[i];
  }
  return out;
}

function marketCountText(shown, total) {
  return marketFormatNum(shown) + ' of ' + marketFormatNum(total) + ' result(s).';
}

/* ---------------- MCP Marketplace ---------------- */

function mcpMarketState() {
  if (!state.mcpMarket) {
    state.mcpMarket = { query: '', cursor: '', nextCursor: '', all: [], results: [], notice: '', loaded: false, busy: false, sources: [] };
  }
  if (!Array.isArray(state.mcpMarket.all)) state.mcpMarket.all = [];
  return state.mcpMarket;
}

function mcpMarketCard(r) {
  const card = el('article', { class: 'market-card', role: 'listitem' });
  const tags = [];
  for (const label of (r.source_labels || [])) tags.push(el('span', { class: 'market-tag' }, label));
  tags.push(el('span', { class: 'market-tag' + (r.needs_key ? ' warn' : '') }, r.needs_key ? (r.needs_key_label || 'Needs a key or sign-in') : 'No key needed'));
  tags.push(el('span', { class: 'market-tag' + (r.needs_command ? ' warn' : '') }, r.needs_command ? (r.needs_command_label || 'Needs a command to run') : 'No command to run'));
  card.append(el('div', { class: 'market-card-head' },
    el('strong', {}, r.title || r.name || 'Server'), ...tags));
  card.append(el('p', { class: 'market-card-id' }, r.name || ''));
  card.append(el('p', { class: 'market-card-desc' }, r.description || 'No description.'));
  card.append(el('p', { class: 'market-card-meta' }, 'Author or publisher: ' + (r.author || 'Not named')));
  if (r.license) card.append(el('p', { class: 'market-card-meta' }, 'Licence: ' + r.license));
  if (r.repo_url) {
    const repoLine = el('p', { class: 'market-card-meta' }, 'Repository: ');
    repoLine.append(el('a', { href: r.repo_url, target: '_blank', rel: 'noopener noreferrer' }, r.repo_url));
    card.append(repoLine);
  }
  const actions = el('div', { class: 'market-actions' });
  if (r.page_url) {
    actions.append(el('button', {
      type: 'button', class: 'btn btn-primary btn-sm market-get', onclick: () => window.open(r.page_url, '_blank', 'noopener')
    }, 'Get/Setup'));
  } else {
    actions.append(el('button', { type: 'button', class: 'btn btn-ghost btn-sm', disabled: true }, 'No page listed'));
  }
  card.append(actions);
  card.append(el('p', { class: 'market-plain' }, 'You finish the install on that page. BubbaAI does not install, run or connect anything on Get.'));
  if (r.setup_guide) {
    const pre = el('pre', { class: 'market-guide' }, r.setup_guide);
    const copy = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Copy setup guide');
    copy.addEventListener('click', async () => {
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(r.setup_guide);
        } else {
          const ta = document.createElement('textarea');
          ta.value = r.setup_guide;
          document.body.appendChild(ta);
          ta.select();
          document.execCommand('copy');
          ta.remove();
        }
        copy.textContent = 'Copied';
        setTimeout(() => { copy.textContent = 'Copy setup guide'; }, 1500);
      } catch (e) { copy.textContent = 'Copy failed'; }
    });
    card.append(el('div', { class: 'market-guide-row' }, pre, copy));
  }
  return card;
}

function renderMcpMarket() {
  const st = mcpMarketState();
  const box = document.getElementById('mcp-market-results');
  const more = document.getElementById('mcp-market-more');
  if (!box) return;
  box.textContent = '';
  const rows = marketFilterList(st.all, st.query);
  st.results = rows;
  if (!st.loaded && !st.notice) marketSetNote('mcp-market-status', 'Search the Official MCP Registry or press Refresh from registry.');
  else if (st.notice) marketSetNote('mcp-market-status', st.notice, true);
  else marketSetNote('mcp-market-status', st.all.length ? marketCountText(rows.length, st.all.length) : 'No servers to show.');
  if (!rows.length) {
    box.append(el('p', { class: 'skills-empty' }, st.loaded ? (st.all.length ? 'No servers match that search.' : 'No servers to show. Try another search.') : 'Press Search or Refresh from registry to load servers.'));
  }
  for (const r of rows) box.append(mcpMarketCard(r));
  if (more) more.hidden = true;
}

function mcpMarketApplyFilter() {
  const input = document.getElementById('mcp-market-search');
  const st = mcpMarketState();
  st.query = input ? String(input.value || '') : '';
  renderMcpMarket();
}

function mcpMarketClearSearch() {
  const input = document.getElementById('mcp-market-search');
  if (input) input.value = '';
  mcpMarketApplyFilter();
  if (input && input.focus) input.focus();
}

async function mcpMarketSearchMore(cursor) {
  const params = new URLSearchParams();
  params.set('q', mcpMarketState().query);
  params.set('limit', '100');
  if (cursor) params.set('cursor', cursor);
  return fetchJson('/api/mcp-market/search?' + params.toString());
}

async function mcpMarketLoad(query, opts = {}) {
  const st = mcpMarketState();
  const q = query === undefined ? st.query : query;
  st.query = String(q || '');
  const params = new URLSearchParams();
  if (opts.refresh) params.set('refresh', '1');
  if (!st.loaded) marketSetNote('mcp-market-status', 'Reading the marketplace list...');
  try {
    const res = await fetchJson('/api/mcp-market/list' + (params.toString() ? '?' + params.toString() : ''));
    st.all = Array.isArray(res.results) ? res.results : [];
    st.nextCursor = '';
    st.notice = res.notice || '';
    st.sources = res.sources || [];
    st.loaded = true;
    renderMcpMarket();
    return res;
  } catch (e) {
    st.loaded = true;
    st.notice = e.message || 'Could not reach the marketplace list. This computer\'s servers still work.';
    renderMcpMarket();
    return null;
  }
}

function mcpPrivateNote(text, isError = false) {
  marketSetNote('mcp-private-note', text, isError);
}

function renderMcpPrivateList() {
  const box = document.getElementById('mcp-private-list');
  if (!box) return;
  box.textContent = '';
  const rows = state.privateMcps || [];
  if (!rows.length) {
    box.append(el('p', { class: 'skills-empty' }, 'No private servers yet. Servers already set up in BubbaAI are listed in the server list above.'));
    return;
  }
  for (const p of rows) {
    const card = el('article', { class: 'market-card', role: 'listitem' });
    card.append(el('div', { class: 'market-card-head' },
      el('strong', {}, p.name || p.id),
      el('span', { class: 'market-tag never-upload' }, 'Never uploaded'),
      el('span', { class: 'market-tag' }, p.kind || 'private')));
    const bits = [];
    if (p.command) bits.push('Command: ' + p.command + ((p.args || []).length ? ' ' + p.args.join(' ') : ''));
    if (p.folder) bits.push('Folder: ' + p.folder);
    if (p.url) bits.push('URL: ' + p.url);
    card.append(el('p', { class: 'market-card-meta' }, bits.join(' · ') || 'No command, folder or URL.'));
    card.append(el('p', { class: 'market-card-meta' }, p.key_set
      ? ('Key or token: ' + (p.key_masked || '••••')) : 'No key or token saved.'));
    const del = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Delete private server');
    del.addEventListener('click', () => cwOpenConfirm({
      title: 'Delete private server ' + (p.name || p.id) + '?',
      text: 'Delete the private server "' + (p.name || p.id) + '"? This cannot be undone.',
      okLabel: 'Delete private server',
      onOk: async () => {
        try {
          const res = await fetchJson('/api/mcp-market/private/delete', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id: p.id })
          });
          state.privateMcps = Array.isArray(res.private) ? res.private : [];
          renderMcpPrivateList();
          mcpPrivateNote(res.note || 'Private server deleted.');
          showToast('Private server deleted.');
        } catch (e) { mcpPrivateNote(e.message || 'Could not delete the private server', true); }
      }
    }));
    card.append(el('div', { class: 'market-actions' }, del));
    box.append(card);
  }
}

async function loadMcpComputer() {
  try {
    const res = await fetchJson('/api/mcp-market/this-computer');
    state.privateMcps = Array.isArray(res.private) ? res.private : [];
    state.mcpComputerNote = res.note || '';
  } catch (e) {
    state.privateMcps = [];
  }
  renderMcpPrivateList();
}

function initMcpMarket() {
  bindMarketTabs('mcp', [
    ['mcp-tab-computer', 'mcp-panel-computer'],
    ['mcp-tab-market', 'mcp-panel-market']
  ]);
  const input = document.getElementById('mcp-market-search');
  const searchBtn = document.getElementById('mcp-market-search-btn');
  const clearBtn = document.getElementById('mcp-market-clear');
  const refreshBtn = document.getElementById('mcp-market-refresh');
  const moreBtn = document.getElementById('mcp-market-more');
  if (input) input.addEventListener('input', mcpMarketApplyFilter);
  if (searchBtn) searchBtn.addEventListener('click', mcpMarketApplyFilter);
  if (clearBtn) clearBtn.addEventListener('click', mcpMarketClearSearch);
  if (input) input.addEventListener('keydown', (ev) => {
    if (ev.key === 'Enter') { ev.preventDefault(); mcpMarketApplyFilter(); }
    else if (ev.key === 'Escape') { ev.preventDefault(); mcpMarketClearSearch(); }
  });
  if (refreshBtn) refreshBtn.addEventListener('click', () => mcpMarketLoad(input ? input.value : '', { refresh: true }));
  if (moreBtn) moreBtn.addEventListener('click', async () => {
    const st = mcpMarketState();
    if (!st.nextCursor) return;
    try {
      const res = await mcpMarketSearchMore(st.nextCursor);
      const rows = Array.isArray(res.results) ? res.results : [];
      const seen = new Set(st.all.map(x => x.id));
      for (const r of rows) {
        if (!seen.has(r.id)) { st.all.push(r); seen.add(r.id); }
      }
      st.nextCursor = res.next_cursor || '';
      renderMcpMarket();
    } catch (e) { marketSetNote('mcp-market-status', e.message || 'Could not load the next page.', true); }
  });
  const saveBtn = document.getElementById('mcp-private-save');
  if (saveBtn) saveBtn.addEventListener('click', async () => {
    const val = (id) => { const n = document.getElementById(id); return n ? String(n.value || '') : ''; };
    const body = {
      name: val('mcp-private-name'), command: val('mcp-private-command'),
      folder: val('mcp-private-folder'), url: val('mcp-private-url'),
      key: val('mcp-private-key')
    };
    try {
      const res = await fetchJson('/api/mcp-market/private', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
      });
      state.privateMcps = Array.isArray(res.private) ? res.private : [];
      renderMcpPrivateList();
      for (const id of ['mcp-private-name', 'mcp-private-command', 'mcp-private-folder', 'mcp-private-url', 'mcp-private-key']) {
        const n = document.getElementById(id);
        if (n) n.value = '';
      }
      mcpPrivateNote(res.note || 'Private server saved. It stays on this PC and is never uploaded.');
      showToast('Private server saved.');
    } catch (e) { mcpPrivateNote(e.message || 'Could not save the private server', true); }
  });
}

/* ---------------- Skills Marketplace ---------------- */

function skillsMarketState() {
  if (!state.skillsMarket) {
    state.skillsMarket = { query: '', skills: [], webSearch: null, downloaded: [], local: [], builtins: [], loaded: false, confirm: null };
  }
  return state.skillsMarket;
}

function skillsMarketWebUrl() {
  const st = skillsMarketState();
  const web = st.webSearch;
  if (!web || !web.url_template) return '';
  const q = encodeURIComponent(st.query || '');
  return String(web.url_template).replace('{query}', q);
}

function renderSkillsMarket() {
  const st = skillsMarketState();
  const box = document.getElementById('skills-market-results');
  const credit = document.getElementById('skills-market-credit');
  const webBtn = document.getElementById('skills-market-web');
  if (!box) return;
  box.textContent = '';
  const rows = marketFilterList(st.skills, st.query);
  const total = (st.skills || []).length;
  if (webBtn) webBtn.disabled = !(st.webSearch && st.webSearch.url_template);
  if (credit) {
    credit.textContent = st.webSearch
      ? 'Curated list shipped with this app. Licence and credit are shown on every card. ' +
        'Nothing is uploaded and nothing runs during download or save.'
      : 'The curated list file could not be read. The rest of the page still works.';
  }
  if (st.loaded) marketSetNote('skills-market-status', total ? marketCountText(rows.length, total) : 'No skills to show.');
  if (!rows.length) {
    box.append(el('p', { class: 'skills-empty' }, st.loaded ? 'No skills match that search.' : 'Reading the curated list...'));
  }
  for (const s of rows) box.append(skillsMarketCard(s));
  renderDownloadedSkills();
  renderLocalSkills();
  renderSkillsLlm();
}

function skillsMarketApplyFilter() {
  const input = document.getElementById('skills-market-search');
  const st = skillsMarketState();
  st.query = input ? String(input.value || '') : '';
  renderSkillsMarket();
  skillsLlmScheduleSearch(false);
}

function skillsMarketSearchNow() {
  const input = document.getElementById('skills-market-search');
  const st = skillsMarketState();
  st.query = input ? String(input.value || '') : '';
  renderSkillsMarket();
  skillsLlmScheduleSearch(true);
}

function skillsMarketClearSearch() {
  const input = document.getElementById('skills-market-search');
  if (input) input.value = '';
  skillsMarketApplyFilter();
  if (input && input.focus) input.focus();
}

function skillsMarketCard(s) {
  const card = el('article', { class: 'market-card', role: 'listitem' });
  const head = el('div', { class: 'market-card-head' },
    el('strong', {}, s.title || s.name),
    el('span', { class: 'market-tag' }, 'Licence: ' + (s.license || 'not stated')),
    s.has_code ? el('span', { class: 'market-tag warn' }, 'Has code, not saved') : el('span', { class: 'market-tag' }, 'Plain files only'));
  card.append(head);
  card.append(el('p', { class: 'market-card-desc' }, s.description || 'No description.'));
  card.append(el('p', { class: 'market-card-meta' }, 'Author: ' + (s.author || 'Not named')));
  card.append(el('p', { class: 'market-card-meta' }, 'Credit: ' + (s.credit || 'not stated')));
  if (s.requires) card.append(el('p', { class: 'market-card-meta' }, 'Needs: ' + s.requires));
  if ((s.tags || []).length) card.append(el('p', { class: 'market-card-meta' }, 'Tags: ' + s.tags.join(', ')));
  if ((s.files || []).length) {
    card.append(el('p', { class: 'market-card-meta' }, 'Files: ' + s.files.map(f => f.path).join(', ')));
  }
  const actions = el('div', { class: 'market-actions' });
  const sourceLink = () => el('a', { href: s.source_page, target: '_blank', rel: 'noopener noreferrer', class: 'btn btn-ghost btn-sm' }, 'Open the source page');
  if (s.has_code) {
    actions.append(sourceLink());
  } else {
    const dl = el('button', { type: 'button', class: 'btn btn-primary btn-sm' }, 'Download');
    dl.addEventListener('click', () => skillMarketDownload(s.id));
    actions.append(dl);
  }
  card.append(actions);
  card.append(el('p', { class: 'market-plain' }, 'Download saves plain files only. Nothing runs, and nothing leaves this PC until you open a link.'));
  return card;
}

function renderDownloadedSkills() {
  const box = document.getElementById('skills-downloaded-list');
  if (!box) return;
  box.textContent = '';
  const rows = skillsMarketState().downloaded || [];
  if (!rows.length) {
    box.append(el('p', { class: 'skills-empty' }, 'No downloaded skills yet. Open the Marketplace tab to download one.'));
    return;
  }
  for (const d of rows) {
    const card = el('article', { class: 'market-card', role: 'listitem' });
    const tags = [
      el('span', { class: 'market-tag never-upload' }, 'Saved on this PC'),
      el('span', { class: 'market-tag' }, 'Licence: ' + (d.license || 'not stated'))
    ];
    if ((d.warnings || []).length) tags.push(el('span', { class: 'market-tag warn' }, 'Warnings read'));
    card.append(el('div', { class: 'market-card-head' }, el('strong', {}, d.title || d.name || d.folder), ...tags));
    card.append(el('p', { class: 'market-card-desc' }, d.description || 'No description.'));
    card.append(el('p', { class: 'market-card-meta' },
      'Folder: ' + d.folder + ' · Author: ' + (d.author || '') + ' · ' + (d.file_count || 0) + ' file(s) · ' + fmtBytes(d.total_size || 0)));
    card.append(el('p', { class: 'market-card-meta' }, 'Credit: ' + (d.credit || '')));
    card.append(el('p', { class: 'market-card-meta market-hash' }, 'SHA-256: ' + (d.sha256 || '')));
    const del = el('button', { type: 'button', class: 'btn btn-ghost btn-xs' }, 'Delete downloaded skill');
    del.addEventListener('click', () => cwOpenConfirm({
      title: 'Delete downloaded skill ' + (d.name || d.folder) + '?',
      text: 'Delete the downloaded skill "' + (d.name || d.folder) + '"? Its folder and record are removed. Built-ins are unchanged. This cannot be undone.',
      okLabel: 'Delete downloaded skill',
      onOk: async () => {
        try {
          const res = await fetchJson('/api/skills-market/delete', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id: d.folder })
          });
          applySkillsCatalogue(res);
          marketSetNote('skills-market-status', res.note || 'Deleted downloaded skill.');
          showToast('Downloaded skill deleted.');
        } catch (e) { marketSetNote('skills-market-status', e.message || 'Could not delete the downloaded skill.', true); }
      }
    }));
    card.append(el('div', { class: 'market-actions' }, del));
    box.append(card);
  }
}

/* ---------------- SkillsLLM live source (pass 141g) ---------------- */

function skillsLlmState() {
  const st = skillsMarketState();
  if (!st.llm) {
    st.llm = { query: '', results: [], total: 0, notice: '', loaded: false, busy: false,
               cached: false, seq: 0, timer: null };
  }
  return st.llm;
}

function skillsLlmLinkOk(url, host) {
  const m = /^https:\/\/([A-Za-z0-9.-]+)(?::\d+)?(?:[/?#]|$)/.exec(String(url || ''));
  if (!m) return false;
  const h = m[1].toLowerCase();
  return h === host || h.endsWith('.' + host);
}

function skillsLlmCard(r) {
  const card = el('article', { class: 'market-card', role: 'listitem' });
  const stars = marketFormatNum(Number(r.stars) || 0);
  card.append(el('div', { class: 'market-card-head' },
    el('strong', {}, r.name || 'Skill'),
    el('span', { class: 'market-tag' }, 'SkillsLLM'),
    el('span', { class: 'market-tag' }, stars + ' stars')));
  card.append(el('p', { class: 'market-card-meta' }, 'Owner: ' + (r.owner || 'Not named')));
  card.append(el('p', { class: 'market-card-desc' }, r.description || 'No description.'));
  card.append(el('p', { class: 'market-card-meta' },
    'Stars: ' + stars + ' \u00b7 Category: ' + (r.category || 'not listed')));
  card.append(el('p', { class: 'market-card-meta' }, r.security_line || 'SkillsLLM catalog scan'));
  const listing = skillsLlmLinkOk(r.skillsllm_link, 'skillsllm.com') ? r.skillsllm_link : '';
  const repo = skillsLlmLinkOk(r.repo_link, 'github.com') ? r.repo_link : '';
  const actions = el('div', { class: 'market-actions' });
  if (listing) {
    actions.append(el('button', {
      type: 'button', class: 'btn btn-primary btn-sm skills-llm-listing',
      onclick: () => window.open(listing, '_blank', 'noopener')
    }, 'Open SkillsLLM listing'));
  } else {
    actions.append(el('button', { type: 'button', class: 'btn btn-ghost btn-sm', disabled: true }, 'No SkillsLLM listing'));
  }
  if (repo) {
    actions.append(el('button', {
      type: 'button', class: 'btn btn-ghost btn-sm skills-llm-repo',
      onclick: () => window.open(repo, '_blank', 'noopener')
    }, 'Open GitHub repo'));
  } else {
    actions.append(el('button', { type: 'button', class: 'btn btn-ghost btn-sm', disabled: true }, 'No GitHub repo listed'));
  }
  card.append(actions);
  card.append(el('p', { class: 'market-plain' }, 'You finish the install on the site. BubbaAI does not download, install or run remote skills from here.'));
  return card;
}

function renderSkillsLlm() {
  const box = document.getElementById('skills-llm-results');
  if (!box) return;
  const st = skillsMarketState();
  const llm = skillsLlmState();
  box.textContent = '';
  const q = String(st.query || '').replace(/\s+/g, ' ').trim();
  if (!q) {
    marketSetNote('skills-llm-status', 'Type a keyword to search SkillsLLM.');
    box.append(el('p', { class: 'skills-empty' }, 'SkillsLLM is a live public catalog of skills. Type in the search box to search it. Nothing is downloaded, installed or run from here.'));
    return;
  }
  if (llm.busy) {
    marketSetNote('skills-llm-status', 'Searching SkillsLLM...');
    box.append(el('p', { class: 'skills-empty' }, 'Searching SkillsLLM...'));
    return;
  }
  if (llm.notice) {
    marketSetNote('skills-llm-status', llm.notice, true);
    box.append(el('p', { class: 'skills-empty' }, 'The curated list above still works.'));
    return;
  }
  if (!llm.loaded || llm.query !== q) {
    marketSetNote('skills-llm-status', 'Waiting for SkillsLLM search...');
    return;
  }
  const rows = Array.isArray(llm.results) ? llm.results : [];
  marketSetNote('skills-llm-status', marketFormatNum(rows.length) + ' result(s).');
  if (!rows.length) {
    box.append(el('p', { class: 'skills-empty' }, 'No SkillsLLM results match that search.'));
    return;
  }
  for (const r of rows) box.append(skillsLlmCard(r));
}

async function skillsLlmLoad(query) {
  const box = document.getElementById('skills-llm-results');
  if (!box) return null;
  const llm = skillsLlmState();
  if (llm.timer) { clearTimeout(llm.timer); llm.timer = null; }
  const q = String(query || '').replace(/\s+/g, ' ').trim();
  if (!q) {
    llm.seq += 1;
    llm.query = ''; llm.results = []; llm.total = 0; llm.notice = '';
    llm.loaded = false; llm.busy = false; llm.cached = false;
    renderSkillsLlm();
    return null;
  }
  llm.seq += 1;
  const seq = llm.seq;
  llm.query = q; llm.busy = true; llm.notice = ''; llm.results = []; llm.total = 0;
  llm.loaded = false; llm.cached = false;
  renderSkillsLlm();
  try {
    const params = new URLSearchParams();
    params.set('q', q);
    params.set('limit', '20');
    const res = await fetchJson('/api/skills-market/llm-search?' + params.toString());
    if (seq !== llm.seq) return res;
    const rows = Array.isArray(res && res.results) ? res.results : [];
    llm.results = rows;
    llm.total = Number(res && res.total) || rows.length;
    llm.notice = (res && res.notice) || '';
    llm.cached = !!(res && res.cached);
    llm.loaded = true;
    llm.busy = false;
    renderSkillsLlm();
    return res;
  } catch (e) {
    if (seq !== llm.seq) return null;
    llm.results = [];
    llm.total = 0;
    llm.notice = (e && e.message) ? e.message : 'SkillsLLM is not reachable right now. The curated list still works.';
    llm.loaded = true;
    llm.busy = false;
    renderSkillsLlm();
    return null;
  }
}

function skillsLlmScheduleSearch(immediate) {
  const box = document.getElementById('skills-llm-results');
  if (!box) return;
  const st = skillsMarketState();
  const llm = skillsLlmState();
  if (llm.timer) { clearTimeout(llm.timer); llm.timer = null; }
  const q = String(st.query || '').replace(/\s+/g, ' ').trim();
  if (!q) {
    llm.seq += 1;
    llm.query = ''; llm.results = []; llm.total = 0; llm.notice = '';
    llm.loaded = false; llm.busy = false; llm.cached = false;
    renderSkillsLlm();
    return;
  }
  if (immediate) { skillsLlmLoad(q); return; }
  llm.seq += 1;
  const seq = llm.seq;
  llm.query = q; llm.results = []; llm.total = 0; llm.notice = '';
  llm.loaded = false; llm.busy = true; llm.cached = false;
  renderSkillsLlm();
  llm.timer = setTimeout(() => {
    llm.timer = null;
    if (seq === llm.seq) skillsLlmLoad(q);
  }, 350);
}

function renderLocalSkills() {
  const box = document.getElementById('skills-local-list');
  if (!box) return;
  box.textContent = '';
  const st = skillsMarketState();
  const rows = st.local || [];
  const builtinCount = (st.builtins || []).length;
  if (!rows.length) {
    box.append(el('p', { class: 'skills-empty' }, 'No local or private skills yet. Built-ins (' + builtinCount + ') stay separate.'));
    return;
  }
  for (const s of rows) {
    const card = el('article', { class: 'market-card', role: 'listitem' });
    card.append(el('div', { class: 'market-card-head' },
      el('strong', {}, s.name || s.id),
      el('span', { class: 'market-tag never-upload' }, 'Never uploaded'),
      el('span', { class: 'market-tag' + (s.enabled === false ? ' warn' : '') }, s.enabled === false ? 'Off' : 'On')));
    card.append(el('p', { class: 'market-card-desc' }, s.description || ''));
    card.append(el('p', { class: 'market-card-meta' }, '/' + s.id + ' · ' + (s.path || '')));
    box.append(card);
  }
  box.append(el('p', { class: 'footnote' }, 'Built-ins (' + builtinCount + ') are listed in the skill list above and are never changed by a download.'));
}

function applySkillsCatalogue(res) {
  const st = skillsMarketState();
  if (!res || typeof res !== 'object') return;
  st.skills = Array.isArray(res.skills) ? res.skills : [];
  st.webSearch = res.web_search || null;
  st.downloaded = Array.isArray(res.downloaded) ? res.downloaded : [];
  const tc = res.this_computer || {};
  st.local = Array.isArray(tc.local) ? tc.local : [];
  st.builtins = Array.isArray(tc.builtins) ? tc.builtins : [];
  if (st.downloaded.length === 0 && Array.isArray(tc.downloaded) && tc.downloaded.length) st.downloaded = tc.downloaded;
  st.loaded = true;
  renderSkillsMarket();
}

async function loadSkillsCatalogue(query) {
  const st = skillsMarketState();
  if (query !== undefined) st.query = String(query || '');
  try {
    const res = await fetchJson('/api/skills-market/catalogue?q=');
    applySkillsCatalogue(res);
    if (res.note) marketSetNote('skills-market-status', res.note, true);
  } catch (e) {
    st.loaded = true;
    renderSkillsMarket();
    marketSetNote('skills-market-status', e.message || 'Could not read the curated skill list.', true);
  }
}

async function skillMarketDownload(id) {
  marketSetNote('skills-market-status', 'Reading the skill and checking every file...');
  try {
    const res = await fetchJson('/api/skills-market/prepare', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id })
    });
    if (res && res.blocked) {
      marketSetNote('skills-market-status', res.message || 'Has code, not saved.', true);
      return;
    }
    if (res && res.ok && res.confirm) {
      marketSetNote('skills-market-status', 'Check the confirm screen. Nothing is saved yet.');
      skillConfirmOpen(res.confirm);
    }
  } catch (e) {
    marketSetNote('skills-market-status', e.message || 'Could not download the skill.', true);
  }
}

function skillConfirmUpdateSave() {
  const st = skillsMarketState();
  const c = st.confirm;
  const save = document.getElementById('skill-confirm-save');
  const ack = document.getElementById('skill-confirm-ack');
  if (!save) return;
  save.disabled = !c || (!!c.needs_ack && !(ack && ack.checked));
}

function skillConfirmOpen(c) {
  const st = skillsMarketState();
  st.confirm = c;
  const set = (id, text) => { const n = document.getElementById(id); if (n) n.textContent = text == null ? '' : String(text); };
  set('skill-confirm-name', c.name + (c.folder && c.folder !== c.name ? ' (folder ' + c.folder + ')' : ''));
  set('skill-confirm-author', c.author || 'Not named');
  set('skill-confirm-license', (c.license || 'not stated') + (c.license_meta && c.license_meta !== c.license ? ' (SKILL.md says ' + c.license_meta + ')' : ''));
  set('skill-confirm-credit', c.credit || 'Not stated');
  set('skill-confirm-version', [c.version, c.commit ? 'commit ' + c.commit : ''].filter(Boolean).join(' · '));
  set('skill-confirm-date', c.download_date || '');
  set('skill-confirm-desc', c.description || '');
  if (c.compatibility) {
    const desc = document.getElementById('skill-confirm-desc');
    if (desc) desc.textContent = (desc.textContent || '') + ' · Compatibility: ' + c.compatibility;
  }
  const src = document.getElementById('skill-confirm-source');
  if (src) {
    src.textContent = '';
    if (c.source_page) src.append(el('a', { href: c.source_page, target: '_blank', rel: 'noopener noreferrer' }, c.source_page));
  }
  set('skill-confirm-types', (c.types || []).join(', ') + ' · ' + (c.file_count || 0) + ' file(s) · ' + fmtBytes(c.total_size || 0));
  const filesBox = document.getElementById('skill-confirm-files');
  if (filesBox) {
    filesBox.textContent = '';
    for (const f of (c.files || [])) {
      const row = el('div', { class: 'skill-confirm-file' },
        el('strong', {}, f.path),
        el('span', { class: 'skill-confirm-file-meta' }, (f.type || '') + ' · ' + fmtBytes(f.size || 0)),
        el('code', { class: 'skill-confirm-file-hash' }, 'SHA-256 ' + (f.sha256 || '')));
      filesBox.append(row);
    }
  }
  set('skill-confirm-hash', 'SHA-256 of the downloaded files: ' + (c.sha256 || ''));
  const wrap = document.getElementById('skill-confirm-warnings-wrap');
  const list = document.getElementById('skill-confirm-warnings');
  const ack = document.getElementById('skill-confirm-ack');
  if (list) {
    list.textContent = '';
    for (const w of (c.warnings || [])) list.append(el('li', {}, w.message || w.code || 'Warning'));
  }
  if (wrap) wrap.hidden = !(c.warnings || []).length;
  if (ack) ack.checked = false;
  set('skill-confirm-status', c.needs_ack ? 'Warnings need a second click: tick the box and then press Save.' : 'Press Save to keep these files in Downloaded skills.');
  skillConfirmUpdateSave();
  const dlg = document.getElementById('skill-confirm-dialog');
  if (dlg && typeof dlg.showModal === 'function') {
    if (!dlg.open) dlg.showModal();
  }
}

function skillConfirmClose() {
  const dlg = document.getElementById('skill-confirm-dialog');
  if (dlg && dlg.open && typeof dlg.close === 'function') dlg.close();
  skillsMarketState().confirm = null;
}

function initSkillsMarket() {
  bindMarketTabs('skills', [
    ['skills-tab-computer', 'skills-panel-computer'],
    ['skills-tab-market', 'skills-panel-market']
  ]);
  const input = document.getElementById('skills-market-search');
  const searchBtn = document.getElementById('skills-market-search-btn');
  const clearBtn = document.getElementById('skills-market-clear');
  const webBtn = document.getElementById('skills-market-web');
  if (input) input.addEventListener('input', skillsMarketApplyFilter);
  if (searchBtn) searchBtn.addEventListener('click', skillsMarketSearchNow);
  if (clearBtn) clearBtn.addEventListener('click', skillsMarketClearSearch);
  if (input) input.addEventListener('keydown', (ev) => {
    if (ev.key === 'Enter') { ev.preventDefault(); skillsMarketSearchNow(); }
    else if (ev.key === 'Escape') { ev.preventDefault(); skillsMarketClearSearch(); }
  });
  if (webBtn) webBtn.addEventListener('click', () => {
    const url = skillsMarketWebUrl();
    if (url) window.open(url, '_blank', 'noopener');
  });
  const ack = document.getElementById('skill-confirm-ack');
  if (ack) ack.addEventListener('change', skillConfirmUpdateSave);
  const saveBtn = document.getElementById('skill-confirm-save');
  if (saveBtn) saveBtn.addEventListener('click', async () => {
    const st = skillsMarketState();
    if (!st.confirm) return;
    const ackBox = document.getElementById('skill-confirm-ack');
    const body = { token: st.confirm.token, warnings_ack: !!(ackBox && ackBox.checked) };
    try {
      const res = await fetchJson('/api/skills-market/save', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
      });
      skillConfirmClose();
      applySkillsCatalogue(res);
      marketSetNote('skills-market-status', res.note || 'Skill saved.');
      showToast('Skill saved to Downloaded skills.');
      const st2 = skillsMarketState();
      const q = document.getElementById('skills-market-search');
      if (q && st2.query === '' && q.value) st2.query = q.value;
    } catch (e) {
      marketSetNote('skill-confirm-status', e.message || 'Could not save the skill.', true);
    }
  });
  const cancelBtn = document.getElementById('skill-confirm-cancel');
  if (cancelBtn) cancelBtn.addEventListener('click', async () => {
    const st = skillsMarketState();
    const token = st.confirm ? st.confirm.token : '';
    skillConfirmClose();
    if (token) {
      try {
        await fetchJson('/api/skills-market/discard', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token })
        });
      } catch (e) { /* nothing was saved */ }
    }
    marketSetNote('skills-market-status', 'Nothing was saved.');
  });
  renderSkillsMarket();
}

async function marketInit() {
  initMcpMarket();
  initSkillsMarket();
  await mcpMarketLoad('', {});
  await loadMcpComputer();
  await loadSkillsCatalogue('');
}

document.addEventListener('DOMContentLoaded', marketInit);
