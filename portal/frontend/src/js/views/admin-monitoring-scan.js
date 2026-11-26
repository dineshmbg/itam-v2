// Monitoring subnet scanner (dev stage): the allowlist, exclusions, a dry-run that says exactly what a scan would do, launch / pause / resume / cancel, and the address table.
// Honest by design: "no response" is never called down; an "evidence" scan only reads tables other devices reported and sends nothing; the real active probe is not built yet.
import { get, send } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { when } from '../core/format.js';
import { toast } from '../ui/toast.js';
import { openModal } from '../ui/modal.js';
import { checkOpt, errorBlock, pageHead, panel } from './common.js';

const table = (heads, rows) => h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' }, h('thead', null, h('tr', null, heads.map((t) => h('th', { scope: 'col' }, t)))), h('tbody', null, rows)));
let fid = 0;
const field = (label, input, hint) => { const id = 'sc-f' + (++fid); input.id = id; return h('div', { class: 'frow' }, h('label', { class: 'flabel', for: id }, label), input, hint ? h('div', { class: 'hint' }, hint) : null); };
const inp = (v = '', props = {}) => h('input', { type: 'text', value: String(v ?? ''), ...props });
const sel = (opts, cur) => h('select', null, ...opts.map(([v, t]) => h('option', { value: v, selected: String(v) === String(cur ?? '') }, t)));
const STATE = { running: ['warn', 'Running'], paused: ['mute', 'Paused'], cancelled: ['mute', 'Cancelled'], done: ['ok', 'Finished'], failed: ['bad', 'Stopped'] };
const RES = { responded: ['ok', 'Responded'], no_response: ['mute', 'No response'], excluded: ['mute', 'Excluded'], error: ['bad', 'Error'], seen: ['ok', 'Seen in an address table'], not_seen: ['mute', 'Not seen'] };
const badge = (m, k) => h('span', { class: 'badge ' + m[k][0] }, m[k][1]);

