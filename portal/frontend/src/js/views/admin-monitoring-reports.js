// Monitoring reports: disk capacity with an honest forecast, the monitoring audit trail, and CSV exports.
// A forecast appears only with enough history and a clear trend, always with its method and a range; otherwise the page says why there is none.
import { get } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { when } from '../core/format.js';
import { errorBlock, pageHead, panel } from './common.js';

const table = (heads, rows) => h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' }, h('thead', null, h('tr', null, heads.map((t) => h('th', { scope: 'col' }, t)))), h('tbody', null, rows)));
const gb = (b) => (b / 1024 ** 3).toFixed(1) + ' GB';
const d1 = (v) => (v == null ? '' : v >= 365 ? '365+' : Math.round(v));
const EXPORTS = [['assets', 'Assets and last measurement', 'export'], ['alerts', 'Alerts, last 90 days', 'export'], ['capacity', 'Disk capacity and forecast', 'export'], ['audit', 'Monitoring audit trail (latest 500)', 'audit']];
let fid = 0;
const field = (label, input) => { const id = 'rp-f' + (++fid); input.id = id; return h('div', { class: 'frow' }, h('label', { class: 'flabel', for: id }, label), input); };

function forecastCell(f) {
  if (f.status === 'ok') {
    const range = `${d1(f.days_soon)} to ${f.late_open_ended ? 'no limit (the trend is uncertain)' : d1(f.days_late)} days`;
    return [h('strong', null, `about ${d1(f.days_mid)} days${f.beyond_horizon ? ' or more' : ''}`), h('div', { class: 'muted small' }, `Range ${range}. Straight-line estimate, not a promise (fit ${f.r2.toFixed(2)}).`)];
  }
  return h('span', { class: 'muted' }, f.why);
}

export function mountMonitoringReports(root) {
  let dead = false, grants = [], page = 0;
  const body = h('div', { class: 'grid' });
  root.append(h('div', { class: 'page' }, pageHead('Monitoring reports', 'Capacity, the audit trail and CSV exports.'), body));
  const filters = { action: '', user: '', q: '' };

  async function load() {
    try {
      const me = await get('/api/mon/me');
      grants = me.grants;
      const cap = await get('/api/mon/capacity');
      const aud = grants.includes('audit') ? await get('/api/mon/audit?' + new URLSearchParams({ ...filters, limit: 50, offset: page * 50 })) : null;
      if (dead) return;
      const r = cap.rules;
      const banner = h('div', { class: 'mon-banner ' + (cap.mode === 'demo' ? 'demo' : 'live') + ' span-12', role: 'status' }, icon(cap.mode === 'demo' ? 'warning' : 'information'), h('div', null,
        cap.mode === 'demo' ? [h('strong', null, 'DEMO DATA. '), 'Fictional hosts. '] : null,
        `A disk forecast needs at least ${r.min_days} days of history and a clear trend; the date it gives is when free space would reach zero if the last ${r.window_days} days continued, shown as a range and never beyond ${r.horizon_days} days.`));
      const caps = cap.volumes.length ? table(['Host', 'Volume', 'Free now', 'Change over history', 'History', 'Forecast: free space reaches zero in'], cap.volumes.map((v) => h('tr', null, h('td', null, v.hostname), h('td', null, v.volume), h('td', null, gb(v.free_now)),
        h('td', null, (v.change_bytes >= 0 ? '+' : '-') + gb(Math.abs(v.change_bytes))), h('td', null, `${((new Date(v.last_seen) - new Date(v.first_seen)) / 86400000).toFixed(1)} days, ${v.points} points`), h('td', null, forecastCell(v.forecast)))))
        : h('p', { class: 'muted pad' }, 'No disk measurements yet. Switch on Windows monitoring for a server (Inventory).');
      const exp = h('div', { class: 'btn-row pad' }, ...EXPORTS.filter(([, , g]) => grants.includes(g) && (g !== 'audit' || grants.includes('export'))).map(([k, t]) => h('a', { class: 'btn', href: `/api/mon/export/${k}`, download: `monitoring_${k}.csv` }, 'Download: ' + t)));
      const kids = [banner, h('div', { class: 'span-12' }, panel('Disk capacity', { hint: 'Free space, with a forecast only where the history supports one', flush: true }, caps))];
      if (grants.includes('export')) kids.push(h('div', { class: 'span-12' }, panel('Exports', { hint: 'Every download is recorded in the activity log' }, exp)));
      if (aud) {
        const act = h('select', null, h('option', { value: '' }, 'All actions'), ...aud.actions.map((a) => h('option', { value: a, selected: a === filters.action }, a)));
        const usr = h('input', { type: 'text', value: filters.user, placeholder: 'User' }), q = h('input', { type: 'text', value: filters.q, placeholder: 'Text in target or detail' });
        const go = () => { filters.action = act.value; filters.user = usr.value.trim(); filters.q = q.value.trim(); page = 0; load(); };
        const rows = table(['When', 'User', 'Action', 'Target', 'Detail', 'Result'], aud.rows.map((x) => h('tr', null, h('td', null, when(x.at)), h('td', null, x.username || ''), h('td', null, x.action), h('td', null, x.target || ''),
          h('td', { class: 'mon-target' }, x.detail ? JSON.stringify(x.detail) : ''), h('td', null, x.ok ? 'ok' : 'failed'))));
        const pager = h('div', { class: 'btn-row pad' }, h('button', { class: 'btn', type: 'button', disabled: page === 0, onClick: () => { page--; load(); } }, 'Newer'), h('span', { class: 'muted small' }, ` ${aud.total} entries, page ${page + 1} `),
          h('button', { class: 'btn', type: 'button', disabled: (page + 1) * 50 >= aud.total, onClick: () => { page++; load(); } }, 'Older'));
        kids.push(h('div', { class: 'span-12' }, panel('Monitoring audit trail', { hint: 'Read-only. Secret-looking values are hidden.', flush: true },
          h('div', { class: 'btn-row pad' }, field('Action', act), field('User', usr), field('Search', q), h('button', { class: 'btn primary', type: 'button', onClick: go }, 'Filter')), aud.rows.length ? rows : h('p', { class: 'muted pad' }, 'No matching entries.'), pager)));
      }
      body.replaceChildren(...kids);
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }
  load();
  return { destroy() { dead = true; } };
}
