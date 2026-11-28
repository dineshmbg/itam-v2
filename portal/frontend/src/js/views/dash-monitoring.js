// Monitoring dashboard: the must-have figures for each category (availability, alerts, servers, network, Hyper-V, capacity, coverage, monitoring health).
// Every figure comes with its definition. Only fresh measurements count; "no response" is never "down"; refused or unsupported values are missing, not zero.
// Colour is spent only on figures that need attention; a healthy zero stays plain ink.
import { get } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { clock, int } from '../core/format.js';
import { barRows, errorBlock, kpiStrip, loading, pageHead } from './common.js';

// [key, title, what it covers, grid span, the figure that says whether any data has arrived at all]
const SECTIONS = [
  ['availability', 'Availability', 'Ping and TCP checks', 'span-6', (k) => k.answering.value + k.no_response.value],
  ['alerts', 'Alerts', 'Open, unacknowledged, response times', 'span-6', null],
  ['servers', 'Servers', 'Windows load, memory, disks, services', 'span-12', (k) => k.servers_reporting.value],
  ['network', 'Network', 'Switches and routers over SNMP', 'span-6', (k) => k.devices_reporting.value],
  ['hyperv', 'Hyper-V', 'Virtual machines and checkpoints', 'span-6', (k) => k.vms_running.value + k.vms_off.value],
  ['capacity', 'Capacity', 'Disks forecast to fill up', 'span-6', (k) => k.disks_forecast_ok.value + k.disks_no_history.value],
  ['coverage', 'Coverage', 'What is monitored, and what is not yet', 'span-6', null],
  ['health', 'Monitoring health', 'Is the monitoring itself working?', 'span-12', null],
];
const MAX_COLS = { 'span-12': 6, 'span-6': 3 };
const ICO = { warn: 'warning--alt--filled', bad: 'error--filled' };
const fmt = (v) => (typeof v === 'number' ? int(v) : v ?? '—');
const attention = (k) => k.tone === 'warn' || k.tone === 'bad';

function figure(k) {
  const tone = attention(k) ? k.tone : null;
  return h('div', { class: 'mfig', 'data-tone': tone, title: k.definition },
    h('span', { class: 'mfig-l' }, tone ? icon(ICO[tone]) : null, k.label),
    h('span', { class: 'mfig-v' }, fmt(k.value)),
    h('span', { class: 'mfig-s', title: k.sub || '' }, k.sub || ' '));
}

// rows as even as possible; the last figure stretches across what is left, so no row ends ragged
function figs(kpis, max) {
  const n = kpis.length, rows = Math.ceil(n / max), cols = Math.ceil(n / rows);
  const grid = h('div', { class: 'mfigs', style: { '--cols': cols } }, kpis.map(figure));
  const rest = rows * cols - n;
  if (rest) grid.lastChild.style.setProperty('--span', rest + 1);
  return grid;
}

function status(kpis, hasData) {
  const bad = kpis.filter((k) => k.tone === 'bad').length, warn = kpis.filter((k) => k.tone === 'warn').length;
  if (hasData === 0) return h('span', { class: 'mstat', 'data-tone': 'mute' }, 'No data yet');
  if (bad) return h('span', { class: 'mstat', 'data-tone': 'bad' }, icon(ICO.bad), `${bad + warn} need attention`);
  if (warn) return h('span', { class: 'mstat', 'data-tone': 'warn' }, icon(ICO.warn), `${warn} to watch`);
  return h('span', { class: 'mstat', 'data-tone': 'ok' }, icon('checkmark--filled'), 'All clear');
}

function howCounted(kpis, extra) {
  return h('details', { class: 'mon-how' }, h('summary', null, 'How these are counted'),
    h('dl', null, ...kpis.flatMap((k) => [h('dt', null, k.label), h('dd', null, k.definition)])), extra ? h('p', { class: 'muted small' }, extra) : null);
}

function lists(sec) {
  const all = sec.lists || (sec.list ? [sec.list] : []);
  const shown = all.filter((l) => l.rows.length);
  if (!shown.length) return null;
  return h('div', { class: 'mon-lists' }, shown.map((l) => h('div', { class: 'mon-list' }, h('h3', null, l.title + (l.unit && l.rows.some((r) => r.n) ? ` (${l.unit})` : '')),
    l.rows.every((r) => r.n === 0) ? h('ul', { class: 'plain' }, l.rows.map((r) => h('li', null, r.label)))
      : barRows(l.rows.map((r) => ({ label: r.label, n: r.n }))))));
}

function card([key, title, hint, span, dataFn], d) {
  const sec = d[key], byId = Object.fromEntries(sec.kpis.map((k) => [k.id, k]));
  const has = dataFn ? dataFn(byId) : null;
  return h('section', { class: 'mcard ' + span, 'aria-labelledby': 'mc-' + key },
    h('header', { class: 'mcard-h' }, h('div', null, h('h2', { id: 'mc-' + key }, title), h('p', null, hint)), status(sec.kpis, has)),
    figs(sec.kpis, MAX_COLS[span] || 3),
    lists(sec),
    howCounted(sec.kpis, key === 'servers' || key === 'network' ? `Limits used: ${Object.entries(d.limits).map(([k, v]) => `${k.replace(/_/g, ' ')} ${v}`).join(', ')}.` : null));
}

export function mountMonitoringDash(root) {
  let dead = false, timer = null;
  const sub = h('span', null, '');
  const body = h('div', { class: 'grid mcards' });
  const tools = [h('a', { class: 'btn primary', href: '#/admin/monitoring-alerts' }, icon('warning'), 'Alerts'), h('a', { class: 'btn', href: '#/admin/monitoring-inventory' }, icon('data--base'), 'Inventory'),
    h('a', { class: 'btn', href: '#/admin/monitoring-reports' }, icon('report'), 'Reports')];
  root.append(h('div', { class: 'page', 'data-mod': 'mon' }, pageHead('Monitoring', sub, tools), h('div', { id: 'kpis' }), body));
  body.append(loading());

  async function load() {
    clearTimeout(timer);
    try {
      const d = await get('/api/mon/dashboard');
      if (dead) return;
      const pick = (sec, id) => d[sec].kpis.find((k) => k.id === id);
      const head = ['coverage:assets_on', 'availability:answering', 'alerts:alerts_critical', 'alerts:alerts_unacked', 'network:ports_down', 'health:collectors_ok']
        .map((x) => pick(...x.split(':'))).filter(Boolean);
      const strip = kpiStrip(head.map((k) => ({ id: k.id, label: k.label, value: fmt(k.value), sub: k.sub || '', tone: attention(k) ? k.tone : null, ico: attention(k) ? ICO[k.tone] : null })));
      head.forEach((k) => { const c = strip.querySelector(`[data-id="${k.id}"]`); if (c) c.title = k.definition; });
      strip.id = 'kpis';
      root.querySelector('#kpis').replaceWith(strip);
      sub.textContent = `${d.mode === 'demo' ? 'Demo data - fictional network. ' : ''}${d.newest ? 'Newest measurement ' + clock(d.newest) : 'No fresh measurement'}. ${d.fresh_rule}`;
      const cards = SECTIONS.map((s) => card(s, d));
      if (d.mode === 'demo') cards.unshift(h('div', { class: 'mon-banner demo span-12', role: 'status' }, icon('warning'), h('div', null, h('strong', null, 'Demo data. '), 'Switch the mode back to live on the Monitoring page when you are done.')));
      body.replaceChildren(...cards);
      timer = setTimeout(() => { if (!dead) load(); }, 60000);
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }
  load();
  return { destroy() { dead = true; clearTimeout(timer); }, onLive() {} };
}
