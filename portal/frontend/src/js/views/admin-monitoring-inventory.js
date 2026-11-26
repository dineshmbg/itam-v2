// Monitoring inventory: add real servers and switches, name the credential each one uses (a NAME only - the secret never enters the portal), create its monitoring
// target, and confirm the SNMP safeguards. Nothing here contacts a device; a target is saved switched OFF and the database refuses SNMP until all four safeguards are ticked.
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
const TYPE = { PHYSICAL_SERVER: 'Physical server', VIRTUAL_MACHINE: 'Virtual machine', HYPERVISOR: 'Hyper-V host', NETWORK_DEVICE: 'Network device (switch)', STORAGE: 'Storage' };
const ADAPTER = { windows: 'Windows (WinRM)', hyperv: 'Hyper-V (WinRM)', snmp: 'Switch (SNMPv2c)', icmp_tcp: 'Reachability (ping / TCP port)' };
const CRED = { SNMP_V2C_COMMUNITY: 'SNMP community', WINRM_ACCOUNT: 'Windows read-only account' };
const SAFE = { community_unique: 'The community string is unique to this device (not "public", not shared)', readonly_view: 'The community is limited to a read-only view on the device',
  source_acl: 'The device only answers SNMP from the collector\'s address', mgmt_isolated: 'The device is on an isolated management network (SNMPv2c is clear text)' };

