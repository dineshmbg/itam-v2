// Monitoring inventory: servers, switches and routers taken from the ITAM asset register (sites are the register's location codes), plus manual additions; one
// On/Off switch per asset; credential NAMES and SNMP safeguards. Nothing here contacts a device, and the asset register itself is only read, never changed.
import { get, send } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { when } from '../core/format.js';
import { toast } from '../ui/toast.js';
import { openModal } from '../ui/modal.js';
import { checkOpt, errorBlock, pageHead, panel } from './common.js';

const table = (heads, rows) => h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' }, h('thead', null, h('tr', null, heads.map((t) => h('th', { scope: 'col' }, t)))), h('tbody', null, rows)));
let fid = 0;       // the label is tied to its input so screen readers (and a click on the label) reach it
const field = (label, input, hint) => { const id = 'inv-f' + (++fid); input.id = id; return h('div', { class: 'frow' }, h('label', { class: 'flabel', for: id }, label), input, hint ? h('div', { class: 'hint' }, hint) : null); };
const inp = (v = '', props = {}) => h('input', { type: 'text', value: String(v ?? ''), ...props });
const sel = (opts, cur, blank) => h('select', null, blank ? h('option', { value: '' }, blank) : null, ...opts.map(([v, t]) => h('option', { value: v, selected: String(v) === String(cur ?? '') }, t)));
const TYPE = { PHYSICAL_SERVER: 'Physical server', VIRTUAL_MACHINE: 'Virtual machine', HYPERVISOR: 'Hyper-V host', NETWORK_DEVICE: 'Network device', STORAGE: 'Storage' };
const KIND = { SERVER: 'Server', SWITCH: 'Switch', ROUTER: 'Router', NETWORK: 'Network device', OTHER: 'Other' };
const ADAPTER = { windows: 'Windows (WinRM)', hyperv: 'Hyper-V (WinRM)', snmp: 'SNMP', icmp_tcp: 'Ping / TCP' };
const CRED = { SNMP_V2C_COMMUNITY: 'SNMP community', WINRM_ACCOUNT: 'Windows read-only account' };
const SAFE = { community_unique: 'The community string is unique to this device (not "public", not shared)', readonly_view: 'The community is limited to a read-only view on the device',
  source_acl: 'The device only answers SNMP from the collector\'s address', mgmt_isolated: 'The device is on an isolated management network (SNMPv2c is clear text)' };