export function mountMonitoringScan(root) {
  let dead = false, grants = [], ov = null, timer = null;
  const body = h('div', { class: 'grid' });
  root.append(h('div', { class: 'page' }, pageHead('Monitoring scanner', 'Find which addresses are in use, inside ranges you have allowed. Nothing is scanned unless an administrator allowed the range.'), body));
  const can = (g) => grants.includes(g);
  const act = async (fn, ok) => { try { await fn(); toast(ok); load(); } catch (e) { toast(e.message, 'bad'); } };

  async function load() {
    clearTimeout(timer);
    try {
      const [me, o] = await Promise.all([get('/api/mon/me'), get('/api/mon/scanner')]);
      if (dead) return;
      grants = me.grants; ov = o;
      body.replaceChildren(banner(), rangesPanel(), exclusionsPanel(), scansPanel());
      if (o.scans.some((s) => s.state === 'running')) timer = setTimeout(() => { if (!dead) load(); }, 5000);
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }

  const banner = () => h('div', { class: 'mon-banner ' + (ov.mode === 'demo' ? 'demo' : 'live') + ' span-12', role: 'status' }, icon(ov.mode === 'demo' ? 'warning' : 'information'), h('div', null,
    ov.mode === 'demo' ? [h('strong', null, 'DEMO DATA. '), 'This is a fictional network; the probe is simulated. '] : [h('strong', null, 'Nothing real is probed yet. '), 'An "evidence" scan reads address tables other devices already reported and sends nothing. The real active probe is not built; it must first be validated on one range with your authorisation. '],
    '"No response" does not mean down: an address may simply not answer.'));

  // ------------------------------------------------------------------ ranges (the allowlist)
  function rangeDialog() {
    const cidr = inp('', { placeholder: 'e.g. 10.205.64.0/24' }), name = inp(''), notes = inp('');
    openModal({ title: 'Add range', lead: 'Added NOT allowed for scanning. Only private IPv4 ranges (up to a /22) can ever be listed.', body: h('div', null, field('Range', cidr, 'The network address with its prefix.'), field('Name', name), field('Notes', notes)),
      actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/subnets', { cidr: cidr.value, name: name.value, notes: notes.value }).then(() => { toast('Range added (not allowed yet)'); load(); }) }] });
  }

  function scanDialog(s) {
    const cidr = inp(s.cidr), method = sel(Object.keys(ov.methods).map((k) => [k, k === 'evidence' ? 'Evidence (reads tables, sends nothing)' : 'Active probe']), 'evidence'), rate = inp(ov.limits.default_rate, { inputmode: 'numeric' });
    const out = h('div', { class: 'mon-plan', 'aria-live': 'polite' }, h('p', { class: 'muted small' }, 'Run a dry-run first: it shows exactly what would happen and touches nothing.'));
    const req = () => ({ subnet_id: s.subnet_id, cidr: cidr.value, method: method.value, rate_pps: rate.value });
    const dry = async () => {
      try {
        const p = await send('/api/mon/scans/plan', req());
        out.replaceChildren(h('p', null, h('strong', null, `${p.to_check} address(es) would be checked`), ` out of ${p.addresses} in ${p.cidr}; ${p.excluded} excluded. ` + (p.sends_traffic ? `About ${p.estimated_seconds} s at ${p.rate_pps}/s.` : 'No traffic is sent.')), h('p', { class: 'muted small' }, p.note));
        launch.disabled = false;
      } catch (e) { out.replaceChildren(h('p', { class: 'field-err', role: 'alert' }, e.message)); launch.disabled = true; }
    };
    const launch = h('button', { class: 'btn primary', type: 'button', disabled: true, onClick: async () => { try { await send('/api/mon/scans', req()); m.close(); toast('Scan queued; the collector carries it out'); load(); } catch (e) { toast(e.message, 'bad'); } } }, 'Launch scan');
    [cidr, method, rate].forEach((el) => el.addEventListener('input', () => { launch.disabled = true; }));
    const m = openModal({ title: 'Scan ' + s.cidr, lead: s.name, body: h('div', null, field('Range to scan', cidr, 'May be smaller than the allowed range, never larger.'), field('Method', method), field('Rate (addresses per second)', rate, `${ov.limits.min_rate} to ${ov.limits.max_rate}. Applies to active probes.`),
      h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: dry }, 'Dry-run'), launch), out), actions: [{ label: 'Close' }] });
  }

  function rangesPanel() {
    const rows = ov.subnets.map((s) => h('tr', null, h('td', null, s.cidr), h('td', null, s.name), h('td', null, s.scan_allowed ? h('span', { class: 'badge ok' }, 'Allowed') : h('span', { class: 'badge mute' }, 'Not allowed')),
      h('td', null, h('div', { class: 'btn-row' }, can('admin') ? h('button', { class: 'btn ghost', type: 'button', onClick: () => act(() => send(`/api/mon/subnets/${s.subnet_id}/allow`, { allowed: !s.scan_allowed }), s.scan_allowed ? 'No longer allowed' : 'Allowed for scanning') }, s.scan_allowed ? 'Stop allowing' : 'Allow scanning') : null,
        can('scan') && s.scan_allowed ? h('button', { class: 'btn', type: 'button', onClick: () => scanDialog(s) }, icon('search'), 'Scan...') : null))));
    return panel('Ranges and the scan allowlist', { cls: 'span-12', flush: true, hint: 'only an allowed range can be scanned' }, can('admin') ? h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: rangeDialog }, icon('add'), 'Add range')) : null,
      rows.length ? table(['Range', 'Name', 'Scanning', ''], rows) : h('p', { class: 'empty' }, 'No ranges yet. Nothing can be scanned until an administrator adds a range and allows it.'));
  }

  // ------------------------------------------------------------------ exclusions
  function exclusionDialog() {
    const cidr = inp('', { placeholder: 'address or range, e.g. 10.205.64.9 or 10.205.64.0/29' }), why = inp('', { placeholder: 'e.g. fragile controller' });
    openModal({ title: 'Exclude from scans', lead: 'Excluded addresses are never touched, in any range.', body: h('div', null, field('Address or range', cidr), field('Reason', why)),
      actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/exclusions', { cidr: cidr.value, reason: why.value }).then(() => { toast('Exclusion added'); load(); }) }] });
  }

  function exclusionsPanel() {
    const rows = ov.exclusions.map((x) => h('tr', null, h('td', null, x.cidr), h('td', null, x.reason), h('td', null, x.active ? 'In force' : h('span', { class: 'muted' }, 'Switched off')),
      h('td', null, can('admin') ? h('button', { class: 'btn ghost', type: 'button', onClick: () => act(() => send(`/api/mon/exclusions/${x.exclusion_id}/active`, { active: !x.active }), x.active ? 'Exclusion switched off' : 'Exclusion in force') }, x.active ? 'Switch off' : 'Switch on') : '')));
    return panel('Exclusions', { cls: 'span-12', flush: true, hint: 'never deleted, only switched off' }, can('admin') ? h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: exclusionDialog }, icon('add'), 'Add exclusion')) : null,
      rows.length ? table(['Address or range', 'Reason', 'State', ''], rows) : h('p', { class: 'empty' }, 'None.'));
  }

  // ------------------------------------------------------------------ scans and results
  async function openScan(s) {
    const d = await get(`/api/mon/scans/${s.scan_id}`);
    const stateSel = sel([['', 'All results'], ...Object.entries(d.labels).map(([k, v]) => [k, v])], ''), un = h('input', { type: 'checkbox' });
    const tbl = h('div', null);
    const fill = async () => {
      const q = new URLSearchParams({ state: stateSel.value, unmanaged: un.checked ? '1' : '0' });
      const r = await get(`/api/mon/scans/${s.scan_id}/results?${q}`);
      tbl.replaceChildren(r.rows.length ? table(['Address', 'Result', 'Known asset', 'MAC', 'Round trip', 'When'], r.rows.map((x) => h('tr', null, h('td', null, x.addr), h('td', null, badge(RES, x.state)), h('td', null, x.hostname || ((x.state === 'responded' || x.state === 'seen') ? h('span', { class: 'badge warn' }, 'Not in inventory') : '—')),
        h('td', null, x.mac || '—'), h('td', null, x.rtt_ms != null ? `${x.rtt_ms} ms` : '—'), h('td', null, when(x.seen_at))))) : h('p', { class: 'empty' }, 'No addresses match.'));
    };
    [stateSel, un].forEach((el) => el.addEventListener('change', () => fill().catch((e) => toast(e.message, 'bad'))));
    const c = d.counts, cmp = d.compared_with;
    openModal({ title: `Scan of ${d.cidr}`, wide: true, lead: `${d.method === 'evidence' ? 'Evidence (nothing sent)' : 'Active probe'} - ${d.done_count} of ${d.total} addresses - ${STATE[d.state][1]}`, body: h('div', null,
      d.note ? h('p', { class: 'mon-banner live' }, icon('information'), d.note) : null,
      h('p', null, Object.entries(c).map(([k, n]) => `${n} ${RES[k][1].toLowerCase()}`).join(' - ') || 'No results yet.', d.unmanaged ? `  -  ${d.unmanaged} answering or seen but not in the inventory` : ''),
      cmp ? h('p', { class: 'muted small' }, `Compared with scan ${cmp.scan_id} (${when(cmp.when)}): ${cmp.appeared.length} newly answering${cmp.appeared.length ? ' (' + cmp.appeared.slice(0, 8).join(', ') + ')' : ''}; ${cmp.no_longer_answering.length} no longer answering (not proof they are down)${cmp.no_longer_answering.length ? ' (' + cmp.no_longer_answering.slice(0, 8).join(', ') + ')' : ''}.`) : null,
      h('div', { class: 'btn-row' }, stateSel, checkOpt(un, 'Only addresses not in the inventory')), tbl), actions: [{ label: 'Close' }] });
    fill().catch((e) => toast(e.message, 'bad'));
  }

  function scansPanel() {
    const rows = ov.scans.map((s) => { const pct = s.total ? Math.round((100 * s.done_count) / s.total) : 0;
      return h('tr', null, h('td', null, h('button', { class: 'link-btn', type: 'button', onClick: () => openScan(s).catch((e) => toast(e.message, 'bad')) }, `#${s.scan_id} ${s.cidr}`)), h('td', null, s.method === 'evidence' ? 'Evidence' : 'Active'),
        h('td', null, badge(STATE, s.state), s.note ? h('div', { class: 'muted small' }, s.note) : null), h('td', null, `${s.done_count} / ${s.total} (${pct}%)`), h('td', null, s.requested_by), h('td', null, when(s.created_at)),
        h('td', null, can('scan') ? h('div', { class: 'btn-row' }, s.state === 'running' ? h('button', { class: 'btn ghost', type: 'button', onClick: () => act(() => send(`/api/mon/scans/${s.scan_id}/pause`, {}), 'Paused') }, 'Pause') : null,
          s.state === 'paused' ? h('button', { class: 'btn ghost', type: 'button', onClick: () => act(() => send(`/api/mon/scans/${s.scan_id}/resume`, {}), 'Resumed') }, 'Resume') : null,
          s.state === 'running' || s.state === 'paused' ? h('button', { class: 'btn danger', type: 'button', onClick: () => act(() => send(`/api/mon/scans/${s.scan_id}/cancel`, {}), 'Cancelled') }, 'Cancel') : null) : '')); });
    return panel('Scans', { cls: 'span-12', flush: true, hint: 'one scan at a time; the collector carries it out' }, rows.length ? table(['Scan', 'Method', 'State', 'Progress', 'By', 'Started', ''], rows) : h('p', { class: 'empty' }, 'No scans yet.'));
  }

  load();
  return { destroy() { dead = true; clearTimeout(timer); } };
}
