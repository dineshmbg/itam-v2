// Network scanner: approved ranges only, an explicit preview before every scan, progress with collector health, a device table with honest statuses,
// a device panel with probe evidence and POSSIBLE register matches (never applied), exports, and the allowlist / exclusions for administrators.
// Honest by design: "No response" is never "down"; a silent new address is counted, not shown as a device; MAC only from a Layer-2 source;
// VLAN and wired/wireless are "Unknown" because no switch or wireless-controller integration exists. All rules are enforced on the server (mon_scan).
import { get, send } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { int, when } from '../core/format.js';
import { toast } from '../ui/toast.js';
import { openModal } from '../ui/modal.js';
import { openDrawer } from '../ui/drawer.js';
import { checkOpt, errorBlock, loading, pageHead, panel } from './common.js';

const table = (heads, rows, cls = '') => h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl ' + cls }, h('thead', null, h('tr', null, heads)), h('tbody', null, rows)));
const th = (t) => h('th', { scope: 'col' }, t);
let fid = 0;
const field = (label, input, hint) => { const id = 'sc-f' + (++fid); input.id = id; return h('div', { class: 'frow' }, h('label', { class: 'flabel', for: id }, label), input, hint ? h('div', { class: 'hint' }, hint) : null); };
const inp = (v = '', props = {}) => h('input', { type: 'text', value: String(v ?? ''), ...props });
const sel = (opts, cur) => h('select', null, ...opts.map(([v, t]) => h('option', { value: v, selected: String(v) === String(cur ?? '') }, t)));
const box = (on) => h('input', { type: 'checkbox', checked: !!on });
const mono = (v, empty = '—') => (v ? h('span', { class: 'mono' }, v) : h('span', { class: 'muted' }, empty));
const STATE = { running: ['warn', 'Running'], paused: ['mute', 'Paused'], cancelled: ['mute', 'Cancelled'], done: ['ok', 'Finished'], failed: ['bad', 'Stopped'] };
// status: colour AND words; grey for anything that is not a conclusion
const ST = { reachable: ['--c-ok', 'Reachable'], seen: ['--c-ok', 'Seen in an address table'], unreachable: ['--c-bad', 'Unreachable'], no_response: ['--c-text-3', 'No response'],
  unknown: ['--c-text-3', 'Unknown / not checked'], excluded: ['--c-text-3', 'Excluded'], not_seen: ['--c-text-3', 'Not seen'] };
const status = (s) => h('span', { class: 'ns-st' }, h('i', { class: 'cls-dot', style: { background: `var(${ST[s][0]})` }, 'aria-hidden': 'true' }), ST[s][1]);
const PORT = { open: ['ok', 'Open'], closed: ['mute', 'Closed'], filtered: ['warn', 'Filtered (no answer)'], unknown: ['mute', 'Unknown'] };
const badge = (m, k) => h('span', { class: 'badge ' + m[k][0] }, m[k][1]);
const secs = (n) => (n == null ? '—' : n < 90 ? `${n} s` : `${Math.round(n / 60)} min`);

