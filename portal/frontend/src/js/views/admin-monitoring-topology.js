// Monitoring topology map (dev stage): drawn ONLY from what devices reported about themselves (LLDP/CDP neighbours, address tables).
// A solid line = both ends report each other; dashed = one side only (the other end may not speak LLDP/CDP); grey = evidence not refreshed recently. Never "down".
import { get } from '../core/api.js';
import { proper } from '../core/case.js';
import { h, icon } from '../core/dom.js';
import { when } from '../core/format.js';
import { errorBlock, pageHead, panel } from './common.js';

const NS = 'http://www.w3.org/2000/svg';
const s = (tag, attrs = {}, ...kids) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); kids.forEach((c) => e.append(c)); return e; };
const table = (heads, rows) => h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' }, h('thead', null, h('tr', null, heads.map((t) => h('th', { scope: 'col' }, t)))), h('tbody', null, rows)));
const W = 150, H = 44, GAP = 40, ROW = 130;

function draw(t) {
  const rows = [t.nodes.filter((n) => n.managed && n.type === 'NETWORK_DEVICE'), t.nodes.filter((n) => n.managed && n.type !== 'NETWORK_DEVICE'), t.nodes.filter((n) => !n.managed)].filter((r) => r.length);
  const width = Math.max(360, ...rows.map((r) => r.length * (W + GAP) + GAP)), pos = {};
  rows.forEach((r, i) => r.forEach((n, j) => { pos[n.id] = { x: (width - r.length * (W + GAP) + GAP) / 2 + j * (W + GAP), y: 20 + i * ROW }; }));
  const svg = s('svg', { viewBox: `0 0 ${width} ${rows.length * ROW + 20}`, width: '100%', role: 'img', 'aria-label': 'Network map drawn from device-reported neighbours' });
  for (const l of t.links) {
    const a = pos[l.from], b = pos[l.to], tip = l.ports.map((p) => `${p.on} ${p.port}${p.remote_port ? ' to ' + p.remote_port : ''}`).join('; ');
    svg.append(s('line', { x1: a.x + W / 2, y1: a.y + H / 2, x2: b.x + W / 2, y2: b.y + H / 2, class: 'topo-link' + (l.confirmed ? '' : ' one') + (l.stale ? ' stale' : '') },
      s('title', {}, `${tip} - ${l.confirmed ? 'both ends report this link' : 'reported by one end only'}${l.stale ? ' - evidence is old' : ''}`)));
  }
  for (const n of t.nodes) {
    const p = pos[n.id];
    svg.append(s('g', { class: 'topo-node' + (n.managed ? '' : ' unmanaged') }, s('rect', { x: p.x, y: p.y, width: W, height: H, rx: 5 }),
      s('text', { x: p.x + W / 2, y: p.y + 19, 'text-anchor': 'middle', class: 'nm' }, n.label.length > 20 ? n.label.slice(0, 19) + '…' : n.label),
      s('text', { x: p.x + W / 2, y: p.y + 35, 'text-anchor': 'middle', class: 'sub' }, n.managed ? (n.addr || proper(n.type.replace(/_/g, ' ').toUpperCase())) : 'not in the inventory')));
  }
  return svg;
}

export function mountMonitoringTopology(root) {
  let dead = false;
  const body = h('div', { class: 'grid' });
  root.append(h('div', { class: 'page' }, pageHead('Network map', 'Drawn only from what devices reported about themselves. Nothing is guessed and nothing is sent.'), body));
  async function load() {
    try {
      const t = await get('/api/mon/topology');
      if (dead) return;
      const sm = t.summary, name = (id) => t.nodes.find((n) => n.id === id).label;
      const banner = h('div', { class: 'mon-banner ' + (t.mode === 'demo' ? 'demo' : 'live') + ' span-12', role: 'status' }, icon(t.mode === 'demo' ? 'warning' : 'information'), h('div', null,
        t.mode === 'demo' ? [h('strong', null, 'DEMO DATA. '), 'A fictional network. '] : null,
        `${sm.nodes} devices, ${sm.links} links (${sm.confirmed} confirmed by both ends), ${sm.unmanaged_neighbours} neighbours not in the inventory. Dashed = one side only; grey = evidence older than ${Math.round(sm.stale_after_s / 60)} minutes (not the same as down).`));
      const map = t.nodes.length ? h('div', { class: 'topo-wrap' }, draw(t)) : h('p', { class: 'muted pad' }, 'No map yet: no device has reported neighbours or address tables. Switch on SNMP monitoring for a switch (Inventory) and its evidence will appear here.');
      const links = table(['From', 'To', 'Ports', 'Seen by', 'Last seen'], t.links.map((l) => h('tr', null, h('td', null, name(l.from)), h('td', null, name(l.to)), h('td', null, l.ports.map((p) => `${p.on} ${p.port}`).join(', ')),
        h('td', null, l.via.join('/').toUpperCase() + (l.confirmed ? ', both ends' : ', one end only')), h('td', null, when(l.last_seen) + (l.stale ? ' (old)' : '')))));
      const eps = table(['Switch', 'Port', 'VLAN', 'MAC', 'Address', 'Known as', 'Placement'], t.endpoints.map((e) => h('tr', null, h('td', null, e.switch), h('td', null, e.port || ''), h('td', null, e.vlan ?? ''), h('td', null, e.mac), h('td', null, e.ip || ''),
        h('td', null, e.name || (e.placement === 'access port' ? h('span', { class: 'badge warn' }, 'not in the inventory') : '')), h('td', null, e.placement + (e.stale ? ' (old)' : '')))));
      body.replaceChildren(banner, h('div', { class: 'span-12' }, panel('Map', { hint: 'Hover a line for its ports' }, map)),
        h('div', { class: 'span-12' }, panel('Links', { flush: true }, t.links.length ? links : h('p', { class: 'muted pad' }, 'No neighbour links reported.'))),
        h('div', { class: 'span-12' }, panel('Devices seen on switch ports', { hint: 'A device seen on a port with another switch behind it is "via uplink": it is not plugged into that port.', flush: true }, t.endpoints.length ? eps : h('p', { class: 'muted pad' }, 'No address-table evidence yet.'))));
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }
  load();
  return { destroy() { dead = true; } };
}
