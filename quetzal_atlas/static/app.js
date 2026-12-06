/* Quetzal Atlas — Midnight Neon Prism Frontend */

const state = {
  save: null,
  pokedex: [],
  typeColors: {},
  dexCat: 'all',
  dexStatus: 'all',
  selectedNat: null,
  selectedFormId: null,
  trainers: null,
  trStatus: 'all',
  items: [],
  mechanics: null,
  mechSub: 'gimmicks',
  mapData: null,
  mapRegion: 'Hoenn',
  saveSub: 'party',
  catalogs: null,
};

const GEN_BOUNDS = {
  1: [1, 151], 2: [152, 251], 3: [252, 386], 4: [387, 493], 5: [494, 649],
  6: [650, 721], 7: [722, 809], 8: [810, 905], 9: [906, 1025], 10: [1026, 1034],
};

const STAT_COLORS = {
  hp: '#22c55e', atk: '#ef4444', def: '#f59e0b',
  spa: '#3b82f6', spd: '#a855f7', spe: '#06b6d4',
};

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function typePill(t) {
  if (!t || t === 'None') return '';
  const bg = state.typeColors[t] || '#475569';
  return `<span class="type-pill" style="background:${bg}">${esc(t)}</span>`;
}

function getDexStatus(nat) {
  const sv = state.save;
  if (!sv) return { label: 'MISSING', cls: 'st-missing' };
  if (sv.party_nats.includes(nat)) return { label: 'IN PARTY', cls: 'st-party' };
  if (sv.box_nats.includes(nat)) return { label: 'IN BOX', cls: 'st-box' };
  if (sv.nat_caught.includes(nat)) return { label: 'CAUGHT', cls: 'st-caught' };
  if (sv.nat_seen.includes(nat)) return { label: 'SEEN', cls: 'st-seen' };
  return { label: 'MISSING', cls: 'st-missing' };
}

async function fetchJson(url, opts) {
  const r = await fetch(url, opts);
  return r.json();
}

function updateTelemetry() {
  const sv = state.save;
  if (!sv) return;
  document.getElementById('tele-player').textContent = `Trainer: ${sv.player_name}`;
  const pct = Math.round((sv.nat_caught.length / 1034) * 100);
  document.getElementById('tele-dex').textContent = `Dex: ${sv.nat_caught.length}/1034 (${pct}%)`;
  document.getElementById('tele-eggs').textContent = `Eggs: ${sv.eggs_hatched}`;
  document.getElementById('tele-megas').textContent = `Megas: ${sv.megas_unlocked}/99`;
}

// ── Navigation ─────────────────────────────────────────────────────────────
document.getElementById('nav-tabs').addEventListener('click', (e) => {
  const btn = e.target.closest('.nav-btn');
  if (!btn) return;
  const tab = btn.dataset.tab;
  document.querySelectorAll('.nav-btn').forEach((b) => b.classList.toggle('active', b === btn));
  document.querySelectorAll('.tab-panel').forEach((p) => p.classList.toggle('active', p.id === `tab-${tab}`));
  if (tab === 'trainers' && !state.trainers) loadTrainers();
  if (tab === 'items' && !state.items.length) loadItems();
  if (tab === 'mechanics' && !state.mechanics) loadMechanics();
  if (tab === 'map') loadMap();
  if (tab === 'save') loadSaveTab();
});

document.getElementById('btn-refresh-save').addEventListener('click', async () => {
  state.save = await fetchJson('/api/save');
  updateTelemetry();
  renderPokedexList();
  if (state.trainers) renderTrainers();
  if (state.mechanics) renderMechanics();
  if (document.getElementById('tab-save').classList.contains('active')) renderSaveSub();
});

// ── 1. POKÉDEX ─────────────────────────────────────────────────────────────
async function loadPokedex() {
  const data = await fetchJson('/api/pokedex');
  state.pokedex = data.entries;
  state.typeColors = data.type_colors || {};

  const typeSel = document.getElementById('dex-type');
  Object.keys(state.typeColors).forEach((t) => {
    if (t !== 'Stellar') {
      const o = document.createElement('option');
      o.value = t.toLowerCase();
      o.textContent = t;
      typeSel.appendChild(o);
    }
  });
  renderPokedexList();
}