export function mountMonitoringScan(root) {
  let dead = false, grants = [], ov = null, timer = null, cur = null;
  const state = { status: '', q: '', within: '', port: '', devices: true, sort: 'addr', desc: false, offset: 0 };
  const PAGE = 50;
  const head = h('span', null, 'Find devices on approved ranges, see which services answer, and export what was found.');
  const body = h('div', { class: 'grid' }, loading());
  root.append(h('div', { class: 'page' }, pageHead('Network scanner', head), body));
  const can = (g) => grants.includes(g);
  const act = async (fn, ok) => { try { await fn(); toast(ok); load(); } catch (e) { toast(e.message, 'bad'); } };

  async function load() {
    clearTimeout(timer);
    try {
      const [me, o] = await Promise.all([get('/api/mon/me'), get('/api/mon/scanner')]);
      if (dead) return;
      grants = me.grants; ov = o;
      if (!cur || !o.scans.some((s) => s.scan_id === cur)) cur = o.scans[0]?.scan_id || null;
      const last = o.scans[0];
      head.textContent = 'Find devices on approved ranges, see which services answer, and export what was found. ' +
        (last ? `Last scan: #${last.scan_id} ${last.cidr}, ${STATE[last.state][1].toLowerCase()} ${when(last.finished_at || last.created_at)}.` : 'No scan has been run yet.');
      body.replaceChildren(...[banner(), can('scan') ? scanPanel() : h('p', { class: 'muted span-12' }, 'You can look at results. Starting a scan needs the "scan" permission in Monitoring setup.'),
        progressPanel(), resultsPanel(), rangesPanel(), exclusionsPanel()].filter(Boolean));
      if (cur) fillResults();
      if (o.scans.some((s) => s.state === 'running')) timer = setTimeout(() => { if (!dead) load(); }, 5000);
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }

  // ------------------------------------------------------------------ honest status of the machinery
  function collectorLine() {
    const c = ov.collectors || [];
    if (!c.length) return [h('strong', null, 'No collector has ever reported. '), 'Scans are queued but nothing carries them out until the collector service runs (it runs on the monitoring VM, not in the browser).'];
    const ok = c.filter((x) => x.freshness === 'ok');
    return ok.length ? [h('strong', null, `Collector ${ok[0].name} is reporting `), `(last heartbeat ${when(ok[0].last_heartbeat_at)}). `]
      : [h('strong', null, 'The collector is not reporting. '), `Last heartbeat ${when(c[0].last_heartbeat_at) || 'never'}. Queued scans wait; nothing is marked unreachable because of it. `];
  }
  const banner = () => h('div', { class: 'mon-banner ' + (ov.mode === 'demo' ? 'demo' : 'live') + ' span-12', role: 'status' }, icon(ov.mode === 'demo' ? 'warning' : 'information'), h('div', null,
    ov.mode === 'demo' ? [h('strong', null, 'Demo data. '), 'This is a fictional network (192.0.2.0/24); every probe is simulated. '] : collectorLine(),
    h('div', { class: 'muted small' }, '"No response" does not mean down. MAC addresses only come from the collector\'s own network; VLAN and wired / wireless stay "Unknown" because no switch or wireless-controller integration is connected.')));

  // ------------------------------------------------------------------ scan panel: choose, preview, start
  function scanPanel() {
    const allowed = ov.subnets.filter((s) => s.scan_allowed);
    if (!allowed.length) return panel('Start a scan', { cls: 'span-12' }, h('p', { class: 'empty' }, 'No range is allowed for scanning yet. An administrator adds a range below and allows it.'));
    const range = sel(allowed.map((s) => [s.subnet_id, `${s.cidr} - ${s.name}${s.active_allowed || ov.mode === 'demo' ? '' : ' (evidence only)'}`]), allowed[0].subnet_id);
    const sub = () => allowed.find((s) => String(s.subnet_id) === range.value);
    const cidr = inp(allowed[0].cidr, { class: 'mono' });
    const method = sel([['active', 'Active probes (sends packets)'], ['evidence', 'Evidence only (reads address tables, sends nothing)']], 'active');
    const icmp = box(true), dns = box(true), arp = box(true);
    const preset = sel([['common', 'Common TCP ports (12)'], ['management', 'Management ports (8)'], ['none', 'No ports (ICMP only)'], ['custom', 'Custom list…']], 'common');
    const custom = inp('', { placeholder: 'e.g. 22, 80, 443', class: 'mono', hidden: true });
    const rate = inp(ov.limits.default_rate, { inputmode: 'numeric' });
    const confirm = box(false), confirmRow = h('div', { hidden: true }, checkOpt(confirm, 'I confirm this larger scope'));
    const out = h('div', { class: 'ns-plan', 'aria-live': 'polite' }, h('p', { class: 'muted small' }, 'Preview first: it shows exactly what would be sent and to how many addresses. Nothing is touched.'));
    const start = h('button', { class: 'btn primary', type: 'button', disabled: true }, icon('play'), 'Start scan');
    const probeBox = h('fieldset', { class: 'ns-probes' }, h('legend', null, 'Probes'), checkOpt(icmp, 'ICMP echo'), checkOpt(dns, 'Reverse DNS name'), checkOpt(arp, 'MAC from the collector\'s ARP table'));
    const syncMethod = () => {
      const s = sub(), evidenceOnly = !s.active_allowed && ov.mode !== 'demo';
      method.querySelector('option[value="active"]').disabled = evidenceOnly;
      if (evidenceOnly) method.value = 'evidence';
      const act = method.value === 'active';
      probeBox.hidden = !act; preset.closest('.frow').hidden = !act; rate.closest('.frow').hidden = !act;
      custom.hidden = !act || preset.value !== 'custom';
      cidr.value = s.cidr.startsWith(cidr.value.split('/')[0].split('.').slice(0, 2).join('.')) ? cidr.value : s.cidr;
    };
    const req = () => ({ subnet_id: +range.value, cidr: cidr.value.trim(), method: method.value, rate_pps: rate.value, icmp: icmp.checked, dns: dns.checked, arp: arp.checked,
      preset: preset.value, tcp_ports: custom.value, confirmed: confirm.checked });
    const dirty = () => { start.disabled = true; };
    range.addEventListener('change', () => { cidr.value = sub().cidr; syncMethod(); dirty(); });
    [method, preset].forEach((el) => el.addEventListener('change', () => { syncMethod(); dirty(); }));
    [cidr, custom, rate, icmp, dns, arp].forEach((el) => el.addEventListener('input', dirty));
    confirm.addEventListener('change', () => { if (!confirmRow.hidden) start.disabled = !confirm.checked; });
    const preview = async () => {
      try {
        const p = await send('/api/mon/scans/plan', req());
        out.replaceChildren(h('p', null, h('strong', null, `${int(p.to_check)} address(es) would be checked`), ` in ${p.cidr} (${int(p.addresses)} in range, ${int(p.excluded)} excluded).`),
          p.sends_traffic ? h('p', null, `Ports: ${p.ports.length ? p.ports.map((x) => x.port + (x.service ? ` (${x.service})` : '')).join(', ') : 'none'}. About ${secs(p.estimated_seconds)} at ${p.rate_pps} addresses/s; up to ${secs(p.worst_case_seconds)} if most addresses are silent.`) : null,
          h('p', { class: 'muted small' }, p.note));
        confirmRow.hidden = !p.needs_confirmation; confirm.checked = false;
        start.disabled = p.needs_confirmation;
      } catch (e) { out.replaceChildren(h('p', { class: 'field-err', role: 'alert' }, e.message)); start.disabled = true; }
    };
    start.addEventListener('click', async () => {
      try { const r = await send('/api/mon/scans', req()); toast(`Scan #${r.scan_id} queued; the collector carries it out`); cur = r.scan_id; state.offset = 0; load(); }
      catch (e) { toast(e.message, 'bad'); }
    });
    const el = panel('Start a scan', { cls: 'span-12', hint: 'on demand only; nothing repeats by itself' },
      h('div', { class: 'ns-form' }, field('Approved range', range), field('Range to scan', cidr, 'The whole range or a smaller part of it.'), field('Method', method, sub().active_allowed || ov.mode === 'demo' ? '' : 'Active probes are not allowed for this range.'),
        field('TCP ports', preset), custom, field('Rate (addresses per second)', rate, `${ov.limits.min_rate} to ${ov.limits.max_rate}.`)),
      probeBox, h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: preview }, icon('view'), 'Preview'), start), confirmRow, out);
    syncMethod();          // after the fields sit in their rows: it shows and hides whole rows
    return el;
  }

  // ------------------------------------------------------------------ the scan in progress
  function progressPanel() {
    const s = ov.scans.find((x) => x.state === 'running' || x.state === 'paused');
    if (!s) return null;
    const pct = s.total ? Math.round((100 * s.done_count) / s.total) : 0;
    const waiting = !s.started_at;
    const ctl = can('scan') ? h('div', { class: 'btn-row' },
      s.state === 'running' ? h('button', { class: 'btn', type: 'button', onClick: () => act(() => send(`/api/mon/scans/${s.scan_id}/pause`, {}), 'Paused') }, icon('pause'), 'Pause') : null,
      s.state === 'paused' ? h('button', { class: 'btn', type: 'button', onClick: () => act(() => send(`/api/mon/scans/${s.scan_id}/resume`, {}), 'Resumed') }, icon('play'), 'Resume') : null,
      h('button', { class: 'btn danger', type: 'button', onClick: () => act(() => send(`/api/mon/scans/${s.scan_id}/cancel`, {}), 'Cancelled; results so far are kept') }, icon('close'), 'Cancel')) : null;
    return panel(`Scan #${s.scan_id} - ${s.cidr}`, { cls: 'span-12', hint: s.method === 'active' ? 'active probes' : 'evidence only' },
      h('div', { class: 'ns-prog' }, h('div', null, badge(STATE, s.state), ' ', waiting ? h('strong', null, 'Waiting for the collector') : `${int(s.done_count)} of ${int(s.total)} addresses (${pct}%)`),
        h('div', { class: 'ns-bar', role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': String(s.total), 'aria-valuenow': String(s.done_count), 'aria-label': 'Scan progress' }, h('span', { style: { width: pct + '%' } })),
        h('div', { class: 'muted small' }, waiting ? `Queued ${when(s.created_at)} by ${s.requested_by}. It starts when a collector picks it up.` : `Started ${when(s.started_at)} on ${s.collector_id || 'a collector'} - ${int(s.found)} found so far.`)), ctl);
  }

  // ------------------------------------------------------------------ results
  const resultsBox = h('div', null);
  function resultsPanel() {
    if (!ov.scans.length) return panel('Results', { cls: 'span-12' }, h('p', { class: 'empty' }, 'No scans yet. Results appear here once a scan has run.'));
    const pick = sel(ov.scans.map((s) => [s.scan_id, `#${s.scan_id} ${s.cidr} - ${s.method === 'active' ? 'active' : 'evidence'} - ${STATE[s.state][1]}${s.partial ? ' (partial)' : ''} - ${when(s.created_at)}`]), cur);
    pick.addEventListener('change', () => { cur = +pick.value; state.offset = 0; fillResults(); });
    const q = inp(state.q, { placeholder: 'IP, name or MAC', 'aria-description': 'Filters as you type' });
    const st = sel([['', 'Any status'], ...Object.entries(ST).map(([k, v]) => [k, v[1]])], state.status);
    const within = inp(state.within, { placeholder: 'e.g. 10.205.64.0/26', class: 'mono' });
    const port = inp(state.port, { placeholder: 'e.g. 3389', inputmode: 'numeric', class: 'mono' });
    const dev = box(state.devices);
    let t;
    const apply = () => { Object.assign(state, { q: q.value, status: st.value, within: within.value.trim(), port: port.value.trim(), devices: dev.checked, offset: 0 }); fillResults(); };
    [q, within, port].forEach((el) => el.addEventListener('input', () => { clearTimeout(t); t = setTimeout(apply, 350); }));
    [st, dev].forEach((el) => el.addEventListener('change', apply));
    const exp = can('export') ? h('div', { class: 'btn-row ns-exp' }, ...[['csv', 'CSV'], ['json', 'JSON'], ['xlsx', 'Excel']].map(([f, l]) => h('a', { class: 'btn', href: '#', onClick: (e) => { e.preventDefault(); location.href = `/api/mon/scans/${cur}/export?${params({ fmt: f })}`; toast(`Exporting ${l}…`); } }, icon('download'), l))) : null;
    return panel('Results', { cls: 'span-12', flush: true, hint: 'observations, not the asset register' },
      h('div', { class: 'ns-filters' }, field('Scan', pick), field('Search', q), field('Status', st), field('Within subnet', within), field('Open TCP port', port), h('div', { class: 'frow ns-dev' }, checkOpt(dev, 'Devices only'))),
      h('div', { class: 'ns-tools' }, exp), resultsBox);
  }

  function params(extra = {}) {
    return new URLSearchParams({ ...(state.status ? { status: state.status } : {}), ...(state.q ? { q: state.q } : {}), ...(state.within ? { within: state.within } : {}),
      ...(state.port ? { port: state.port } : {}), devices: state.devices ? '1' : '0', sort: state.sort, desc: state.desc ? '1' : '0', ...extra });
  }

  async function fillResults() {
    if (!cur) return;
    resultsBox.replaceChildren(loading());
    try {
      const [d, r] = await Promise.all([get(`/api/mon/scans/${cur}`), get(`/api/mon/scans/${cur}/results?${params({ limit: PAGE, offset: state.offset })}`)]);
      if (dead) return;
      const c = r.counts, n = (k) => c[k] || 0;
      const notes = [d.partial ? h('p', { class: 'mon-banner live' }, icon('warning'), 'Partial results: this scan was stopped before it finished. What was observed is kept.') : null,
        d.state === 'failed' && d.note ? h('p', { class: 'mon-banner live' }, icon('warning'), d.note + ' Nothing in this run is marked unreachable.') : null,
        d.freshness === 'stale' ? h('p', { class: 'mon-banner live' }, icon('time'), `These results are more than ${ov.stale_days} days old.`) : null];
      const summary = h('p', { class: 'ns-sum' }, `${int(n('reachable') + n('seen'))} found`, ' · ', `${int(n('unreachable'))} unreachable (known before, silent now)`, ' · ',
        `${int(n('no_response'))} addresses with no response`, ' · ', `${int(n('unknown'))} unknown`, ' · ', `${int(n('excluded'))} excluded`,
        h('span', { class: 'muted' }, ` - ${d.method === 'active' ? 'active probes' : 'evidence only'}${d.ports?.length ? ', ports ' + d.ports.map((p) => p.port).join(', ') : ''}; ${d.started_at ? 'ran ' + when(d.started_at) : 'not started'}${d.duration_s != null ? ` for ${secs(d.duration_s)}` : ''}${d.collector_id ? ' on ' + d.collector_id : ''}.`));
      const sortTh = (key, label) => h('th', { scope: 'col', 'aria-sort': state.sort === key ? (state.desc ? 'descending' : 'ascending') : 'none' },
        h('button', { class: 'link-btn ns-sort', type: 'button', onClick: () => { state.desc = state.sort === key ? !state.desc : false; state.sort = key; state.offset = 0; fillResults(); } }, label, state.sort === key ? icon(state.desc ? 'arrow--down' : 'arrow--up', 'sm') : null));
      const rows = r.rows.map((x) => h('tr', { class: 'ns-row', tabindex: '0', onClick: () => openDevice(x.addr), onKeydown: (e) => { if (e.key === 'Enter') openDevice(x.addr); } },
        h('td', null, status(x.status)), h('td', null, mono(x.addr)), h('td', null, x.hostname ? mono(x.hostname) : h('span', { class: 'muted' }, x.status === 'reachable' ? 'Not resolved' : '—'), x.known_as ? h('div', { class: 'muted small' }, 'Monitored as ', h('span', { class: 'mono' }, x.known_as)) : null),
        h('td', null, x.mac ? mono(x.mac) : h('span', { class: 'muted', title: x.mac_source || '' }, 'Not available')), h('td', null, h('span', { class: 'muted', title: x.connection_source }, 'Unknown')),
        h('td', null, h('span', { class: 'muted', title: x.vlan_source }, 'Unknown')), h('td', null, x.open_ports.length ? mono(x.open_ports.join(', ')) : h('span', { class: 'muted' }, d.ports?.length ? 'None open' : 'Not checked')),
        h('td', { class: 'nowrap' }, when(x.first_seen) || '—'), h('td', { class: 'nowrap' }, when(x.last_seen) || '—'),
        h('td', null, h('span', { class: 'muted small' }, d.method === 'active' ? 'Collector probes' : 'Device ARP tables'))));
      const pages = Math.max(1, Math.ceil(r.total / PAGE)), pg = Math.floor(state.offset / PAGE) + 1;
      const pager = r.total > PAGE ? h('div', { class: 'btn-row ns-pager' }, h('button', { class: 'btn', type: 'button', disabled: pg === 1, onClick: () => { state.offset -= PAGE; fillResults(); } }, icon('chevron--left'), 'Previous'),
        h('span', { class: 'muted' }, `Page ${pg} of ${pages} - ${int(r.total)} rows`), h('button', { class: 'btn', type: 'button', disabled: pg === pages, onClick: () => { state.offset += PAGE; fillResults(); } }, 'Next', icon('chevron--right'))) : null;
      resultsBox.replaceChildren(...[...notes, summary, r.rows.length
        ? table([sortTh('status', 'Status'), sortTh('addr', 'IP address'), sortTh('hostname', 'Host name'), th('MAC address'), th('Connection'), th('VLAN'), sortTh('ports', 'Open ports'), th('First seen'), sortTh('last_seen', 'Last seen'), th('Source')], rows, 'ns-tbl')
        : h('p', { class: 'empty' }, d.done_count ? (state.devices ? 'No devices match. Untick "Devices only" to see silent and excluded addresses.' : 'No addresses match the filters.') : (d.started_at ? 'No addresses checked yet.' : 'Waiting for the collector to start this scan.')), pager].filter(Boolean));
    } catch (e) { if (!dead) resultsBox.replaceChildren(errorBlock(e, fillResults)); }
  }

  async function openDevice(addr) {
    const dr = openDrawer({ title: addr, subtitle: 'Discovered on the network - not an asset record', wide: true });
    dr.body.replaceChildren(loading());
    try {
      const d = await get(`/api/mon/scans/${cur}/devices/${encodeURIComponent(addr)}`);
      const kv = (k, v, src) => h('div', { class: 'ns-kv' }, h('div', { class: 'k' }, k), h('div', { class: 'v' }, v), src ? h('div', { class: 'muted small' }, src) : null);
      const ic = d.probes?.icmp;
      dr.body.replaceChildren(
        h('h3', null, 'This observation'), h('div', { class: 'ns-kvs' }, kv('Status', status(d.status), d.status === 'unreachable' ? 'Answered in an earlier scan, silent in this one. Not proof it is switched off.' : d.status === 'no_response' ? 'Nothing answered. A firewall may drop probes.' : null),
          kv('Host name', d.hostname ? mono(d.hostname) : 'Not resolved', d.hostname_source && d.hostname_source !== 'not_checked' ? d.hostname_source.replace('_', ' ') : 'not checked'),
          kv('MAC address', d.mac ? mono(d.mac) : 'Not available', d.mac_source || 'not checked'),
          kv('Connection', 'Unknown', d.connection_source), kv('VLAN', 'Unknown', d.vlan_source),
          kv('ICMP echo', ic ? `${ic.result.replace('_', ' ')}${ic.rtt_ms != null ? ` (${ic.rtt_ms} ms)` : ''}` : 'Not checked'),
          kv('Observed', when(d.seen_at), `scan #${d.scan.scan_id}, ${d.scan.method === 'active' ? 'active probes' : 'evidence'}${d.scan.collector_id ? ', ' + d.scan.collector_id : ''}`)),
        h('h3', null, 'TCP ports'), d.ports.length ? table([th('Port'), th('State'), th('Likely service'), th('Round trip')], d.ports.map((p) => h('tr', null, h('td', null, mono(String(p.port))), h('td', null, badge(PORT, p.state)),
          h('td', null, p.service ? `${p.service} (from the port number only)` : '—'), h('td', null, p.rtt_ms != null ? `${p.rtt_ms} ms` : '—')))) : h('p', { class: 'muted' }, 'No ports were asked in this scan.'),
        h('p', { class: 'muted small' }, 'Filtered means nothing came back before the time limit; it is not proof the port is closed.'),
        h('h3', null, 'Possible asset matches'), d.matches.length ? h('ul', { class: 'ns-match' }, d.matches.map((m) => h('li', null, h('strong', null, m.source), ': ', m.asset_key ? h('a', { href: `#/registers/assets?open=${encodeURIComponent(m.asset_key)}` }, h('span', { class: 'mono' }, m.asset_key)) : mono(m.hostname),
          m.hostname && m.asset_key ? [' - ', mono(m.hostname)] : null, h('div', { class: 'muted small' }, `${m.strength === 'strong' ? 'Strong' : 'Possible'} match: ${m.evidence.join('; ')}. Review it; nothing is changed automatically.`))))
          : h('p', { class: 'muted' }, 'No register or monitoring record has this address or name.'),
        h('h3', null, 'Earlier observations'), d.history.length ? table([th('Scan'), th('When'), th('Result'), th('Host name'), th('MAC')], d.history.map((x) => h('tr', null, h('td', null, `#${x.scan_id}`), h('td', null, when(x.created_at)),
          h('td', null, x.state.replace('_', ' ')), h('td', null, mono(x.hostname)), h('td', null, mono(x.mac))))) : h('p', { class: 'muted' }, 'This address was not in any earlier scan.'),
        h('p', { class: 'muted small' }, 'Each scan is kept as its own observation. A reused address, a changed name or a random MAC is not treated as proof of the same physical device.'));
    } catch (e) { dr.body.replaceChildren(errorBlock(e, () => openDevice(addr))); }
  }

  // ------------------------------------------------------------------ administrators: ranges and exclusions
  function rangeDialog() {
    const cidr = inp('', { placeholder: 'e.g. 10.205.64.0/24', class: 'mono' }), name = inp(''), notes = inp('');
    openModal({ title: 'Add range', lead: 'Added NOT allowed. Only private IPv4 ranges (up to a /22) can ever be listed.', body: h('div', null, field('Range', cidr, 'The network address with its prefix.'), field('Name', name), field('Notes', notes)),
      actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/subnets', { cidr: cidr.value, name: name.value, notes: notes.value }).then(() => { toast('Range added (not allowed yet)'); load(); }) }] });
  }

  function confirmActive(s) {
    openModal({ title: `Allow active probes on ${s.cidr}?`, lead: 'The collector will be able to SEND probes into this range when someone starts a scan: an ICMP echo, TCP connects to the chosen ports (closed at once) and reverse-DNS lookups. No logins, no UDP, no payload.',
      body: h('p', { class: 'muted' }, 'Only allow ranges you are authorised to assess. This is recorded in the activity log and can be switched off at any time; switching it off stops a running scan.'),
      actions: [{ label: 'Cancel' }, { label: 'Allow active probes', primary: true, onClick: () => act(() => send(`/api/mon/subnets/${s.subnet_id}/active`, { allowed: true }), 'Active probes allowed for ' + s.cidr) }] });
  }

  function rangesPanel() {
    const adm = can('admin');
    const rows = ov.subnets.map((s) => h('tr', null, h('td', null, mono(s.cidr)), h('td', null, s.name),
      h('td', null, s.scan_allowed ? h('span', { class: 'badge ok' }, 'Allowed') : h('span', { class: 'badge mute' }, 'Not allowed')),
      h('td', null, ov.mode === 'demo' ? h('span', { class: 'muted' }, 'Simulated') : s.active_allowed ? h('span', { class: 'badge warn' }, 'Active probes allowed') : h('span', { class: 'badge mute' }, 'Evidence only')),
      h('td', null, adm ? h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: () => act(() => send(`/api/mon/subnets/${s.subnet_id}/allow`, { allowed: !s.scan_allowed }), s.scan_allowed ? 'No longer allowed' : 'Allowed for scanning') }, s.scan_allowed ? 'Stop allowing' : 'Allow scanning'),
        ov.mode !== 'demo' && s.scan_allowed ? h('button', { class: 'btn', type: 'button', onClick: () => (s.active_allowed ? act(() => send(`/api/mon/subnets/${s.subnet_id}/active`, { allowed: false }), 'Active probes switched off') : confirmActive(s)) }, s.active_allowed ? 'Stop active probes' : 'Allow active probes') : null) : '')));
    return panel('Approved ranges', { cls: 'span-12', flush: true, hint: 'two decisions per range: may it be scanned, and may probes be sent' }, adm ? h('div', { class: 'btn-row ns-tools' }, h('button', { class: 'btn', type: 'button', onClick: rangeDialog }, icon('add'), 'Add range')) : null,
      rows.length ? table([th('Range'), th('Name'), th('Scanning'), th('Probes'), th(h('span', { class: 'sr-only' }, 'Actions'))], rows) : h('p', { class: 'empty' }, 'No ranges yet. Nothing can be scanned until an administrator adds a range and allows it.'));
  }

  function exclusionDialog() {
    const cidr = inp('', { placeholder: 'e.g. 10.205.64.9 or 10.205.64.0/29', class: 'mono' }), why = inp('', { placeholder: 'e.g. fragile controller' });
    openModal({ title: 'Exclude from scans', lead: 'Excluded addresses are never touched, in any range.', body: h('div', null, field('Address or range', cidr), field('Reason', why)),
      actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/exclusions', { cidr: cidr.value, reason: why.value }).then(() => { toast('Exclusion added'); load(); }) }] });
  }

  function exclusionsPanel() {
    const rows = ov.exclusions.map((x) => h('tr', null, h('td', null, mono(x.cidr)), h('td', null, x.reason), h('td', null, x.active ? 'In force' : h('span', { class: 'muted' }, 'Switched off')),
      h('td', null, can('admin') ? h('button', { class: 'btn', type: 'button', onClick: () => act(() => send(`/api/mon/exclusions/${x.exclusion_id}/active`, { active: !x.active }), x.active ? 'Exclusion switched off' : 'Exclusion in force') }, x.active ? 'Switch off' : 'Switch on') : '')));
    return panel('Exclusions', { cls: 'span-12', flush: true, hint: 'never deleted, only switched off' }, can('admin') ? h('div', { class: 'btn-row ns-tools' }, h('button', { class: 'btn', type: 'button', onClick: exclusionDialog }, icon('add'), 'Add exclusion')) : null,
      rows.length ? table([th('Address or range'), th('Reason'), th('State'), th(h('span', { class: 'sr-only' }, 'Actions'))], rows) : h('p', { class: 'empty' }, 'None.'));
  }

  load();
  return { destroy() { dead = true; clearTimeout(timer); } };
}