export function mountMonitoringInventory(root) {
  let dead = false, grants = [], inv = null, fSite = '', fKind = '';
  const body = h('div', { class: 'grid' });
  root.append(h('div', { class: 'page' }, pageHead('Monitoring inventory', 'Servers, switches and routers from the asset register, and how each is monitored. Nothing is contacted from this page.'), body));
  const can = (g) => grants.includes(g);
  const done = (ok) => () => { toast(ok); load(); };
  const act = async (fn, ok) => { try { const r = await fn(); toast(typeof ok === 'function' ? ok(r) : ok); load(); } catch (e) { toast(e.message, 'bad'); } };

  async function load() {
    try {
      const [me, i] = await Promise.all([get('/api/mon/me'), get('/api/mon/inventory')]);
      if (dead) return;
      grants = me.grants; inv = i;
      body.replaceChildren(h('div', { class: 'mon-banner live span-12', role: 'status' }, icon('information'), h('div', null, h('strong', null, 'Nothing is collected from real equipment yet. '),
        'Turning an asset on is recorded, but the real Windows, SNMP and ping readers are still waiting for validation on one device at a time; until then its checks report "not implemented yet".')),
        assetsPanel(), sitesPanel(), credsPanel());
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }

  const site = (id) => inv.sites.find((s) => s.site_id === id);
  const siteName = (id) => site(id)?.location_code || site(id)?.name || '—';
  const isOn = (a) => a.targets.some((t) => t.enabled);

  // ------------------------------------------------------------------ the On/Off switch
  function onOff(a) {
    const on = isOn(a);
    const sw = h('button', { class: 'mon-switch', type: 'button', role: 'switch', 'aria-checked': String(on), 'aria-label': 'Monitoring for ' + a.hostname, disabled: !can('configure') },
      h('span', { class: 'knob' }));
    sw.addEventListener('click', () => act(() => send(`/api/mon/inventory/assets/${a.asset_id}/monitoring`, { on: !on }),
      (r) => r.monitoring ? `${a.hostname}: monitoring on${r.not_ready.length ? ' (' + r.not_ready.map((n) => ADAPTER[n.adapter] + ' not ready').join(', ') + ')' : ''}` : `${a.hostname}: monitoring off`));
    return h('span', { class: 'mon-onoff' }, h('span', { class: 'lb' + (on ? ' act' : ''), 'aria-hidden': 'true' }, 'On'), sw, h('span', { class: 'lb' + (on ? '' : ' act'), 'aria-hidden': 'true' }, 'Off'));
  }

  // ------------------------------------------------------------------ add from the asset register
  function registerDialog() {
    let rows = [];
    const picked = new Set();
    const sSite = sel(inv.locations.map((l) => [l.location_code, `${l.location_code} (${l.in_register})`]), fSite, 'All sites');
    const sKind = sel([['SERVER', 'Servers'], ['SWITCH', 'Switches'], ['ROUTER', 'Routers']], fKind, 'All kinds');
    const q = inp('', { placeholder: 'Host name, asset tag, IP or make' });
    const list = h('div', { class: 'mon-pick' }, h('p', { class: 'muted small' }, 'Loading…'));
    const count = h('span', { class: 'muted small' });
    const recount = () => { count.textContent = `${picked.size} selected`; };
    async function fetchRows() {
      const p = new URLSearchParams({ site: sSite.value, kind: sKind.value, q: q.value.trim() });
      try { rows = (await get('/api/mon/inventory/register?' + p)).rows; } catch (e) { list.replaceChildren(errorBlock(e, fetchRows)); return; }
      const free = rows.filter((r) => !r.in_monitoring && !r.problem);
      const all = h('input', { type: 'checkbox' });
      all.addEventListener('change', () => { free.forEach((r) => (all.checked ? picked.add(r.asset_key) : picked.delete(r.asset_key))); fetchRows.paint(); });
      fetchRows.paint = () => {
        list.replaceChildren(free.length ? h('div', { class: 'frow' }, checkOpt(all, ` Select all ${free.length} that can be added`)) : null,
          rows.length ? table(['', 'Host', 'Kind', 'Site', 'Address', 'Checks'], rows.map((r) => {
            const box = h('input', { type: 'checkbox', checked: picked.has(r.asset_key), disabled: r.in_monitoring || !!r.problem, 'aria-label': 'Add ' + (r.name || r.asset_key) });
            box.addEventListener('change', () => { box.checked ? picked.add(r.asset_key) : picked.delete(r.asset_key); recount(); });
            return h('tr', null, h('td', null, box), h('td', null, r.name || r.hostname || r.asset_key, h('div', { class: 'muted small' }, r.asset_key)),
              h('td', null, r.asset_type + (r.make ? ', ' + r.make : '')), h('td', null, r.location_code || '—'), h('td', null, r.address || '—'),
              h('td', null, r.in_monitoring ? h('span', { class: 'badge mute' }, 'Already in monitoring') : r.problem ? h('span', { class: 'badge warn' }, r.problem) : r.checks.join(' + ')));
          })) : h('p', { class: 'empty' }, 'Nothing matches.'));
        recount();
      };
      fetchRows.paint();
    }
    [sSite, sKind].forEach((s) => s.addEventListener('change', fetchRows));
    q.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); fetchRows(); } });
    openModal({ title: 'Add from the asset register', large: true,
      lead: 'Servers, L2/L3 switches and routers that are in use. SFPs, fibre modules and hubs are left out. Each one is added with its checks switched off; the register itself is not changed.',
      body: h('div', null, h('div', { class: 'btn-row' }, field('Site', sSite), field('Kind', sKind), field('Search', q)), list, count),
      actions: [{ label: 'Cancel' }, { label: 'Add selected', primary: true, onClick: async () => {
        if (!picked.size) throw new Error('Tick at least one asset first.');
        const r = await send('/api/mon/inventory/register/add', { asset_keys: [...picked] });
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

  function checkLine(a, t) {
    const btn = (label, fn) => h('button', { class: 'btn ghost sm', type: 'button', onClick: fn }, label);
    const what = t.adapter === 'icmp_tcp' ? [t.options?.icmp !== false ? 'ping' : null, ...(t.options?.tcp_ports || []).map((p) => 'tcp/' + p)].filter(Boolean).join(', ')
      : t.adapter === 'snmp' ? `credential ${t.credential_ref || 'not chosen'}, safeguards ${inv.safeguards.filter((k) => t.safeguards?.[k]).length}/4` : `credential ${t.credential_ref || 'not chosen'}`;
    return h('div', { class: 'mon-check' }, h('span', { class: 'badge ' + (t.enabled ? 'ok' : 'mute') }, ADAPTER[t.adapter]), ' ', h('span', { class: 'muted small' }, what),
      t.last_error ? h('div', { class: 'muted small' }, 'Last result: ' + t.last_error + (t.last_poll_at ? ' (' + when(t.last_poll_at) + ')' : '')) : null,
      can('configure') ? h('span', null, ' ', btn('Edit', () => targetDialog(a, t)), t.adapter === 'snmp' ? btn('Safeguards', () => safeguardDialog(a, t)) : null) : null);
  }

  function registerNote(a) {
    if (!a.register) return null;
    const txt = a.register.gone ? a.register.why : 'Differs from the register: ' + a.register.differs.join(', ');
    return h('div', { class: 'small' }, h('span', { class: 'badge warn' }, txt), can('configure') ? h('button', { class: 'btn ghost sm', type: 'button',
      onClick: () => act(() => send(`/api/mon/inventory/assets/${a.asset_id}/sync`, {}), (r) => r.retired ? `${a.hostname}: retired (switched off, kept)` : `${a.hostname}: updated from the register`) }, a.register.gone ? 'Retire' : 'Update from register') : null);
  }

  // ------------------------------------------------------------------ panels
  function shown() {
    return inv.assets.filter((a) => (!fSite || siteName(a.site_id) === fSite) && (!fKind || a.kind === fKind || (fKind === 'SWITCH' && a.kind === 'NETWORK')));
  }

  function bulk(on) {
    const ids = shown().filter((a) => a.lifecycle === 'ACTIVE').map((a) => a.asset_id);
    if (!ids.length) { toast('No active assets are shown.', 'bad'); return; }
    act(() => send('/api/mon/inventory/monitoring', { asset_ids: ids, on }), (r) => `${r.done.length} turned ${on ? 'on' : 'off'}${r.refused.length ? `, ${r.refused.length} not ready (see each asset)` : ''}`);
  }

  function assetsPanel() {
    const fS = sel(inv.locations.filter((l) => l.in_monitoring).map((l) => [l.location_code, l.location_code]), fSite, 'All sites');
    const fK = sel([['SERVER', 'Servers'], ['SWITCH', 'Switches'], ['ROUTER', 'Routers']], fKind, 'All kinds');
    fS.addEventListener('change', () => { fSite = fS.value; load(); });
    fK.addEventListener('change', () => { fKind = fK.value; load(); });
    const list = shown();
    const rows = list.map((a) => h('tr', null,
      h('td', null, a.hostname, a.itam_asset_key ? h('div', { class: 'muted small' }, a.itam_asset_key) : h('div', { class: 'muted small' }, 'added by hand'), registerNote(a)),
      h('td', null, a.lifecycle === 'RETIRED' ? h('span', { class: 'badge mute' }, 'Retired') : onOff(a)),
      h('td', null, KIND[a.kind] || TYPE[a.asset_type], a.vendor ? h('div', { class: 'muted small' }, a.vendor + (a.model ? ' ' + a.model : '')) : null),
      h('td', null, siteName(a.site_id)), h('td', null, a.mgmt_addr || '—'),
      h('td', { class: 'mon-target' }, ...a.targets.map((t) => checkLine(a, t)), can('configure') && a.lifecycle === 'ACTIVE' ? h('button', { class: 'btn ghost sm', type: 'button', onClick: () => targetDialog(a) }, icon('add'), 'Add check') : null),
      h('td', null, can('configure') ? h('button', { class: 'btn ghost sm', type: 'button', onClick: () => assetDialog(a) }, icon('edit'), 'Edit') : '')));
    return panel('Assets', { cls: 'span-12', flush: true, hint: `${list.length} of ${inv.assets.length} shown; demo assets are not listed here` },
      h('div', { class: 'btn-row' }, field('Site', fS), field('Kind', fK),
        can('configure') ? h('button', { class: 'btn primary', type: 'button', onClick: registerDialog }, icon('add'), 'Add from register') : null,
        can('configure') ? h('button', { class: 'btn', type: 'button', onClick: () => assetDialog() }, 'Add by hand') : null,
        can('configure') && list.length ? h('button', { class: 'btn', type: 'button', onClick: () => bulk(true) }, 'Turn all shown on') : null,
        can('configure') && list.length ? h('button', { class: 'btn', type: 'button', onClick: () => bulk(false) }, 'Turn all shown off') : null),
      rows.length ? table(['Host', 'Monitoring', 'Kind', 'Site', 'Address', 'Checks', ''], rows) : h('p', { class: 'empty' }, inv.assets.length ? 'No asset matches these filters.' : 'No assets yet. Use "Add from register" to pick servers, switches and routers.'));
  }

  function sitesPanel() {
    const rows = inv.locations.map((l) => h('tr', null, h('td', null, l.location_code), h('td', { class: 'num' }, String(l.in_register)), h('td', { class: 'num' }, String(l.in_monitoring)), h('td', { class: 'num' }, String(l.monitoring_on))));
    return panel('Sites', { cls: 'span-6', flush: true, hint: 'the asset register\'s location codes that hold servers, switches or routers' },
      rows.length ? table(['Location', 'In register', 'In monitoring', 'Turned on'], rows) : h('p', { class: 'empty' }, 'The asset register has no server, switch or router locations.'));
  }

  function credDialog() {
    const name = inp('', { placeholder: 'snmp-sw-core-1' }), kind = sel(Object.entries(CRED), 'SNMP_V2C_COMMUNITY'), why = inp('', { placeholder: 'What it is for' });
    openModal({ title: 'Add credential name', lead: 'Only a name. Never type a password or community string here - it is stored on the collector as a secret.', body: h('div', null, field('Name', name, 'Lower-case letters, digits, dot, dash, underscore.'), field('Kind', kind), field('Description', why)),
      actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/credentials', { ref_name: name.value, kind: kind.value, description: why.value }).then(done('Credential name added')) }] });
  }

  function credsPanel() {
    const rows = inv.credentials.map((c) => h('tr', null, h('td', null, c.ref_name), h('td', null, CRED[c.kind] || c.kind), h('td', null, c.description || ''), h('td', null, c.created_by)));
    return panel('Credential names', { cls: 'span-6', flush: true, hint: 'names only - no secret is stored in the portal' }, can('configure') ? h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: credDialog }, icon('add'), 'Add name')) : null,
      rows.length ? table(['Name', 'Kind', 'For', 'Added by'], rows) : h('p', { class: 'empty' }, 'None yet.'));
  }

  load();
  return { destroy() { dead = true; } };
}
