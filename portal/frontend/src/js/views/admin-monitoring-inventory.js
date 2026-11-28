// Monitoring inventory: servers, switches and routers taken from the ITAM asset register (sites are the register's location codes), plus manual additions.
// Layout: a summary strip, one toolbar (search + filters left, add buttons right), a calm table (one line of readiness chips per asset, the On/Off switch,
// one Manage button), a bulk bar for selected rows, and a Manage window holding every per-asset action. Nothing here contacts a device; the register is only read.
import { get, send } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { int, when } from '../core/format.js';
import { toast } from '../ui/toast.js';
import { openModal } from '../ui/modal.js';
import { openDrawer } from '../ui/drawer.js';
import { checkOpt, errorBlock, kpiStrip, pageHead, panel } from './common.js';

const table = (heads, rows) => h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' }, h('thead', null, h('tr', null, heads.map((t) => h('th', { scope: 'col' }, t)))), h('tbody', null, rows)));
let fid = 0;       // the label is tied to its input so screen readers (and a click on the label) reach it
const field = (label, input, hint) => { const id = 'inv-f' + (++fid); input.id = id; return h('div', { class: 'frow' }, h('label', { class: 'flabel', for: id }, label), input, hint ? h('div', { class: 'hint' }, hint) : null); };
const inp = (v = '', props = {}) => h('input', { type: 'text', value: String(v ?? ''), ...props });
const sel = (opts, cur, blank) => h('select', null, blank ? h('option', { value: '' }, blank) : null, ...opts.map(([v, t]) => h('option', { value: v, selected: String(v) === String(cur ?? '') }, t)));
const TYPE = { PHYSICAL_SERVER: 'Physical server', VIRTUAL_MACHINE: 'Virtual machine', HYPERVISOR: 'Hyper-V host', NETWORK_DEVICE: 'Network device', STORAGE: 'Storage' };
const KIND = { SERVER: 'Server', SWITCH: 'Switch', ROUTER: 'Router', NETWORK: 'Network device', OTHER: 'Other' };
const ADAPTER = { windows: 'Windows (WinRM)', hyperv: 'Hyper-V (WinRM)', snmp: 'SNMP', icmp_tcp: 'Ping / TCP' };
const SHORT = { windows: 'Windows', hyperv: 'Hyper-V', snmp: 'SNMP', icmp_tcp: 'Ping' };
const CRED = { SNMP_V2C_COMMUNITY: 'SNMP community', WINRM_ACCOUNT: 'Windows read-only account' };
const SAFE = { community_unique: 'The community string is unique to this device (not "public", not shared)', readonly_view: 'The community is limited to a read-only view on the device',
  source_acl: 'The device only answers SNMP from the collector\'s address', mgmt_isolated: 'The device is on an isolated management network (SNMPv2c is clear text)' };
const STATUS = [['on', 'Monitoring on'], ['off', 'Monitoring off'], ['setup', 'Needs setup'], ['register', 'Differs from register'], ['retired', 'Retired']];
const PAGE = 50;