function renderPokedexList() {
  const q = document.getElementById('dex-search').value.trim().toLowerCase();
  const gen = document.getElementById('dex-gen').value;
  const typ = document.getElementById('dex-type').value;
  const sv = state.save;

  const filtered = state.pokedex.filter((e) => {
    if (state.dexCat === 'normal' && (e.is_legendary || e.is_mega)) return false;
    if (state.dexCat === 'legendary' && !e.is_legendary) return false;
    if (state.dexCat === 'mega' && !e.is_mega) return false;

    const st = getDexStatus(e.nat);
    if (state.dexStatus === 'missing' && st.label !== 'MISSING' && st.label !== 'SEEN') return false;
    if (state.dexStatus === 'held' && st.label !== 'IN PARTY' && st.label !== 'IN BOX') return false;
    if (state.dexStatus === 'caught' && (!sv || !sv.nat_caught.includes(e.nat))) return false;

    if (gen !== 'all') {
      const [lo, hi] = GEN_BOUNDS[gen] || [0, 9999];
      if (e.nat < lo || e.nat > hi) return false;
    }
    if (typ !== 'all') {
      const hasType = e.forms.some((f) => f.type1.toLowerCase() === typ || f.type2.toLowerCase() === typ);
      if (!hasType) return false;
    }
    if (q) {
      const blob = `${e.nat} #${String(e.nat).padStart(4, '0')} ${e.name} ${e.type1} ${e.type2} ${e.locations.join(' ')}`.toLowerCase();
      if (!blob.includes(q)) return false;
    }
    return true;
  });

  document.getElementById('dex-count').textContent = `Showing ${filtered.length} of ${state.pokedex.length} Pokémon`;
  const listEl = document.getElementById('dex-list');
  const slice = filtered.slice(0, 300);
  listEl.innerHTML = slice.map((e) => {
    const st = getDexStatus(e.nat);
    const sel = e.nat === state.selectedNat ? 'selected' : '';
    const locTxt = e.locations[0] || 'Evolve / Special';
    return `
      <div class="dex-row ${sel}" data-nat="${e.nat}">
        <img class="pixel-sprite" src="/assets/sprites/${e.sprite_id}.png" width="40" height="40" alt="" />
        <div class="dex-row-info">
          <div class="dex-row-name">#${String(e.nat).padStart(4, '0')} ${esc(e.name)}</div>
          <div class="type-row">${typePill(e.type1)}${e.type2 !== e.type1 ? typePill(e.type2) : ''}</div>
          <div class="dex-row-loc">${esc(locTxt)}</div>
        </div>
        <span class="status-badge ${st.cls}">${st.label}</span>
      </div>`;
  }).join('');

  if (!state.selectedNat && filtered.length) {
    selectPokedexEntry(filtered[0].nat, filtered[0].forms[0].id);
  }
}

