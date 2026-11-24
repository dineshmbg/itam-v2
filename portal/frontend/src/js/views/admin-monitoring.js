// Monitoring: mode (live / demo), assets with what was measured and how recent it is, collector health, coverage matrix, and who may do what.
// Honest by design: simulated data is labelled, silence is Stale/Unknown (never healthy), a refused measurement is never a zero.
import { get, send } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { when } from '../core/format.js';
import { toast } from '../ui/toast.js';
import { openModal } from '../ui/modal.js';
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
  holder.append(pageHead('Monitoring', 'Built and tested on simulated data. No real server or device is connected yet.'), banner, body);

  async function load() {
    try {
      const [me, status, caps, assets] = await Promise.all([get('/api/mon/me'), get('/api/mon/status'), get('/api/mon/capabilities'), get('/api/mon/assets')]);
      let people = null;
      try { people = await get('/api/mon/grants'); } catch { /* only administrators may see this panel */ }
      if (dead) return;
      draw(me, status, caps, people, assets);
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
      h('td', null, h('span', { class: 'badge mute' }, icon(r.status === 'simulated' ? 'in-progress' : 'time'), r.status === 'simulated' ? 'Simulated only' : r.status === 'planned' ? `Planned (${r.delivered_in})` : 'Available')), h('td', null, r.limits || '—')));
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

  const DATA = { fresh: ['ok', 'checkmark--filled', 'Data arriving'], stale: ['warn', 'warning', 'Stale - data stopped'], unknown: ['mute', 'help', 'Unknown - nothing received'], unmonitored: ['mute', 'close--outline', 'Not monitored'] };
  const QUALITY = { ok: '', denied: 'Permission denied', unsupported: 'Not supported', failed: 'Failed', partial: 'Partial' };
  const dataBadge = (k) => { const d = DATA[k]; return h('span', { class: 'badge ' + d[0] }, icon(d[1]), d[2]); };
  const num = (m) => (m.value == null ? '—' : m.unit === 'bytes' ? `${(m.value / 1024 ** 3).toFixed(1)} GB` : m.unit === 'seconds' ? `${(m.value / 86400).toFixed(1)} days` : m.unit === 'bool' ? (m.value ? 'Yes' : 'No') : m.unit === 'state' ? (m.value ? 'Running' : 'Not running') : `${Math.round(m.value * 10) / 10} ${m.unit}`);

  async function openAsset(a) {
    try {
      const d = await get(`/api/mon/assets/${a.asset_id}`);
      const mrows = d.metrics.map((m) => h('tr', null, h('td', null, m.name, m.instance ? ` (${m.instance})` : ''), h('td', null, m.quality === 'ok' ? num(m) : h('span', { class: 'badge warn' }, icon('warning'), QUALITY[m.quality] || m.quality)),
        h('td', null, when(m.ts)), h('td', null, h('span', { class: 'badge ' + (m.freshness === 'ok' ? 'ok' : 'warn') }, m.freshness === 'ok' ? 'Current' : 'Stale')), h('td', null, m.source === 'simulated' ? h('span', { class: 'badge mute' }, 'Simulated') : m.source)));
      const frows = d.facts.map((f) => h('tr', null, h('td', null, f.key), h('td', null, f.value), h('td', null, f.source === 'simulated' ? 'Simulated' : f.source), h('td', null, when(f.observed_at))));
      const t = d.targets[0];
      openModal({ title: d.asset.hostname, lead: d.mode === 'demo' ? 'Demo asset - every number below is simulated.' : 'Latest value of each measurement, with where and when it came from.', wide: true,
        body: h('div', null,
          t ? h('p', { class: 'muted small' }, `Polling every ${t.interval_s} s. Last attempt: ${t.last_poll_at ? when(t.last_poll_at) : 'never'}. Last success: ${t.last_ok_at ? when(t.last_ok_at) : 'never'}.`, t.last_error ? ` Last error: ${t.last_error}` : '') : h('p', { class: 'muted small' }, 'No monitoring is set up for this asset.'),
          mrows.length ? table(['Measurement', 'Value', 'Measured', 'Freshness', 'Source'], mrows) : h('p', { class: 'empty' }, 'No measurements received in the last 24 hours.'),
          frows.length ? [h('h3', null, 'What the source reported about it'), table(['Item', 'Value', 'Source', 'Seen'], frows)] : null,
          h('p', { class: 'muted small' }, 'Health states (healthy / warning / critical) arrive with alert rules; until then this view shows only what was measured and how recent it is.')) });
    } catch (e) { toast(e.message, 'bad'); }
  }

  function assetsPanel(assets) {
    const rows = assets.rows.map((a) => h('tr', null,
      h('td', null, h('button', { class: 'link-btn', type: 'button', onClick: () => openAsset(a) }, a.hostname)), h('td', null, BYTYPE[a.asset_type] || a.asset_type), h('td', null, a.os_name || '—'),
      h('td', null, a.last_sample_at ? when(a.last_sample_at) : 'Never'), h('td', null, dataBadge(a.data)), h('td', null, a.last_error ? `${a.last_error} (${a.consecutive_failures} in a row)` : '—')));
    return panel('Assets', { cls: 'span-12', flush: true, hint: `${assets.total} in ${assets.mode} mode - ${assets.note}` },
      rows.length ? table(['Name', 'Type', 'Operating system', 'Last data', 'Data', 'Last poll problem'], rows) : h('p', { class: 'empty' }, 'No assets yet. Switch to demo data to see how this page will look.'));
  }

  function draw(me, status, caps, people, assets) {
    banner.replaceChildren(modeBanner(status, me.grants.includes('admin') && !!people));
    body.replaceChildren(summary(status), assetsPanel(assets), collectors(status), coverage(caps), ...(people ? [access(people)] : []));
  }

  load();
  return { destroy() { dead = true; } };
}
