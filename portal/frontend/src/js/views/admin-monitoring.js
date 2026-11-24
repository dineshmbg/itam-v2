// Monitoring (Phase 1 foundation): mode (live / demo), collector health, coverage matrix, and who may do what.
// Honest by design: nothing is collected yet, so the page says so; silence from a collector is shown as Stale/Unknown, never as healthy.
import { get, send } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { when } from '../core/format.js';
import { toast } from '../ui/toast.js';
import { errorBlock, pageHead, panel } from './common.js';

const FRESH = { ok: ['ok', 'checkmark--filled', 'Heartbeat recent'], stale: ['warn', 'warning', 'Stale - no recent heartbeat'], unknown: ['mute', 'help', 'Unknown - never heard from'] };
const GRANT_TEXT = { view: 'View', ack: 'Acknowledge', configure: 'Configure', scan: 'Scan', admin: 'Administer', export: 'Export', audit: 'Audit trail' };
const BYTYPE = { PHYSICAL_SERVER: 'Physical servers', VIRTUAL_MACHINE: 'Virtual machines', HYPERVISOR: 'Hypervisors', NETWORK_DEVICE: 'Network devices', STORAGE: 'Storage' };

const table = (heads, rows) => h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' }, h('thead', null, h('tr', null, heads.map((t) => h('th', { scope: 'col' }, t)))), h('tbody', null, rows)));

export function mountMonitoring(root) {
  let dead = false;
  const holder = h('div', { class: 'page' });
  const body = h('div', { class: 'grid' });
  const banner = h('div');
  root.append(holder);
  holder.append(pageHead('Monitoring', 'Foundation only: nothing is being collected from any server or device yet.'), banner, body);

  async function load() {
    try {
      const [me, status, caps] = await Promise.all([get('/api/mon/me'), get('/api/mon/status'), get('/api/mon/capabilities')]);
      let people = null;
      try { people = await get('/api/mon/grants'); } catch { /* only administrators may see this panel */ }
      if (dead) return;
      draw(me, status, caps, people);
    } catch (e) { if (!dead) { banner.replaceChildren(); body.replaceChildren(errorBlock(e, load)); } }
  }

  function modeBanner(status, canSwitch) {
    const demo = status.mode === 'demo';
    const btn = canSwitch ? h('button', { class: 'btn', type: 'button', onClick: async () => {
      try { await send('/api/mon/mode', { mode: demo ? 'live' : 'demo' }); toast(demo ? 'Switched to live mode' : 'Switched to demo mode'); load(); } catch (e) { toast(e.message, 'bad'); }
    } }, demo ? 'Switch to live' : 'Switch to demo data') : null;
    const none = !status.assets.monitored && !status.collectors.length;
    return h('div', { class: 'mon-banner ' + (demo ? 'demo' : 'live'), role: 'status' }, icon(demo ? 'warning' : 'information'),
      h('div', null, demo ? [h('strong', null, 'DEMO DATA. '), 'These devices are fictional. They are not your infrastructure and nothing here is measured.']
        : [h('strong', null, 'Live mode. '), none ? 'No monitoring source is connected yet, so there is nothing to show as healthy or down.' : 'Only data from connected sources is shown; anything silent is marked Stale or Unknown.']), btn);
  }

  function summary(status) {
    const k = Object.fromEntries(status.kpis.map((x) => [x.kpi_id, x]));
    const tile = (label, value, def) => h('div', { class: 'mon-tile' }, h('div', { class: 'v' }, String(value)), h('div', { class: 'l' }, label), h('div', { class: 'd' }, def));
    const types = Object.entries(status.assets.by_type).map(([t, n]) => `${BYTYPE[t] || t}: ${n}`).join(' · ') || 'No assets recorded yet';
    return panel('Inventory at a glance', { cls: 'span-12', hint: 'each figure says how it is counted' }, h('div', { class: 'mon-tiles' },
      tile(k.assets_total.label, status.assets.total, k.assets_total.definition + ' ' + types),
      tile(k.assets_monitored.label, status.assets.monitored, k.assets_monitored.definition),
      tile('Collectors with a recent heartbeat', `${status.collectors_ok} of ${status.collectors.length}`, 'A collector is healthy only if it reported within three of its own intervals. No collector is not the same as a healthy one.')));
  }

  function collectors(status) {
    const rows = status.collectors.map((c) => { const f = FRESH[c.freshness]; return h('tr', null,
      h('td', null, c.name), h('td', null, c.version || '—'), h('td', null, c.host || '—'),
      h('td', null, c.last_heartbeat_at ? when(c.last_heartbeat_at) : 'Never'),
      h('td', null, h('span', { class: 'badge ' + f[0] }, icon(f[1]), f[2])),
      h('td', null, c.last_error ? [c.last_error, ' ', h('span', { class: 'muted small' }, when(c.last_error_at))] : '—')); });
    return panel('Collectors', { cls: 'span-12', flush: true, hint: 'separate process, own database role' },
      rows.length ? table(['Name', 'Version', 'Host', 'Last heartbeat', 'State', 'Last error'], rows)
        : h('p', { class: 'empty' }, 'No collector has reported yet. The collector is installed separately - see deploy/quadlet/itam-collector.container.example.'));
  }

  function coverage(caps) {
    const rows = caps.rows.map((r) => h('tr', null, h('td', null, r.adapter_label), h('td', null, r.metric), h('td', null, r.unit), h('td', null, `${r.interval_s} s`),
      h('td', null, h('span', { class: 'badge mute' }, icon('time'), r.status === 'planned' ? `Planned (${r.delivered_in})` : 'Available')), h('td', null, r.limits || '—')));
    return panel('Coverage: what can be monitored', { cls: 'span-12', flush: true, hint: caps.status_note }, table(['Source', 'Metric', 'Unit', 'Default interval', 'Status', 'Limits'], rows));
  }

  function access(people) {
    const rows = people.people.map((p) => {
      const boxes = people.grants.map((g) => { const id = `mg-${p.username}-${g}`; const i = h('input', { type: 'checkbox', id, 'data-g': g }); i.checked = p.grants.includes(g);
        return h('label', { class: 'mon-g', for: id }, i, GRANT_TEXT[g] || g); });
      const save = h('button', { class: 'btn', type: 'button', onClick: async () => {
        const grants = boxes.map((b) => b.firstChild).filter((i) => i.checked).map((i) => i.dataset.g);
        try { await send('/api/mon/grants', { username: p.username, grants }); toast(`Access saved for ${p.username}`); } catch (e) { toast(e.message, 'bad'); }
      } }, icon('save'), 'Save');
      return h('tr', null, h('td', null, h('strong', null, p.username), h('div', { class: 'muted small' }, p.display_name || '')), h('td', null, p.role === 'ADMIN' ? 'Administrator: has all access' : h('div', { class: 'mon-gs' }, boxes)), h('td', null, p.role === 'ADMIN' ? '' : save));
    });
    return panel('Who may do what', { cls: 'span-12', flush: true, hint: 'administrators only; every change is written to the activity log' }, table(['Person', 'Monitoring access', ''], rows));
  }

  function draw(me, status, caps, people) {
    banner.replaceChildren(modeBanner(status, me.grants.includes('admin') && !!people));
    body.replaceChildren(summary(status), collectors(status), coverage(caps), ...(people ? [access(people)] : []));
  }

  load();
  return { destroy() { dead = true; } };
}