async function selectPokedexEntry(nat, formId) {
  const entry = state.pokedex.find((x) => x.nat === nat);
  if (!entry) return;
  state.selectedNat = nat;
  const form = entry.forms.find((f) => f.id === formId) || entry.forms[0];
  state.selectedFormId = form.id;

  document.querySelectorAll('#dex-list .dex-row').forEach((el) => {
    el.classList.toggle('selected', Number(el.dataset.nat) === nat);
  });

  const st = getDexStatus(nat);
  const held = (state.save && state.save.held_locs[String(nat)]) || [];
  const detail = await fetchJson(`/api/species/${form.id}`);
  const setFlags = new Set((state.save && state.save.set_flags) || []);

  const formsHtml = entry.forms.length > 1
    ? `<div class="form-chips">${entry.forms.map((f) => `
        <button class="form-chip ${f.id === form.id ? 'active' : ''}" onclick="selectPokedexEntry(${nat}, ${f.id})">
          <img class="pixel-sprite" src="/assets/sprites/${f.sprite_id}.png" width="20" height="20" />
          ${esc(f.label)}
        </button>`).join('')}</div>`
    : '';

  const legHtml = entry.legendary ? `
    <div class="panel-card" style="border-left:3px solid var(--amber)">
      <div style="font-weight:800;color:var(--amber);margin-bottom:6px">Legendary Encounter · ${esc(entry.legendary.generation)} (${esc(entry.legendary.level)})</div>
      <div style="color:var(--cyan);font-size:13px;font-weight:600">Location: ${esc(entry.legendary.location)}</div>
      <div style="margin-top:4px;font-size:12px">Requirements: ${esc(entry.legendary.requirements)}</div>
    </div>` : '';

  const megaHtml = entry.megas.length ? entry.megas.map((mg) => {
    const unlocked = setFlags.has(mg.flag_id);
    return `
      <div class="panel-card" style="border-left:3px solid var(--pink)">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <b style="color:var(--pink)">Permanent Mega · ${esc(mg.display_name)}</b>
          <span class="status-badge ${unlocked ? 'st-box' : 'st-missing'}">${unlocked ? 'UNLOCKED' : 'LOCKED'}</span>
        </div>
        <div style="color:var(--cyan);font-size:12px;margin-top:4px">Trial: ${esc(mg.map_name)} (5% Lv.100) → Artisan Cave Lv.50</div>
        <div style="color:#fcd34d;font-size:12px;margin-top:2px">Party: Lead ${esc(mg.base_name)} + all 6 party share ${esc(mg.type1)}/${esc(mg.type2)}</div>
      </div>`;
  }).join('') : '';

  const statsHtml = ['hp', 'atk', 'def', 'spa', 'spd', 'spe'].map((k) => {
    const v = form[k];
    const pct = Math.min(100, Math.round((v / 200) * 100));
    return `
      <div class="stat-row">
        <span style="color:var(--muted);text-transform:uppercase">${k}</span>
        <b>${v}</b>
        <div class="stat-track"><div class="stat-fill" style="width:${pct}%;background:${STAT_COLORS[k]}"></div></div>
      </div>`;
  }).join('');

  const evosHtml = detail.evolutions.length ? `
    <div class="panel-card">
      <b style="color:var(--peach)">Evolutions</b>
      <div class="form-chips" style="margin-top:8px">${detail.evolutions.map((ev) => `
        <span class="form-chip">${esc(ev.pokemon_name)} → ${esc(ev.target_name)} (${esc(ev.method_desc)})</span>`).join('')}
      </div>
    </div>` : '';

  const locsHtml = `
    <div class="panel-card">
      <b style="color:var(--cyan)">Where to Find</b>
      <div style="margin-top:6px;font-size:12px;line-height:1.6">
        ${entry.locations.length ? entry.locations.map((l) => `<div>• ${esc(l)}</div>`).join('') : '<span style="color:var(--muted)">Evolve from pre-evolution or special event.</span>'}
      </div>
    </div>`;

  document.getElementById('dex-detail').innerHTML = `
    <div class="panel-card hero-card">
      <div class="hero-sprite-box">
        <img class="pixel-sprite" src="/assets/sprites/${form.sprite_id}.png" width="72" height="72" alt="" />
      </div>
      <div style="flex:1">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <h2 style="font-size:22px">#${String(nat).padStart(4, '0')} ${esc(entry.name)} ${form.label !== 'Standard' ? '· ' + esc(form.label) : ''}</h2>
          <span class="status-badge ${st.cls}">${st.label}</span>
        </div>
        <div class="type-row" style="margin-top:6px">${typePill(form.type1)}${form.type2 !== form.type1 ? typePill(form.type2) : ''}</div>
        ${held.length ? `<div style="font-size:12px;color:#34d399;margin-top:6px">Held in: ${esc(held.join(' · '))}</div>` : ''}
        ${formsHtml}
      </div>
    </div>
    ${legHtml}
    ${megaHtml}
    ${locsHtml}
    <div class="panel-card">
      <div style="display:flex;justify-content:space-between;margin-bottom:6px">
        <b style="color:var(--peach)">Base Stats (BST ${form.bst})</b>
        <span style="font-size:12px;color:var(--muted)">Abilities: ${esc(form.abilities)}${form.hidden_ability && form.hidden_ability !== 'None' ? ' · HA: ' + esc(form.hidden_ability) : ''}</span>
      </div>
      ${statsHtml}
    </div>
    ${evosHtml}`;
}

document.getElementById('dex-search').addEventListener('input', renderPokedexList);
document.getElementById('dex-gen').addEventListener('change', renderPokedexList);
document.getElementById('dex-type').addEventListener('change', renderPokedexList);
document.getElementById('dex-cat-pills').addEventListener('click', (e) => {
  const b = e.target.closest('.pill');
  if (!b) return;
  state.dexCat = b.dataset.cat;
  document.querySelectorAll('#dex-cat-pills .pill').forEach((p) => p.classList.toggle('active', p === b));
  renderPokedexList();
});
document.getElementById('dex-status-pills').addEventListener('click', (e) => {
  const b = e.target.closest('.pill');
  if (!b) return;
  state.dexStatus = b.dataset.st;
  document.querySelectorAll('#dex-status-pills .pill').forEach((p) => p.classList.toggle('active', p === b));
  renderPokedexList();
});
document.getElementById('dex-list').addEventListener('click', (e) => {
  const row = e.target.closest('.dex-row');
  if (row) selectPokedexEntry(Number(row.dataset.nat));
});

// ── 2. TRAINERS ────────────────────────────────────────────────────────────
async function loadTrainers() {
  state.trainers = await fetchJson('/api/trainers');
  renderTrainers();
}

