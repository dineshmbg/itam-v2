// Monitoring dashboard: the must-have figures for each category (coverage, availability, servers, Hyper-V, network, alerts, capacity, monitoring health).
// Every figure comes with its definition. Only fresh measurements count; "no response" is never "down"; refused or unsupported values are missing, not zero.
import { get } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { clock, int } from '../core/format.js';
import { barRows, errorBlock, kpiStrip, loading, pageHead, panel } from './common.js';

const SECTIONS = [
  ['availability', 'Availability', 'Ping and TCP checks', 'span-8'],
  ['alerts', 'Alerts', 'Open, unacknowledged and response times', 'span-4'],
  ['servers', 'Servers', 'Windows: load, memory, disks, services, updates', 'span-8'],
  ['network', 'Network', 'Switches and routers over SNMP', 'span-4'],
  ['hyperv', 'Hyper-V', 'Virtual machines, checkpoints, replication', 'span-6'],
  ['capacity', 'Capacity', 'Disks forecast to fill up', 'span-6'],
  ['coverage', 'Coverage', 'What is monitored, and what is not yet', 'span-6'],
  ['health', 'Monitoring health', 'Is the monitoring itself working?', 'span-6'],
];
const ICO = { ok: 'checkmark--filled', warn: 'warning--alt--filled', bad: 'error--filled' };
const fmt = (v) => (typeof v === 'number' ? int(v) : v ?? '—');

function figures(kpis) {
  const strip = kpiStrip(kpis.map((k) => ({ id: k.id, label: k.label, value: fmt(k.value), sub: k.sub || '', tone: k.tone || null, ico: k.tone ? ICO[k.tone] : null })));
  strip.classList.add('compact');
  kpis.forEach((k) => { const c = strip.querySelector(`[data-id="${k.id}"]`); if (c) c.title = k.definition; });
  return strip;
}

function howCounted(kpis, extra) {
  return h('details', { class: 'mon-how' }, h('summary', null, 'How these are counted'),
    h('dl', null, ...kpis.flatMap((k) => [h('dt', null, k.label), h('dd', null, k.definition)])), extra ? h('p', { class: 'muted small' }, extra) : null);
}

function lists(sec) {
  const all = sec.lists || (sec.list ? [sec.list] : []);
  return all.filter((l) => l.rows.length).map((l) => h('div', { class: 'mon-list' }, h('h3', null, l.title + (l.unit && l.rows.some((r) => r.n) ? ` (${l.unit})` : '')),
    l.rows.every((r) => r.n === 0) ? h('ul', { class: 'plain' }, l.rows.map((r) => h('li', null, r.label)))
      : barRows(l.rows.map((r) => ({ label: r.label, n: r.n })))));
}

export function mountMonitoringDash(root) {
  let dead = false, timer = null;
  const sub = h('span', null, '');
  const body = h('div', { class: 'grid' });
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
      const head = ['coverage:assets_on', 'availability:answering', 'availability:no_response', 'alerts:alerts_critical', 'alerts:alerts_unacked', 'network:ports_down', 'health:collectors_ok']
        .map((x) => pick(...x.split(':'))).filter(Boolean);
      const strip = kpiStrip(head.map((k) => ({ id: k.id, label: k.label, value: fmt(k.value), sub: k.sub || '', tone: k.tone || null, ico: k.tone ? ICO[k.tone] : null })));
      head.forEach((k) => { const c = strip.querySelector(`[data-id="${k.id}"]`); if (c) c.title = k.definition; });
      strip.id = 'kpis';
      root.querySelector('#kpis').replaceWith(strip);
      sub.textContent = `${d.mode === 'demo' ? 'DEMO DATA - fictional network. ' : ''}Updated ${clock(Date.now())}. ${d.fresh_rule}`;
      body.replaceChildren(
        d.mode === 'demo' ? h('div', { class: 'mon-banner demo span-12', role: 'status' }, icon('warning'), h('div', null, h('strong', null, 'Demo data. '), 'Switch the mode back to live on the Monitoring page when you are done.')) : null,
        ...SECTIONS.map(([key, title, hint, span]) => {
          const sec = d[key];
          return h('div', { class: span }, panel(title, { hint, cls: 'mon-cat' }, figures(sec.kpis), ...lists(sec), howCounted(sec.kpis, key === 'servers' || key === 'network' ? `Limits used: ${Object.entries(d.limits).map(([k, v]) => `${k.replace(/_/g, ' ')} ${v}`).join(', ')}.` : null)));
        }));
      timer = setTimeout(() => { if (!dead) load(); }, 60000);
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }
  load();
  return { destroy() { dead = true; clearTimeout(timer); }, onLive() {} };
}