export function mountMonitoringInventory(root) {
  let dead = false, grants = [], inv = null, page = 0, managing = null, drawer = null;
  const f = { q: '', site: '', kind: '', status: '' };
  const picked = new Set();
  const can = (g) => grants.includes(g);

  const sumHost = h('div', { id: 'kpis' });
  const tableHost = h('div', { class: 'inv-table' });
  const bulkBar = h('div', { class: 'inv-bulk', role: 'region', 'aria-label': 'Selected assets', hidden: true });
  const lower = h('div', { class: 'grid' });
  const banner = h('div', { class: 'mon-banner live', role: 'status' }, icon('information'), h('div', null, h('strong', null, 'Nothing is collected from real equipment yet. '),
    'Turning an asset on is recorded, but the real Windows, SNMP and ping readers are waiting for validation on one device at a time; until then their checks report "not implemented yet".'));

  // ------------------------------------------------------------------ toolbar (built once, so typing in the search keeps focus)
  const qIn = h('input', { type: 'search', placeholder: 'Host, asset tag or IP', 'aria-label': 'Search assets', autocomplete: 'off' });
  const sSite = h('select', { 'aria-label': 'Site' }), sKind = sel([['SERVER', 'Servers'], ['SWITCH', 'Switches'], ['ROUTER', 'Routers']], '', 'All kinds');
  const sStat = sel(STATUS, '', 'Any status');
  sKind.setAttribute('aria-label', 'Kind'); sStat.setAttribute('aria-label', 'Status');
  let qt;
  qIn.addEventListener('input', () => { clearTimeout(qt); qt = setTimeout(() => { f.q = qIn.value.trim().toLowerCase(); page = 0; renderTable(); }, 150); });
  sSite.addEventListener('change', () => { f.site = sSite.value; page = 0; renderTable(); });
  sKind.addEventListener('change', () => { f.kind = sKind.value; page = 0; renderTable(); });
  sStat.addEventListener('change', () => { f.status = sStat.value; page = 0; renderTable(); });
  const addReg = h('button', { class: 'btn primary', type: 'button', onClick: () => registerDialog() }, icon('add'), 'Add from register');
  const addHand = h('button', { class: 'btn', type: 'button', onClick: () => assetDialog() }, 'Add by hand');
  const toolbar = h('div', { class: 'inv-toolbar' },
    h('div', { class: 'inv-filters' }, h('span', { class: 'inv-search' }, icon('search'), qIn), sSite, sKind, sStat),
    h('div', { class: 'inv-actions' }, addReg, addHand));

  root.append(h('div', { class: 'page' }, pageHead('Monitoring inventory', 'Servers, switches and routers from the asset register, and how each is monitored. Nothing is contacted from this page.'),
    sumHost, h('div', { class: 'inv-main' }, banner, h('section', { class: 'inv-card', 'aria-label': 'Assets' }, toolbar, bulkBar, tableHost)), lower));

  const act = async (fn, ok) => { try { const r = await fn(); toast(typeof ok === 'function' ? ok(r) : ok); await load(); } catch (e) { toast(e.message, 'bad'); } };
  const done = (ok) => () => { toast(ok); load(); };

  async function load() {
    try {
      const [me, i] = await Promise.all([get('/api/mon/me'), get('/api/mon/inventory')]);
      if (dead) return;
      grants = me.grants; inv = i;
      addReg.hidden = addHand.hidden = !can('configure');
      sSite.replaceChildren(h('option', { value: '' }, 'All sites'), ...inv.locations.filter((l) => l.in_monitoring).map((l) => h('option', { value: l.location_code, selected: l.location_code === f.site }, l.location_code)));
      for (const id of [...picked]) if (!inv.assets.some((a) => a.asset_id === id)) picked.delete(id);
      renderSummary(); renderTable(); renderLower();
      if (managing) { const a = inv.assets.find((x) => x.asset_id === managing); if (a && drawer) fillDrawer(a); }
    } catch (e) { if (!dead) tableHost.replaceChildren(errorBlock(e, load)); }
  }

  // ------------------------------------------------------------------ readiness
  const site = (id) => inv.sites.find((s) => s.site_id === id);
  const siteName = (id) => site(id)?.location_code || site(id)?.name || '—';
  const isOn = (a) => a.targets.some((t) => t.enabled);
  function checkState(t) {
    if (t.enabled) {
      if (t.last_error) return /not implemented/i.test(t.last_error) ? ['info', 'waiting for validation'] : ['bad', 'failing'];
      return t.last_ok_at ? ['ok', 'running'] : ['info', 'on, no result yet'];
    }
    if (inv.adapters[t.adapter]?.kinds && !t.credential_ref) return ['warn', 'needs credential'];
    if (t.adapter === 'snmp' && inv.safeguards.some((k) => !t.safeguards?.[k])) return ['warn', 'needs safeguards'];
    return ['mute', 'ready'];
  }
  const needsSetup = (a) => a.lifecycle === 'ACTIVE' && a.targets.some((t) => checkState(t)[0] === 'warn');
  const chip = (t) => { const [tone, txt] = checkState(t); return h('span', { class: 'ichk', 'data-tone': tone, title: `${ADAPTER[t.adapter]}: ${txt}${t.last_error ? ' - ' + t.last_error : ''}` }, h('b', null, SHORT[t.adapter]), txt); };

  function renderSummary() {
    const act_ = inv.assets.filter((a) => a.lifecycle === 'ACTIVE');
    const on = act_.filter(isOn).length, setup = act_.filter(needsSetup).length, reg = inv.assets.filter((a) => a.register).length;
    const ready = act_.filter((a) => !isOn(a) && a.targets.some((t) => checkState(t)[0] === 'mute')).length;
    const strip = kpiStrip([
      { id: 'total', label: 'In monitoring inventory', value: int(act_.length), sub: `${inv.assets.length - act_.length} retired` },
      { id: 'on', label: 'Monitoring on', value: int(on), sub: act_.length ? `${Math.round(100 * on / act_.length)}% of active` : '' },
      { id: 'ready', label: 'Ready, switched off', value: int(ready), sub: 'can be turned on now' },
      { id: 'setup', label: 'Needs setup', value: int(setup), sub: 'credential or safeguards missing', tone: setup ? 'warn' : null, ico: setup ? 'warning--alt--filled' : null },
      { id: 'reg', label: 'Differs from register', value: int(reg), sub: 'host name, IP or site changed', tone: reg ? 'warn' : null, ico: reg ? 'warning--alt--filled' : null },
    ]);
    strip.id = 'kpis';
    root.querySelector('#kpis').replaceWith(strip);
  }

  // ------------------------------------------------------------------ table
  function shown() {
    return inv.assets.filter((a) => {
      if (f.site && siteName(a.site_id) !== f.site) return false;
      if (f.kind && !(a.kind === f.kind || (f.kind === 'SWITCH' && a.kind === 'NETWORK'))) return false;
      if (f.q && ![a.hostname, a.itam_asset_key, a.mgmt_addr].some((v) => (v || '').toLowerCase().includes(f.q))) return false;
      if (f.status === 'on') return a.lifecycle === 'ACTIVE' && isOn(a);
      if (f.status === 'off') return a.lifecycle === 'ACTIVE' && !isOn(a);
      if (f.status === 'setup') return needsSetup(a);
      if (f.status === 'register') return !!a.register;
      if (f.status === 'retired') return a.lifecycle !== 'ACTIVE';
      return true;
    });
  }

  function onOff(a) {
    const on = isOn(a);
    const sw = h('button', { class: 'mon-switch', type: 'button', role: 'switch', 'aria-checked': String(on), 'aria-label': 'Monitoring for ' + a.hostname, disabled: !can('configure') }, h('span', { class: 'knob' }));
    sw.addEventListener('click', () => act(() => send(`/api/mon/inventory/assets/${a.asset_id}/monitoring`, { on: !on }),
      (r) => r.monitoring ? `${a.hostname}: monitoring on${r.not_ready.length ? ' (' + r.not_ready.map((n) => SHORT[n.adapter] + ' not ready').join(', ') + ')' : ''}` : `${a.hostname}: monitoring off`));
    return h('span', { class: 'mon-onoff' }, h('span', { class: 'lb' + (on ? ' act' : ''), 'aria-hidden': 'true' }, 'On'), sw, h('span', { class: 'lb' + (on ? '' : ' act'), 'aria-hidden': 'true' }, 'Off'));
  }

  function renderTable() {
    if (!inv) return;
    const list = shown(), pages = Math.max(1, Math.ceil(list.length / PAGE));
    page = Math.min(page, pages - 1);
    const rows = list.slice(page * PAGE, page * PAGE + PAGE);
    const pickable = rows.filter((a) => a.lifecycle === 'ACTIVE');
    const all = h('input', { type: 'checkbox', 'aria-label': 'Select every asset on this page', checked: pickable.length > 0 && pickable.every((a) => picked.has(a.asset_id)) });
    all.addEventListener('change', () => { pickable.forEach((a) => (all.checked ? picked.add(a.asset_id) : picked.delete(a.asset_id))); renderTable(); });
    const body = rows.map((a) => {
      const box = h('input', { type: 'checkbox', checked: picked.has(a.asset_id), disabled: a.lifecycle !== 'ACTIVE', 'aria-label': 'Select ' + a.hostname });
      box.addEventListener('change', () => { box.checked ? picked.add(a.asset_id) : picked.delete(a.asset_id); renderBulk(); box.closest('tr').classList.toggle('is-picked', box.checked); });
      return h('tr', { class: picked.has(a.asset_id) ? 'is-picked' : null },
        h('td', { class: 'c-pick' }, can('configure') ? box : null),
        h('td', { class: 'c-host' }, h('div', { class: 'inv-host' }, a.hostname), h('div', { class: 'inv-sub mono' }, a.itam_asset_key || 'added by hand'),
          a.register ? h('div', { class: 'inv-flag' }, icon('warning--alt--filled'), a.register.gone ? a.register.why : 'Differs: ' + a.register.differs.join(', ')) : null),
        h('td', null, h('div', null, KIND[a.kind] || TYPE[a.asset_type]), a.model || a.vendor ? h('div', { class: 'inv-sub' }, [a.vendor, a.model].filter(Boolean).join(' ')) : null),
        h('td', null, siteName(a.site_id)),
        h('td', { class: 'mono' }, a.mgmt_addr || '—'),
        h('td', { class: 'c-checks' }, a.targets.length ? h('div', { class: 'ichks' }, a.targets.map(chip)) : h('span', { class: 'inv-sub' }, 'No checks')),
        h('td', { class: 'c-mon' }, a.lifecycle === 'RETIRED' ? h('span', { class: 'badge mute' }, 'Retired') : onOff(a)),
        h('td', { class: 'c-act' }, h('button', { class: 'btn ghost', type: 'button', onClick: () => manage(a) }, 'Manage', icon('chevron--right'))));
    });
    const pager = pages > 1 ? h('div', { class: 'inv-pager' },
      h('button', { class: 'btn ghost', type: 'button', disabled: page === 0, onClick: () => { page--; renderTable(); } }, icon('chevron--left'), 'Previous'),
      h('span', null, `Page ${page + 1} of ${pages}`),
      h('button', { class: 'btn ghost', type: 'button', disabled: page >= pages - 1, onClick: () => { page++; renderTable(); } }, 'Next', icon('chevron--right'))) : null;
    tableHost.replaceChildren(
      h('div', { class: 'inv-count' }, `${int(list.length)} of ${int(inv.assets.length)} assets`, list.length > PAGE ? ` · showing ${page * PAGE + 1}-${page * PAGE + rows.length}` : ''),
      rows.length ? h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl inv-tbl' },
        h('thead', null, h('tr', null, h('th', { class: 'c-pick', scope: 'col' }, can('configure') && pickable.length ? all : null), ...['Host', 'Kind', 'Site', 'Address', 'Checks', 'Monitoring', ''].map((t) => h('th', { scope: 'col' }, t)))),
        h('tbody', null, body)))
        : h('p', { class: 'empty' }, inv.assets.length ? 'No asset matches these filters.' : 'No assets yet. Use "Add from register" to pick servers, switches and routers.'),
      pager);
    renderBulk();
  }

  function renderBulk() {
    bulkBar.hidden = !picked.size;
    if (!picked.size) return;
    const ids = [...picked];
    bulkBar.replaceChildren(h('strong', null, `${picked.size} selected`),
      h('button', { class: 'btn', type: 'button', onClick: () => act(() => send('/api/mon/inventory/monitoring', { asset_ids: ids, on: true }), (r) => { picked.clear(); return `${r.done.length} turned on${r.refused.length ? `, ${r.refused.length} not ready` : ''}`; }) }, 'Turn on'),
      h('button', { class: 'btn', type: 'button', onClick: () => act(() => send('/api/mon/inventory/monitoring', { asset_ids: ids, on: false }), (r) => { picked.clear(); return `${r.done.length} turned off`; }) }, 'Turn off'),
      h('button', { class: 'btn ghost', type: 'button', onClick: () => { picked.clear(); renderTable(); } }, 'Clear selection'));
  }

  // ------------------------------------------------------------------ Manage window: every per-asset action in one place
  function manage(a) {
    managing = a.asset_id;
    drawer = openDrawer({ title: a.hostname, subtitle: a.itam_asset_key || 'added by hand', onClose: () => { managing = null; drawer = null; } });
    fillDrawer(a);
  }

  function fillDrawer(a) {
    drawer.setTitle(a.hostname, a.itam_asset_key || 'added by hand');
    const row = (k, v) => [h('dt', null, k), h('dd', null, v)];
    const btn = (label, fn, cls = 'btn') => h('button', { class: cls, type: 'button', onClick: fn }, label);
    const facts = h('dl', { class: 'inv-facts' }, ...row('Kind', [KIND[a.kind] || TYPE[a.asset_type], a.model ? ` · ${a.vendor || ''} ${a.model}` : '']), ...row('Site', siteName(a.site_id)),
      ...row('Address', h('span', { class: 'mono' }, a.mgmt_addr || '—')), ...row('Source', a.itam_asset_key ? 'Asset register' : 'Added by hand'), ...row('Lifecycle', a.lifecycle === 'ACTIVE' ? 'Active' : 'Retired'));
    const reg = a.register ? h('div', { class: 'mon-banner demo' }, icon('warning'), h('div', null, h('strong', null, a.register.gone ? 'Register: ' + a.register.why + '. ' : 'Differs from the register: ' + a.register.differs.join(', ') + '. '),
      can('configure') ? btn(a.register.gone ? 'Retire (switch off, keep)' : 'Update from register', () => act(() => send(`/api/mon/inventory/assets/${a.asset_id}/sync`, {}), (r) => r.retired ? `${a.hostname}: retired` : `${a.hostname}: updated from the register`), 'btn primary') : null)) : null;
    const checks = a.targets.map((t) => {
      const [tone, txt] = checkState(t);
      const what = t.adapter === 'icmp_tcp' ? [t.options?.icmp !== false ? 'ping' : null, ...(t.options?.tcp_ports || []).map((p) => 'tcp/' + p)].filter(Boolean).join(', ') || 'nothing chosen'
        : `credential ${t.credential_ref || 'not chosen'}${t.adapter === 'snmp' ? `, safeguards ${inv.safeguards.filter((k) => t.safeguards?.[k]).length} of 4` : ''}`;
      return h('div', { class: 'inv-check' },
        h('div', { class: 'inv-check-h' }, h('strong', null, ADAPTER[t.adapter]), h('span', { class: 'ichk', 'data-tone': tone }, txt)),
        h('div', { class: 'inv-sub' }, `Every ${t.interval_s} s · ${what}`),
        t.last_error ? h('div', { class: 'inv-sub' }, 'Last result: ' + t.last_error + (t.last_poll_at ? ' (' + when(t.last_poll_at) + ')' : '')) : null,
        can('configure') ? h('div', { class: 'btn-row' }, btn('Settings', () => targetDialog(a, t)), t.adapter === 'snmp' ? btn('Safeguards', () => safeguardDialog(a, t)) : null) : null);
    });
    drawer.body.replaceChildren(
      h('div', { class: 'inv-drawer' },
        h('div', { class: 'inv-drawer-top' }, a.lifecycle === 'RETIRED' ? h('span', { class: 'badge mute' }, 'Retired') : onOff(a)), reg, facts,
        h('h3', null, 'Checks'), checks.length ? checks : h('p', { class: 'muted' }, 'No checks yet.'),
        can('configure') ? h('div', { class: 'btn-row' }, a.lifecycle === 'ACTIVE' ? btn('Add check', () => targetDialog(a)) : null, btn('Edit asset', () => assetDialog(a))) : null));
  }

  // ------------------------------------------------------------------ add from the asset register
  function registerDialog() {
    let rows = [];
    const chosen = new Set();
    const rSite = sel(inv.locations.map((l) => [l.location_code, `${l.location_code} (${l.in_register})`]), f.site, 'All sites');
    const rKind = sel([['SERVER', 'Servers'], ['SWITCH', 'Switches'], ['ROUTER', 'Routers']], f.kind, 'All kinds');
    const q = inp('', { placeholder: 'Host name, asset tag, IP or make' });
    const list = h('div', { class: 'mon-pick' }, h('p', { class: 'muted small' }, 'Loading…'));
    const count = h('span', { class: 'muted small' });
    const recount = () => { count.textContent = `${chosen.size} selected`; };
    async function fetchRows() {
      const p = new URLSearchParams({ site: rSite.value, kind: rKind.value, q: q.value.trim() });
      try { rows = (await get('/api/mon/inventory/register?' + p)).rows; } catch (e) { list.replaceChildren(errorBlock(e, fetchRows)); return; }
      const free = rows.filter((r) => !r.in_monitoring && !r.problem);
      const all = h('input', { type: 'checkbox' });
      all.addEventListener('change', () => { free.forEach((r) => (all.checked ? chosen.add(r.asset_key) : chosen.delete(r.asset_key))); fetchRows.paint(); });
      fetchRows.paint = () => {
        list.replaceChildren(free.length ? h('div', { class: 'frow' }, checkOpt(all, ` Select all ${free.length} that can be added`)) : null,
          rows.length ? table(['', 'Host', 'Kind', 'Site', 'Address', 'Checks'], rows.map((r) => {
            const box = h('input', { type: 'checkbox', checked: chosen.has(r.asset_key), disabled: r.in_monitoring || !!r.problem, 'aria-label': 'Add ' + (r.name || r.asset_key) });
            box.addEventListener('change', () => { box.checked ? chosen.add(r.asset_key) : chosen.delete(r.asset_key); recount(); });
            return h('tr', null, h('td', null, box), h('td', null, r.name || r.hostname || r.asset_key, h('div', { class: 'muted small mono' }, r.asset_key)),
              h('td', null, r.asset_type + (r.make ? ', ' + r.make : '')), h('td', null, r.location_code || '—'), h('td', { class: 'mono' }, r.address || '—'),
              h('td', null, r.in_monitoring ? h('span', { class: 'badge mute' }, 'Already in monitoring') : r.problem ? h('span', { class: 'badge warn' }, r.problem) : r.checks.join(' + ')));
          })) : h('p', { class: 'empty' }, 'Nothing matches.'));
        recount();
      };
      fetchRows.paint();
    }
    [rSite, rKind].forEach((s) => s.addEventListener('change', fetchRows));
    q.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); fetchRows(); } });
    openModal({ title: 'Add from the asset register', large: true,
      lead: 'Servers, L2/L3 switches and routers that are in use. SFPs, fibre modules and hubs are left out. Each one is added with its checks switched off; the register itself is not changed.',
      body: h('div', null, h('div', { class: 'btn-row' }, field('Site', rSite), field('Kind', rKind), field('Search', q)), list, count),
      actions: [{ label: 'Cancel' }, { label: 'Add selected', primary: true, onClick: async () => {
        if (!chosen.size) throw new Error('Tick at least one asset first.');
        const r = await send('/api/mon/inventory/register/add', { asset_keys: [...chosen] });
        toast(`${r.added.length} added${r.skipped.length ? `, ${r.skipped.length} skipped: ` + r.skipped.slice(0, 3).map((s) => `${s.hostname || s.asset_key} (${s.why})`).join('; ') : ''}`, r.skipped.length ? 'warn' : undefined);
        load();
      } }] });
    fetchRows();
  }

  // ------------------------------------------------------------------ manual asset, checks, safeguards, credentials
  function assetDialog(a) {
    a = a || { asset_type: 'PHYSICAL_SERVER', lifecycle: 'ACTIVE' };
    const host = inp(a.hostname, { maxlength: '63' }), type = sel(inv.asset_types.map((t) => [t, TYPE[t]]), a.asset_type), addr = inp(a.mgmt_addr, { placeholder: '10.205.64.30' });
    const st = sel(inv.sites.map((s) => [s.site_id, s.location_code || s.name]), a.site_id, 'No site'), vendor = inp(a.vendor), model = inp(a.model), os = inp(a.os_name);
    const life = sel([['ACTIVE', 'Active'], ['RETIRED', 'Retired (never polled)']], a.lifecycle);
    openModal({ title: a.asset_id ? 'Edit asset' : 'Add asset by hand', lead: a.itam_asset_key ? 'Linked to the asset register: prefer "Update from register" so both agree.' : 'For equipment that is not in the asset register. Monitoring is set up afterwards and starts switched off.', body: h('div', null,
      field('Host name', host), field('Kind', type), field('Management address', addr, 'IP address or host name the collector will use.'), field('Site', st), field('Vendor', vendor), field('Model', model), field('Operating system', os), a.asset_id ? field('Lifecycle', life, 'Retiring switches monitoring off. Nothing is deleted.') : null),
    actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send(a.asset_id ? `/api/mon/inventory/assets/${a.asset_id}` : '/api/mon/inventory/assets', { hostname: host.value, asset_type: type.value, mgmt_addr: addr.value, site_id: st.value || null,
      vendor: vendor.value, model: model.value, os_name: os.value, lifecycle: life.value }).then(done('Asset saved')) }] });
  }

  function targetDialog(a, t) {
    const kinds = Object.entries(inv.adapters).filter(([, v]) => v.types.includes(a.asset_type));
    if (!kinds.length) { toast('This kind of asset has no monitoring method yet.', 'bad'); return; }
    t = t || { adapter: kinds[0][0], interval_s: 300 };
    const ad = sel(kinds.map(([k]) => [k, ADAPTER[k]]), t.adapter);
    const cred = h('select', null);
    const fill = () => cred.replaceChildren(h('option', { value: '' }, 'Choose a credential name'), ...inv.credentials.filter((c) => c.kind === inv.adapters[ad.value].kinds).map((c) => h('option', { value: c.ref_name, selected: c.ref_name === t.credential_ref }, c.ref_name)));
    ad.addEventListener('change', fill); fill();
    const iv = inp(t.interval_s, { inputmode: 'numeric' }), notes = inp(t.notes);
    const ports = inp((t.options?.tcp_ports || []).join(', '), { placeholder: '22, 443' }), icmp = h('input', { type: 'checkbox', checked: t.options?.icmp !== false });
    const reachBox = h('div', null, h('div', { class: 'frow' }, checkOpt(icmp, ' Send a ping (ICMP echo)')), field('TCP ports', ports, 'Up to 10, comma separated. A refused connection still proves the host answered; silence is "no response", never "down".'));
    const credBox = field('Credential name', cred, 'Add the name under "Credential names" first. The secret itself is put on the collector, not here.');
    const flip = () => { const r = ad.value === 'icmp_tcp'; reachBox.hidden = !r; credBox.hidden = r; };
    ad.addEventListener('change', flip); flip();
    openModal({ title: 'Check for ' + a.hostname, lead: 'Saving leaves this check switched OFF; use the On/Off switch on the asset afterwards.', body: h('div', null, field('Method', ad), credBox, reachBox,
      field('Poll every (seconds)', iv, `At least ${inv.min_interval}.`), field('Notes', notes)),
    actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send(`/api/mon/inventory/assets/${a.asset_id}/target`, { adapter: ad.value, credential_ref: ad.value === 'icmp_tcp' ? '' : cred.value, interval_s: iv.value, notes: notes.value, icmp: icmp.checked, tcp_ports: ports.value }).then(done('Check saved (switched off)')) }] });
  }

  function safeguardDialog(a, t) {
    const boxes = inv.safeguards.map((k) => [k, h('input', { type: 'checkbox', checked: !!t.safeguards?.[k] })]);
    const ok = h('input', { type: 'checkbox' });
    openModal({ title: 'SNMP safeguards for ' + a.hostname, lead: 'SNMPv2c sends its community in clear text. Tick each only after checking it on the device itself.', body: h('div', null,
      ...boxes.map(([k, b]) => checkOpt(b, ' ' + SAFE[k])), checkOpt(ok, ' I have checked these on the device'),
      h('p', { class: 'muted small' }, 'Un-ticking a safeguard switches SNMP off. The database refuses to switch SNMP on unless all four are ticked.')),
    actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send(`/api/mon/inventory/targets/${t.target_id}/safeguards`, { ...Object.fromEntries(boxes.map(([k, b]) => [k, b.checked])), confirm: ok.checked }).then(done('Safeguards recorded')) }] });
  }

  function credDialog() {
    const name = inp('', { placeholder: 'snmp-sw-core-1' }), kind = sel(Object.entries(CRED), 'SNMP_V2C_COMMUNITY'), why = inp('', { placeholder: 'What it is for' });
    openModal({ title: 'Add credential name', lead: 'Only a name. Never type a password or community string here - it is stored on the collector as a secret.', body: h('div', null, field('Name', name, 'Lower-case letters, digits, dot, dash, underscore.'), field('Kind', kind), field('Description', why)),
      actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/credentials', { ref_name: name.value, kind: kind.value, description: why.value }).then(done('Credential name added')) }] });
  }

  // ------------------------------------------------------------------ sites and credential names
  function renderLower() {
    const sites = inv.locations.filter((l) => l.in_monitoring || l.in_register).map((l) => h('tr', null, h('td', null, l.location_code), h('td', { class: 'num' }, String(l.in_register)), h('td', { class: 'num' }, String(l.in_monitoring)), h('td', { class: 'num' }, String(l.monitoring_on))));
    const creds = inv.credentials.map((c) => h('tr', null, h('td', { class: 'mono' }, c.ref_name), h('td', null, CRED[c.kind] || c.kind), h('td', null, c.description || ''), h('td', null, c.created_by)));
    lower.replaceChildren(
      panel('Sites', { cls: 'span-7', flush: true, hint: 'the asset register\'s location codes that hold servers, switches or routers' },
        sites.length ? h('div', { class: 'inv-scroll' }, table(['Location', 'In register', 'In monitoring', 'Turned on'], sites)) : h('p', { class: 'empty' }, 'The asset register has no server, switch or router locations.')),
      panel('Credential names', { cls: 'span-5', flush: true, hint: 'names only - no secret is stored in the portal' },
        can('configure') ? h('div', { class: 'btn-row pad' }, h('button', { class: 'btn', type: 'button', onClick: credDialog }, icon('add'), 'Add name')) : null,
        creds.length ? table(['Name', 'Kind', 'For', 'Added by'], creds) : h('p', { class: 'empty' }, 'None yet. SNMP and Windows checks need one.')));
  }

  load();
  return { destroy() { dead = true; drawer?.close?.(true); } };
}