function renderTrainers() {
  if (!state.trainers) return;
  const q = document.getElementById('tr-search').value.trim().toLowerCase();
  const defeatedSet = new Set((state.save && state.save.defeated_trainers) || []);

  const filtered = state.trainers.special_trainers.filter((t) => {
    const isDef = t.trainer_id != null && defeatedSet.has(t.trainer_id);
    if (state.trStatus === 'defeated' && !isDef) return false;
    if (state.trStatus === 'undefeated' && isDef) return false;
    if (q) {
      const blob = `${t.title} ${t.location} ${t.reward} ${t.team.map((m) => m.name).join(' ')}`.toLowerCase();
      if (!blob.includes(q)) return false;
    }
    return true;
  });

  document.getElementById('tr-count').textContent = `${filtered.length} Special Trainers`;
  document.getElementById('tr-grid').innerHTML = filtered.map((t) => {
    const isDef = t.trainer_id != null && defeatedSet.has(t.trainer_id);
    const badge = t.trainer_id != null
      ? `<span class="status-badge ${isDef ? 'st-defeated' : 'st-undefeated'}">${isDef ? 'DEFEATED' : 'UNDEFEATED'}</span>`
      : '';
    const avatarSrc = t.npc_gfx_id != null
      ? `/assets/npc_sprites/${t.npc_gfx_id}.png`
      : (t.sprite_id ? `/assets/sprites/${t.sprite_id}.png` : '/assets/item_sprites/1.png');
    return `
      <div class="trainer-card">
        <div style="display:flex;align-items:center;gap:10px">
          <img class="pixel-sprite" src="${avatarSrc}" width="36" height="36" />
          <div style="flex:1">
            <div style="font-weight:800;font-size:14px">${esc(t.title)}</div>
            <div style="font-size:11px;color:var(--cyan)">${esc(t.location || 'Hoenn / Special')}</div>
          </div>
          ${badge}
        </div>
        ${t.reward ? `<div style="font-size:12px;color:#34d399;font-weight:700">Drop / Reward: ${esc(t.reward)}</div>` : ''}
        <div class="team-strip">
          ${t.team.map((m) => `
            <div class="team-slot">
              <img class="pixel-sprite" src="/assets/sprites/${m.sprite_id}.png" width="26" height="26" />
              <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(m.name)}</span>
            </div>`).join('')}
        </div>
      </div>`;
  }).join('');
}

document.getElementById('tr-search').addEventListener('input', renderTrainers);
document.getElementById('tr-status-pills').addEventListener('click', (e) => {
  const b = e.target.closest('.pill');
  if (!b) return;
  state.trStatus = b.dataset.st;
  document.querySelectorAll('#tr-status-pills .pill').forEach((p) => p.classList.toggle('active', p === b));
  renderTrainers();
});

// ── 3. ITEMS ───────────────────────────────────────────────────────────────
async function loadItems() {
  const data = await fetchJson('/api/items');
  state.items = data.items;
  const cats = ['All', ...new Set(state.items.map((i) => i.category))];
  const sel = document.getElementById('item-cat');
  sel.innerHTML = cats.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
  renderItems();
}

function renderItems() {
  const q = document.getElementById('item-search').value.trim().toLowerCase();
  const cat = document.getElementById('item-cat').value || 'All';
  const obtOnly = document.getElementById('item-obtain-only').checked;

  const filtered = state.items.filter((i) => {
    if (cat !== 'All' && i.category !== cat) return false;
    if (obtOnly && !i.obtain.length) return false;
    if (q) {
      const blob = `${i.id} ${i.name} ${i.category} ${i.obtain.join(' ')}`.toLowerCase();
      if (!blob.includes(q)) return false;
    }
    return true;
  });

  document.getElementById('item-count').textContent = `${filtered.length} items`;
  document.getElementById('item-grid').innerHTML = filtered.slice(0, 240).map((i) => `
    <div class="item-card">
      <div style="display:flex;align-items:center;gap:10px">
        <div style="width:36px;height:36px;border-radius:8px;background:#0a0e18;border:1px solid var(--border);display:grid;place-items:center">
          <img class="pixel-sprite" src="/assets/item_sprites/${i.sprite_id}.png" width="28" height="28" />
        </div>
        <div style="flex:1">
          <div style="font-weight:700;font-size:13px">${esc(i.name)}</div>
          <div style="font-size:11px;color:var(--muted)">#${i.id} · ${esc(i.category)}</div>
        </div>
      </div>
      <div style="font-size:11px;color:var(--cyan);line-height:1.5">
        ${i.obtain.length ? i.obtain.slice(0, 4).map((o) => `<div>• ${esc(o)}</div>`).join('') : '<span style="color:var(--muted)">Standard Bag / Cheat Menu / Mart item</span>'}
      </div>
    </div>`).join('');
}

document.getElementById('item-search').addEventListener('input', renderItems);
document.getElementById('item-cat').addEventListener('change', renderItems);
document.getElementById('item-obtain-only').addEventListener('change', renderItems);