export function mountMonitoringInventory(root) {
  let dead = false, grants = [], inv = null;
  const body = h('div', { class: 'grid' });
  root.append(h('div', { class: 'page' }, pageHead('Monitoring inventory', 'The real servers and switches to monitor, and how. Nothing is contacted from this page.'), body));
  const can = (g) => grants.includes(g);
  const done = (ok) => () => { toast(ok); load(); };
  const act = async (fn, ok) => { try { await fn(); toast(ok); load(); } catch (e) { toast(e.message, 'bad'); } };

  async function load() {
    try {
      const [me, i] = await Promise.all([get('/api/mon/me'), get('/api/mon/inventory')]);
      if (dead) return;
      grants = me.grants; inv = i;
      body.replaceChildren(h('div', { class: 'mon-banner live span-12', role: 'status' }, icon('information'), h('div', null, h('strong', null, 'Nothing is collected from real equipment yet. '),
        'The real Windows and switch readers are not built; a target you switch on will report "not implemented yet" until they are validated on one device at a time.')),
        assetsPanel(), credsPanel(), sitesPanel());
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }

  const siteName = (id) => inv.sites.find((s) => s.site_id === id)?.name || '—';

  function assetDialog(a) {
    a = a || { asset_type: 'PHYSICAL_SERVER', lifecycle: 'ACTIVE' };
    const host = inp(a.hostname, { maxlength: '63' }), type = sel(inv.asset_types.map((t) => [t, TYPE[t]]), a.asset_type), addr = inp(a.mgmt_addr, { placeholder: 'e.g. 10.205.64.30' });
    const site = sel(inv.sites.map((s) => [s.site_id, s.name]), a.site_id, 'No site'), vendor = inp(a.vendor), model = inp(a.model), os = inp(a.os_name);
    const life = sel([['ACTIVE', 'Active'], ['RETIRED', 'Retired (never polled)']], a.lifecycle);
    openModal({ title: a.asset_id ? 'Edit asset' : 'Add asset', lead: 'Describes the asset only. Monitoring is set up afterwards and starts switched off.', body: h('div', null,
      field('Host name', host), field('Kind', type), field('Management address', addr, 'IP address or host name the collector will use.'), field('Site', site), field('Vendor', vendor), field('Model', model), field('Operating system', os), a.asset_id ? field('Lifecycle', life, 'Retiring switches monitoring off. Nothing is deleted.') : null),
    actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send(a.asset_id ? `/api/mon/inventory/assets/${a.asset_id}` : '/api/mon/inventory/assets', { hostname: host.value, asset_type: type.value, mgmt_addr: addr.value, site_id: site.value || null,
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
    const ports = inp((t.options?.tcp_ports || []).join(', '), { placeholder: 'e.g. 22, 443' }), icmp = h('input', { type: 'checkbox', checked: t.options?.icmp !== false });
    const icmpOpt = checkOpt(icmp, ' Send a ping (ICMP echo)');
    const reachBox = h('div', null, h('div', { class: 'frow' }, icmpOpt), field('TCP ports', ports, 'Up to 10, comma separated. A refused connection still proves the host answered; silence is "no response", never "down".'));
    const credBox = field('Credential name', cred, 'Add the name under "Credential names" first. The secret itself is put on the collector, not here.');
    const flip = () => { const r = ad.value === 'icmp_tcp'; reachBox.hidden = !r; credBox.hidden = r; };
    ad.addEventListener('change', flip); flip();
    openModal({ title: 'Monitoring for ' + a.hostname, lead: 'Saving always leaves the target switched OFF.', body: h('div', null, field('Method', ad), credBox, reachBox,
      field('Poll every (seconds)', iv, `At least ${inv.min_interval}.`), field('Notes', notes)),
    actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send(`/api/mon/inventory/assets/${a.asset_id}/target`, { adapter: ad.value, credential_ref: ad.value === 'icmp_tcp' ? '' : cred.value, interval_s: iv.value, notes: notes.value, icmp: icmp.checked, tcp_ports: ports.value }).then(done('Target saved (switched off)')) }] });
  }

  function safeguardDialog(a, t) {
    const boxes = inv.safeguards.map((k) => [k, h('input', { type: 'checkbox', checked: !!t.safeguards?.[k] })]);
    const ok = h('input', { type: 'checkbox' });
    openModal({ title: 'SNMP safeguards for ' + a.hostname, lead: 'SNMPv2c sends its community in clear text. Tick each only after checking it on the device itself.', body: h('div', null,
      ...boxes.map(([k, b]) => checkOpt(b, ' ' + SAFE[k])), checkOpt(ok, ' I have checked these on the device'),
      h('p', { class: 'muted small' }, 'Un-ticking a safeguard switches the target off. The database refuses to switch SNMP on unless all four are ticked.')),
    actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send(`/api/mon/inventory/targets/${t.target_id}/safeguards`, { ...Object.fromEntries(boxes.map(([k, b]) => [k, b.checked])), confirm: ok.checked }).then(done('Safeguards recorded')) }] });
  }

  function targetCell(a, t) {
    const state = t.enabled ? h('span', { class: 'badge ok' }, 'On') : h('span', { class: 'badge mute' }, 'Off');
    const sg = t.adapter === 'snmp' ? ` - safeguards ${inv.safeguards.filter((k) => t.safeguards?.[k]).length}/4` : '';
    const btn = (label, fn, cls = 'btn ghost') => h('button', { class: cls, type: 'button', onClick: fn }, label);
    return h('div', { class: 'mon-target' }, state, ` ${ADAPTER[t.adapter]} every ${t.interval_s} s, ${t.adapter === 'icmp_tcp' ? 'checks ' + [t.options?.icmp !== false ? 'ping' : null, ...(t.options?.tcp_ports || []).map((p) => 'tcp/' + p)].filter(Boolean).join(', ') : 'credential ' + (t.credential_ref || 'not chosen')}${sg}`, t.last_error ? h('div', { class: 'muted small' }, 'Last result: ' + t.last_error + (t.last_poll_at ? ' (' + when(t.last_poll_at) + ')' : '')) : null,
      can('configure') ? h('div', { class: 'btn-row' }, btn('Edit', () => targetDialog(a, t)), t.adapter === 'snmp' ? btn('Safeguards', () => safeguardDialog(a, t)) : null,
        t.enabled ? btn('Switch off', () => act(() => send(`/api/mon/inventory/targets/${t.target_id}/enable`, { enabled: false }), 'Switched off'))
          : btn('Switch on', () => act(() => send(`/api/mon/inventory/targets/${t.target_id}/enable`, { enabled: true }), 'Switched on'), 'btn')) : null);
  }

  function assetsPanel() {
    const rows = inv.assets.map((a) => h('tr', null, h('td', null, a.hostname), h('td', null, TYPE[a.asset_type]), h('td', null, a.mgmt_addr || '—'), h('td', null, siteName(a.site_id)),
      h('td', null, a.lifecycle === 'RETIRED' ? h('span', { class: 'badge mute' }, 'Retired') : 'Active'),
      h('td', null, ...a.targets.map((t) => targetCell(a, t)), can('configure') && a.lifecycle === 'ACTIVE' && !a.targets.length ? h('button', { class: 'btn ghost', type: 'button', onClick: () => targetDialog(a) }, icon('add'), 'Set up monitoring') : null),
      h('td', null, can('configure') ? h('button', { class: 'btn ghost', type: 'button', onClick: () => assetDialog(a) }, icon('edit'), 'Edit') : '')));
    return panel('Assets', { cls: 'span-12', flush: true, hint: `${inv.assets.length} real asset(s); demo assets are not shown here` },
      can('configure') ? h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: () => assetDialog() }, icon('add'), 'Add asset')) : null,
      rows.length ? table(['Host name', 'Kind', 'Address', 'Site', 'Lifecycle', 'Monitoring', ''], rows) : h('p', { class: 'empty' }, 'No real assets yet. Add the pilot server or switch to begin.'));
  }

  function credDialog() {
    const name = inp('', { placeholder: 'e.g. snmp-sw-core-1' }), kind = sel(Object.entries(CRED), 'SNMP_V2C_COMMUNITY'), why = inp('', { placeholder: 'What it is for' });
    openModal({ title: 'Add credential name', lead: 'Only a name. Never type a password or community string here - it is stored on the collector as a secret.', body: h('div', null, field('Name', name, 'Lower-case letters, digits, dot, dash, underscore.'), field('Kind', kind), field('Description', why)),
      actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/credentials', { ref_name: name.value, kind: kind.value, description: why.value }).then(done('Credential name added')) }] });
  }

  function credsPanel() {
    const rows = inv.credentials.map((c) => h('tr', null, h('td', null, c.ref_name), h('td', null, CRED[c.kind] || c.kind), h('td', null, c.description || ''), h('td', null, c.created_by)));
    return panel('Credential names', { cls: 'span-6', flush: true, hint: 'names only - no secret is stored in the portal' }, can('configure') ? h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: credDialog }, icon('add'), 'Add name')) : null,
      rows.length ? table(['Name', 'Kind', 'For', 'Added by'], rows) : h('p', { class: 'empty' }, 'None yet.'));
  }

  function siteDialog() {
    const name = inp(''), notes = inp('');
    openModal({ title: 'Add site', body: h('div', null, field('Name', name), field('Notes', notes)),
      actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/sites', { name: name.value, notes: notes.value }).then(done('Site added')) }] });
  }

  function sitesPanel() {
    const rows = inv.sites.map((s) => h('tr', null, h('td', null, s.name), h('td', null, s.notes || '')));
    return panel('Sites', { cls: 'span-6', flush: true }, can('configure') ? h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: siteDialog }, icon('add'), 'Add site')) : null,
      rows.length ? table(['Name', 'Notes'], rows) : h('p', { class: 'empty' }, 'None yet. A site is optional.'));
  }

  load();
  return { destroy() { dead = true; } };
}