// ── 4. MECHANICS ───────────────────────────────────────────────────────────
async function loadMechanics() {
  state.mechanics = await fetchJson('/api/mechanics');
  renderMechanics();
}

function renderMechanics() {
  if (!state.mechanics) return;
  const q = document.getElementById('mech-search').value.trim().toLowerCase();
  const el = document.getElementById('mech-content');
  const setFlags = new Set((state.save && state.save.set_flags) || []);

  if (state.mechSub === 'gimmicks' || state.mechSub === 'modes') {
    const targetSec = state.mechSub === 'gimmicks' ? 'Mechanics' : 'Game Modes';
    const cards = state.mechanics.cards.filter((c) => c.section === targetSec && (!q || c.search_blob.includes(q)));
    el.innerHTML = `<div class="mech-grid">${cards.map((c) => `
      <div class="mech-card" style="border-left:3px solid ${state.mechSub === 'gimmicks' ? 'var(--violet)' : 'var(--cyan)'}">
        <div style="display:flex;align-items:center;gap:10px">
          ${c.sprite_id ? `<img class="pixel-sprite" src="/assets/sprites/${c.sprite_id}.png" width="40" height="40" />` : ''}
          <div>
            <div style="font-weight:800;font-size:15px;color:var(--peach)">${esc(c.title)}</div>
            <div style="font-size:11px;color:var(--muted)">${esc(c.preview)}</div>
          </div>
        </div>
        ${(c.sections || []).map((s) => `
          <div style="background:#0a0e18;border:1px solid var(--border);border-radius:8px;padding:8px 10px;font-size:12px">
            <b style="color:var(--cyan)">${esc(s.heading)}</b>
            <div style="margin-top:4px;white-space:pre-line">${esc(s.body)}</div>
          </div>`).join('')}
      </div>`).join('')}</div>`;
  } else if (state.mechSub === 'megas') {
    const megas = state.mechanics.megas.filter((m) => !q || `${m.display_name} ${m.map_name} ${m.type1} ${m.type2}`.toLowerCase().includes(q));
    el.innerHTML = `<div class="mech-grid">${megas.map((m) => {
      const unlocked = setFlags.has(m.flag_id);
      return `
        <div class="mech-card" style="border-left:3px solid var(--pink)">
          <div style="display:flex;align-items:center;gap:10px">
            <img class="pixel-sprite" src="/assets/sprites/${m.sprite_id}.png" width="40" height="40" />
            <div style="flex:1">
              <div style="font-weight:800;font-size:14px">${esc(m.display_name)}</div>
              <div class="type-row">${typePill(m.type1)}${m.type2 !== m.type1 ? typePill(m.type2) : ''}</div>
            </div>
            <span class="status-badge ${unlocked ? 'st-box' : 'st-missing'}">${unlocked ? 'UNLOCKED' : 'LOCKED'}</span>
          </div>
          <div style="font-size:12px;color:var(--cyan)">Trial: ${esc(m.map_name)} (5% Lv.100) → Artisan Cave Lv.50</div>
          <div style="font-size:12px;color:#fcd34d">Party: Lead ${esc(m.base_name)} + all 6 share ${esc(m.type1)}/${esc(m.type2)}</div>
        </div>`;
    }).join('')}</div>`;
  } else if (state.mechSub === 'shiny') {
    el.innerHTML = `
      <div class="panel-card">
        <h3 style="color:var(--peach);margin-bottom:8px">ROM Shiny &amp; Radiant Odds (CreateMon @ 0x0809C28E)</h3>
        <p style="font-size:12px;color:var(--muted);margin-bottom:10px">Shiny (PID bit 8) and Radiant (PID bit 9) roll independently in CreateMon.</p>
        ${state.mechanics.shiny_odds.map((r) => `
          <div style="display:grid;grid-template-columns:140px 140px 140px;padding:6px 0;border-bottom:1px solid var(--border);font-size:13px">
            <b>${esc(r.tier)}</b><span style="color:#fcd34d">Shiny: ${esc(r.shiny)}</span><span style="color:#c4b5fd">Radiant: ${esc(r.radiant)}</span>
          </div>`).join('')}
      </div>`;
  } else if (state.mechSub === 'evos') {
    const evos = state.mechanics.special_evolutions.filter((e) => !q || `${e.pokemon_name} ${e.target_name} ${e.method_desc}`.toLowerCase().includes(q));
    el.innerHTML = `<div class="mech-grid">${evos.slice(0, 180).map((e) => `
      <div class="mech-card">
        <div style="display:flex;align-items:center;gap:10px">
          <img class="pixel-sprite" src="/assets/sprites/${e.from_sprite}.png" width="36" height="36" />
          <b>${esc(e.pokemon_name)}</b>
          <span style="color:var(--peach)">→</span>
          <img class="pixel-sprite" src="/assets/sprites/${e.to_sprite}.png" width="36" height="36" />
          <b>${esc(e.target_name)}</b>
        </div>
        <div style="font-size:12px;color:var(--cyan)">${esc(e.method_desc)}</div>
      </div>`).join('')}</div>`;
  }
}

document.getElementById('mech-sub-pills').addEventListener('click', (e) => {
  const b = e.target.closest('.pill');
  if (!b) return;
  state.mechSub = b.dataset.sub;
  document.querySelectorAll('#mech-sub-pills .pill').forEach((p) => p.classList.toggle('active', p === b));
  renderMechanics();
});
document.getElementById('mech-search').addEventListener('input', renderMechanics);

// ── 5. MAP ─────────────────────────────────────────────────────────────────
const mapView = { panX: 40, panY: 40, zoom: 2.0, placed: [], tiles: new Map(), dragging: false, lx: 0, ly: 0 };

async function loadMap() {
  if (!state.mapData) {
    state.mapData = await fetchJson('/api/map');
    buildMapScene();
  }
  drawMap();
}

function buildMapScene() {
  const reg = document.getElementById('map-region').value;
  const subset = state.mapData.maps.filter((m) => reg === 'All' || (m.region || 'Hoenn').toLowerCase() === reg.toLowerCase());
  const placed = [];
  let cx = 0, cy = 0, rowH = 0;
  subset.forEach((m) => {
    placed.push({ ...m, ox: cx, oy: cy });
    cx += m.w + 4;
    rowH = Math.max(rowH, m.h);
    if (cx > 260) { cx = 0; cy += rowH + 6; rowH = 0; }
    if (!mapView.tiles.has(m.tile_url)) {
      const img = new Image();
      img.onload = () => drawMap();
      img.src = m.tile_url;
      mapView.tiles.set(m.tile_url, img);
    }
  });
  mapView.placed = placed;
  mapView.panX = 30;
  mapView.panY = 30;
  mapView.zoom = 2.0;
}

function drawMap() {
  const canvas = document.getElementById('world-canvas');
  if (!canvas || !state.mapData) return;
  canvas.width = canvas.clientWidth;
  canvas.height = canvas.clientHeight;
  const ctx = canvas.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  ctx.fillStyle = '#0c1220';
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  const z = mapView.zoom, px = mapView.panX, py = mapView.panY;
  const q = document.getElementById('map-search').value.trim().toLowerCase();

  for (const m of mapView.placed) {
    const x = m.ox * z + px, y = m.oy * z + py, w = m.w * z, h = m.h * z;
    if (x + w < 0 || y + h < 0 || x > canvas.width || y > canvas.height) continue;
    const img = mapView.tiles.get(m.tile_url);
    if (img && img.complete && img.naturalWidth) ctx.drawImage(img, x, y, w, h);
    const match = q && m.name.toLowerCase().includes(q);
    ctx.strokeStyle = match ? '#f7b277' : 'rgba(255,255,255,0.14)';
    ctx.lineWidth = match ? 2.5 : 1;
    ctx.strokeRect(x, y, w, h);
    if (z >= 1.5) {
      ctx.fillStyle = match ? '#f7b277' : 'rgba(241,245,249,0.75)';
      ctx.font = 'bold 11px Inter, sans-serif';
      ctx.fillText(m.name, x + 4, y + 13);
    }
  }

  if (document.getElementById('map-chk-boss').checked) {
    const byKey = new Map(mapView.placed.map((m) => [`${m.mg}_${m.mn}`, m]));
    for (const bp of state.mapData.boss_pins) {
      const m = byKey.get(`${bp.mg}_${bp.mn}`);
      if (!m) continue;
      if (q && !bp.name.toLowerCase().includes(q) && !m.name.toLowerCase().includes(q)) continue;
      const bx = (m.ox + bp.x) * z + px, by = (m.oy + bp.y) * z + py;
      ctx.fillStyle = '#f59e0b';
      ctx.beginPath(); ctx.arc(bx, by, 5, 0, Math.PI * 2); ctx.fill();
    }
  }
}

const canvas = document.getElementById('world-canvas');
canvas.addEventListener('mousedown', (e) => { mapView.dragging = true; mapView.lx = e.clientX; mapView.ly = e.clientY; });
window.addEventListener('mouseup', () => { mapView.dragging = false; });
window.addEventListener('mousemove', (e) => {
  if (!mapView.dragging) return;
  mapView.panX += e.clientX - mapView.lx;
  mapView.panY += e.clientY - mapView.ly;
  mapView.lx = e.clientX; mapView.ly = e.clientY;
  drawMap();
});
canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  const factor = e.deltaY < 0 ? 1.18 : 0.85;
  mapView.zoom = Math.max(0.5, Math.min(18, mapView.zoom * factor));
  drawMap();
});
canvas.addEventListener('click', (e) => {
  if (!state.mapData) return;
  const rect = canvas.getBoundingClientRect();
  const wx = (e.clientX - rect.left - mapView.panX) / mapView.zoom;
  const wy = (e.clientY - rect.top - mapView.panY) / mapView.zoom;
  const hit = mapView.placed.find((m) => wx >= m.ox && wx <= m.ox + m.w && wy >= m.oy && wy <= m.oy + m.h);
  const insp = document.getElementById('map-inspector');
  if (!hit) { insp.classList.add('hidden'); return; }
  const normName = (s) => String(s || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  const bosses = state.mapData.boss_pins.filter((b) => b.mg === hit.mg && b.mn === hit.mn);
  const balls = state.mapData.item_balls.filter((b) => normName(b.map_label) === normName(hit.name));
  insp.classList.remove('hidden');
  insp.innerHTML = `
    <div style="font-weight:800;font-size:15px;color:var(--peach)">${esc(hit.name)} (${hit.mg},${hit.mn})</div>
    <div style="font-size:11px;color:var(--muted);margin-bottom:8px">${esc(hit.region)} · ${hit.w}×${hit.h}</div>
    ${bosses.length ? `<div style="margin-bottom:8px"><b style="color:var(--amber)">Static / Legendaries:</b>${bosses.map((b) => `<div style="font-size:12px">• ${esc(b.name)} Lv.${b.level} @ (${b.x},${b.y})</div>`).join('')}</div>` : ''}
    ${balls.length ? `<div><b style="color:var(--emerald)">Item Balls:</b>${balls.map((b) => `<div style="font-size:12px">• ${esc(b.item_name)} ×${b.qty} @ (${b.x},${b.y})</div>`).join('')}</div>` : ''}`;
});
document.getElementById('map-region').addEventListener('change', () => { buildMapScene(); drawMap(); });
document.getElementById('map-search').addEventListener('input', () => {
  const q = document.getElementById('map-search').value.trim().toLowerCase();
  if (q) {
    const hit = mapView.placed.find((m) => m.name.toLowerCase().includes(q));
    if (hit) {
      mapView.zoom = 4.0;
      mapView.panX = canvas.clientWidth / 2 - (hit.ox + hit.w / 2) * mapView.zoom;
      mapView.panY = canvas.clientHeight / 2 - (hit.oy + hit.h / 2) * mapView.zoom;
    }
  }
  drawMap();
});
document.getElementById('map-chk-boss').addEventListener('change', drawMap);
document.getElementById('map-reset-btn').addEventListener('click', () => { buildMapScene(); drawMap(); });

// ── 6. SAVE EDITOR ─────────────────────────────────────────────────────────
async function loadSaveTab() {
  if (!state.catalogs) state.catalogs = await fetchJson('/api/catalogs');
  renderSaveSub();
}

function showSaveToast(msg) {
  const el = document.getElementById('save-toast');
  el.textContent = msg;
  setTimeout(() => { el.textContent = ''; }, 3000);
}

function renderSaveSub() {
  const sv = state.save;
  if (!sv) return;
  const el = document.getElementById('save-content');

  if (state.saveSub === 'party') {
    el.innerHTML = `<div class="mech-grid">${sv.party.map((m) => `
      <div class="panel-card">
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px">
          <img class="pixel-sprite" src="/assets/sprites/${m.sprite_id}.png" width="44" height="44" />
          <div>
            <b>Slot ${m.slot}: ${esc(m.name)}</b>
            <div style="font-size:11px;color:var(--muted)">Lv.${m.level} · ${esc(m.nature_name || '')} ${m.shiny ? '· ★ SHINY' : ''} ${m.radiant ? '· ✦ RADIANT' : ''}</div>
          </div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
          <label style="font-size:11px">Lv: <input class="input-box" style="width:60px" type="number" min="1" max="100" value="${m.level}" id="p-lv-${m.slot}" /></label>
          <label class="toggle-chip"><input type="checkbox" id="p-sh-${m.slot}" ${m.shiny ? 'checked' : ''} /> Shiny</label>
          <label class="toggle-chip"><input type="checkbox" id="p-rd-${m.slot}" ${m.radiant ? 'checked' : ''} /> Radiant</label>
          <button class="btn-primary" onclick="savePartySlot(${m.slot})">Save</button>
        </div>
      </div>`).join('')}</div>`;
  } else if (state.saveSub === 'bag') {
    el.innerHTML = `
      <div class="panel-card">
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px">
          <select class="select-box" id="bag-add-id">${state.catalogs.items.map((i) => `<option value="${i.id}">#${i.id} ${esc(i.name)}</option>`).join('')}</select>
          <input class="input-box" id="bag-add-qty" type="number" value="999" min="1" max="9999" style="width:80px" />
          <button class="btn-primary" onclick="addBagItem()">Add / Set Item</button>
        </div>
        <div class="item-grid">${sv.bag.slice(0, 80).map((b) => `
          <div class="item-card" style="flex-direction:row;align-items:center;justify-content:space-between">
            <div style="display:flex;align-items:center;gap:8px">
              <img class="pixel-sprite" src="/assets/item_sprites/${b.sprite_id || b.item_id}.png" width="24" height="24" />
              <span style="font-size:12px"><b>${esc(b.name)}</b> ×${b.qty}</span>
            </div>
            <button class="pill" onclick="setBagQty(${b.item_id}, 999)">Max</button>
          </div>`).join('')}</div>
      </div>`;
  } else if (state.saveSub === 'boxes') {
    el.innerHTML = `<div class="mech-grid">${sv.boxes.slice(0, 90).map((m) => `
      <div class="team-slot" style="padding:8px">
        <img class="pixel-sprite" src="/assets/sprites/${m.sprite_id}.png" width="32" height="32" />
        <div style="flex:1"><b>${esc(m.name)}</b> (Lv.${m.level})<div style="font-size:10px;color:var(--muted)">Box ${m.box} Slot ${m.slot}</div></div>
      </div>`).join('')}</div>`;
  } else if (state.saveSub === 'trainer') {
    el.innerHTML = `
      <div class="panel-card" style="max-width:520px;display:flex;flex-direction:column;gap:10px">
        <label style="font-size:12px">Player Name: <input class="input-box" id="tr-name-in" maxlength="7" value="${esc(sv.player_name)}" /></label>
        <label style="font-size:12px">Money: <input class="input-box" id="tr-money-in" type="number" min="0" max="9999999" value="${sv.money}" /></label>
        <div style="font-size:12px;color:var(--amber)">Eggs Hatched: <b>${sv.eggs_hatched}</b> · Megas Unlocked: <b>${sv.megas_unlocked}/99</b></div>
        <button class="btn-primary" onclick="saveTrainerInfo()">Save Trainer Info</button>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">
          <button class="pill" onclick="runSaveAction('heal_party', 'Healed Party!')">Heal Party</button>
          <button class="pill" onclick="runSaveAction('max_pp', 'Maxed Party PP!')">Max Party PP</button>
          <button class="pill" onclick="runSaveAction('unlock_all_megas', 'Unlocked All 99 Megas!')">Unlock All Megas</button>
          <button class="pill" onclick="runSaveAction('complete_natdex', 'Completed National Dex!')">Complete NatDex</button>
        </div>
      </div>`;
  }
}

async function runSaveAction(action, msg) {
  const res = await fetchJson('/api/save/action', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action }),
  });
  state.save = res.save; updateTelemetry(); renderSaveSub(); showSaveToast(msg);
}

async function savePartySlot(slot) {
  const level = Number(document.getElementById(`p-lv-${slot}`).value);
  const shiny = document.getElementById(`p-sh-${slot}`).checked;
  const radiant = document.getElementById(`p-rd-${slot}`).checked;
  const res = await fetchJson('/api/save/party', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ slot, level, shiny, radiant }),
  });
  state.save = res.save; updateTelemetry(); renderSaveSub(); showSaveToast(`Saved Party Slot ${slot}!`);
}

async function addBagItem() {
  const item_id = Number(document.getElementById('bag-add-id').value);
  const qty = Number(document.getElementById('bag-add-qty').value);
  await setBagQty(item_id, qty);
}

async function setBagQty(item_id, qty) {
  const res = await fetchJson('/api/save/bag', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ item_id, qty }),
  });
  state.save = res.save; updateTelemetry(); renderSaveSub(); showSaveToast(`Updated Item #${item_id}!`);
}

async function saveTrainerInfo() {
  const name = document.getElementById('tr-name-in').value;
  const money = Number(document.getElementById('tr-money-in').value);
  const res = await fetchJson('/api/save/trainer', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, money }),
  });
  state.save = res.save; updateTelemetry(); renderSaveSub(); showSaveToast('Saved Trainer Info!');
}

document.getElementById('save-sub-pills').addEventListener('click', (e) => {
  const b = e.target.closest('.pill');
  if (!b) return;
  state.saveSub = b.dataset.sub;
  document.querySelectorAll('#save-sub-pills .pill').forEach((p) => p.classList.toggle('active', p === b));
  renderSaveSub();
});

// Boot
(async () => {
  state.save = await fetchJson('/api/save');
  updateTelemetry();
  await loadPokedex();
})();
