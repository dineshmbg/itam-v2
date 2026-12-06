// Hover cards: pointing at (or focusing) an asset, SR ID, CPF number or ECODE anywhere in the portal opens a floating card (a call: every detail; an asset or a person: a short card).
import { get } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { date, dec, int, label as fieldLabel, person, when } from '../core/format.js';
import { href } from '../core/router.js';
import { badge } from './badge.js';

const BADGE_KEYS = new Set(['asset_status', 'cover_status', 'pm_status', 'call_status', 'priority', 'spare_status', 'return_status', 'faulty_spare_status', 'employment_status', 'onboarding_status', 'record_status']);

/** An interactive reference: shows a card on hover/focus and links to the record. kind: asset | call | cpf | ecode | engineer | maint (a repair job no) */
export function entity(kind, id, text, { mono = true, ...extra } = {}) {
  if (id == null || id === '') return h('span', { class: 'faint' }, '—');
  const target = { asset: ['registers/assets', 'open'], call: ['registers/calls', 'open'] }[kind];
  const a = h('a', { class: 'ent' + (mono ? ' mono' : ''), href: target ? href(target[0], { [target[1]]: id }) : '#/dashboard/engineers?eng=' + encodeURIComponent(id), 'data-card': kind, 'data-id': String(id), ...extra }, text ?? String(id));
  if (kind === 'cpf') a.href = href('registers/assets', { q: String(id) });
  if (kind === 'maint') a.href = '#/maint/job/' + encodeURIComponent(id);
  return a;
}

const cache = new Map();
let el = null, timer = null, hideTimer = null, owner = null, held = null;

// The browser draws its own tooltip from a `title` attribute (a table cell repeats its text there) and that tooltip would sit on top of the card,
// hiding the very name or ID being shown. While the card is up, set the nearest title aside and put it back when the card goes away.
function hold(t) {
  release();
  const e = t.closest('[title]');
  if (e) { held = [e, e.getAttribute('title')]; e.removeAttribute('title'); }
}
function release() {
  if (held) { held[0].setAttribute('title', held[1]); held = null; }
}

function fmt(key, v) {
  if (v == null || v === '') return h('span', { class: 'faint' }, '—');
  if (BADGE_KEYS.has(key)) return badge(v, key);
  if (key.endsWith('_date') || key.startsWith('date_')) return date(v);
  if (typeof v === 'number') return key.endsWith('_no') || key === 'cpf_no' ? String(v) : (Number.isInteger(v) ? int(v) : dec(v));
  return /email/.test(key) ? h('span', { class: 'email' }, v) : String(v);
}

/** The barcode is generated server-side (offline, no client-side library) - the SVG markup is trusted, it comes from this portal's own API. */
function barcodeBlock(svg) {
  const box = h('div', { class: 'hc-barcode' });
  box.innerHTML = svg;
  return box;
}

/** The short card for a person: "100200 - Name", designation, then department (employee), mobile and gate pass (engineer) - a line with nothing to show is left out. */
function smallCard(d) {
  const x = d.small;
  const line = (ico, ...body) => h('div', { class: 'sc-l' }, icon(ico), h('span', null, ...body));
  const card = h('div', { class: 'hcard small', role: 'dialog', 'aria-label': `${d.kind === 'cpf' ? 'User' : 'Engineer'} details` },
    h('div', { class: 'sc' },
      h('div', { class: 'sc-t' }, x.id ? h('span', { class: 'id' }, x.id) : null, x.id ? h('span', null, '-') : null, h('span', null, person(x.name))),
      x.designation ? h('div', { class: 'sc-d' }, x.designation) : null,
      x.department ? line('user--multiple', x.department) : null,
      x.mobile ? line('phone', x.mobile) : null,
      x.gate_pass ? line('tag', 'Gate pass ', h('b', null, x.gate_pass)) : null,
      x.note ? h('div', { class: 'sc-note' }, x.note) : null));
  card.addEventListener('pointerenter', () => clearTimeout(hideTimer));
  card.addEventListener('pointerleave', scheduleHide);
  return card;
}

const GLYPH = { LAPTOP: 'laptop', DESKTOP: 'devices', WORKSTATION: 'devices', PRINTER: 'printer', SWITCH: 'network--3', ROUTER: 'network--3', MEDIA_CONVERTER: 'network--3', SERVER: 'server--dns', UPS: 'battery--full', SCANNER: 'scan' };

/** The short card for an asset: ID, "type - make - model", then identity (hostname, serial, OS) and hardware (processor, RAM, storage) - empty rows and empty groups are left out. */
function assetCard(d) {
  const x = d.small;
  const groups = [[['Hostname', x.hostname, true], ['Serial no.', x.serial, true], ['OS', x.os]], [['Processor', x.processor], ['RAM', x.ram], ['Storage', x.storage]]]
    .map((g) => g.filter((r) => r[1])).filter((g) => g.length);
  const card = h('div', { class: 'hcard asset', role: 'dialog', 'aria-label': 'Asset details' },
    h('div', { class: 'ac-h' }, h('span', { class: 'ac-glyph' }, icon(GLYPH[x.cls] || 'devices')),
      h('div', null, h('div', { class: 'ac-id' }, x.key), x.what ? h('div', { class: 'ac-what' }, x.what) : null)),
    groups.length ? h('div', { class: 'ac-b' }, groups.map((g) => h('dl', { class: 'ac-g' }, g.flatMap(([k, v, mono]) => [h('dt', null, k), h('dd', { class: mono ? 'm' : '' }, v)])))) : null);
  card.addEventListener('pointerenter', () => clearTimeout(hideTimer));
  card.addEventListener('pointerleave', scheduleHide);
  return card;
}

const STEPS = ['Received', 'Diagnosis', 'Repair', 'Testing', 'Ready', 'Handed over'];
const ROUTE_WAIT = { AWAITING_PART: 'Waiting for part', WITH_VENDOR: 'With vendor' };
const dm = (v) => (v ? date(v).slice(0, 5) : '');                 // "dd-mm" under a step
const days = (s) => dec(s / 86400);

/** The repair job card (Maintenance Register job no): status line, the six steps with dates, then asset, owner, problem, work, paperwork,
 *  hand over and the last step. Layout approved in samples/Maintenance_Job_Hover_Demo.html. */
function jobCard(j) {
  const t = j.turnaround, kv = (k, ...v) => [h('dt', null, k), h('dd', null, ...v)];
  const sec = (title, ...rows) => h('div', { class: 'jc-s' }, h('h4', null, title), h('dl', null, ...rows.filter(Boolean).flat()));
  const miss = (text) => h('span', { class: 'jc-miss' }, text);
  const flag = j.overdue ? h('span', { class: 'badge bad' }, icon('error--filled'), 'Over target') : j.uncollected_days >= 3 ? h('span', { class: 'badge warn' }, icon('warning--alt--filled'), `Uncollected ${j.uncollected_days} days`) : null;
  const open = j.handover ? `${days(t.total_s)} days in all` : j.status === 'READY' ? `${days(t.total_s)} days to repair` : `${days(t.total_s)} days open`;
  const split = t.wait_s > 0 ? ` (${days(t.net_s)} working + ${days(t.wait_s)} waiting)` : '';
  const steps = j.step == null ? h('div', { class: 'jc-cancel' }, 'Cancelled', j.cancel_reason ? `: ${j.cancel_reason}` : '')
    : h('ol', { class: 'jc-steps', 'aria-label': 'Progress' }, STEPS.map((s, i) => h('li', { class: i < j.step || j.step === 5 ? 'done' : i === j.step ? 'now' : '', 'aria-current': i === j.step ? 'step' : null },
      h('i'), s, h('small', null, dm(j.dates[i]) || '\u00a0'))));
  const w = j.wait;
  const wk = j.work, tests = wk.tests || [], lastTest = tests[tests.length - 1];
  const failed = tests.some((x) => x.result === 'FAIL');
  const card = h('div', { class: 'hcard job', role: 'dialog', 'aria-label': `Job ${j.job_no} summary` },
    h('div', { class: 'jc-h' },
      h('div', { class: 'jc-t' }, h('span', { class: 'jc-no' }, j.job_no), badge(j.status, 'job_status'), badge(j.priority, 'job_priority'), flag),
      h('div', { class: 'jc-m' }, 'Received ', h('b', null, when(j.received_at)), ' · ', h('b', null, open), split, ` · target ${j.target_days} day${j.target_days === 1 ? '' : 's'}`)),
    steps,
    w ? h('div', { class: 'jc-wait' }, `${ROUTE_WAIT[w.kind] || 'Waiting'}${w.vendor ? ': ' + w.vendor : ''}${w.docket ? ` (docket ${w.docket})` : ''} since ${dm(w.since)}`,
      w.expected ? ` · expected ${date(w.expected)}` : '', w.note ? ` · ${w.note}` : '') : null,
    j.repeat?.length ? h('div', { class: 'jc-rep' }, h('b', null, `Repeat asset: job ${j.repeat.length + 1} on this asset in 12 months`),
      h('ul', null, j.repeat.map((r) => h('li', { class: 'mono' }, `${r.job_no} · ${date(r.received_at)} · ${r.problem_cat}${r.fault_cat ? ' → ' + r.fault_cat : ''}${r.outcome ? ' · ' + r.outcome.toLowerCase().replace(/_/g, ' ') : ''}`)))) : null,
    h('div', { class: 'jc-g' },
      sec('Asset', kv('Asset', h('span', { class: 'mono' }, j.asset.key)), kv('Make', [j.asset.make, j.asset.model].filter(Boolean).join(' ') || '—'),
        kv('Serial', h('span', { class: 'mono' }, j.asset.serial || '—')), j.asset.hostname ? kv('Host', h('span', { class: 'mono' }, j.asset.hostname)) : null,
        kv('Cover', badge(j.asset.coverage, 'coverage'), j.asset.cover_ends ? ` till ${date(j.asset.cover_ends)}` : '')),
      sec('Owner', kv('Name', person(j.owner.name || '—')), kv('CPF', h('span', { class: 'mono' }, j.owner.cpf || '—'), j.owner.department ? ` · ${j.owner.department}` : ''),
        j.owner.place ? kv('Place', j.owner.place) : null, kv('Contact', h('span', { class: 'mono' }, j.owner.mobile || '—', j.owner.ext ? ` · Ext ${j.owner.ext}` : '')),
        j.owner.brought_by ? kv('Brought by', person(j.owner.brought_by)) : null),
      sec('Problem', kv('Problem', h('b', null, j.problem.cat)), kv('Said', j.problem.text), kv('Accessories', j.problem.accessories.join(', ') || 'None')),
      sec('Work', kv('Engineer', j.work.engineer ? person(j.work.engineer) : miss('Not assigned')), kv('Fault', wk.fault || '—'), kv('Route', wk.route || '—'),
        kv('Parts', wk.parts.length ? wk.parts.map((x) => `${x.part} (${x.coverage}${x.cost != null ? ' ₹' + int(x.cost) : ''})`).join(', ') : 'None'),
        kv('Test', lastTest ? `${lastTest.result === 'PASS' ? 'Passed' : 'Failed'} ${dm(lastTest.at)}` : '—', failed && lastTest.result === 'PASS' ? ' (failed once before)' : '')),
      sec('Paperwork', kv('NOC ticket', j.paper.noc ? h('span', { class: 'mono' }, j.paper.noc) : miss('Missing')),
        kv('Report', !j.paper.report ? 'Not yet' : j.paper.reviewed_at ? `Reviewed ${dm(j.paper.reviewed_at)}` : miss('Not reviewed')), wk.outcome ? kv('Outcome', wk.outcome) : null),
      j.handover ? sec('Hand over', kv('To', person(j.handover.to || '—'), j.handover.other ? ' (not the owner)' : ''), j.handover.reason ? kv('Why', j.handover.reason) : null,
        kv('On', when(j.handover.at)), kv('Accessories', j.handover.missing.length ? miss('Missing: ' + j.handover.missing.join(', ')) : 'All returned'),
        j.handover.feedback ? kv('Feedback', `${'★'.repeat(j.handover.feedback)}${'☆'.repeat(5 - j.handover.feedback)} ${j.handover.feedback}/5`) : null) : null),
    j.last ? h('div', { class: 'jc-last' }, h('span', null, 'Last step'), ` ${when(j.last.at)} · ${j.last.text} · ${j.last.by}`) : null,
    h('div', { class: 'jc-f' }, 'Click the job no to open the full job card', h('span', null, h('b', null, 'Esc'), ' closes')));
  card.addEventListener('pointerenter', () => clearTimeout(hideTimer));
  card.addEventListener('pointerleave', scheduleHide);
  return card;
}

function build(d) {
  if (d.card === 'maint') return jobCard(d);
  if (d.small && d.kind === 'asset') return assetCard(d);
  if (d.small) return smallCard(d);
  const rows = Object.entries(d.row || {});
  const x = d.extra || {};
  const counts = Object.entries(x).filter(([, v]) => typeof v === 'number');
  const card = h('div', { class: 'hcard', role: 'dialog', 'aria-label': `${d.kind} details` },
    h('div', { class: 'hc-h' }, h('div', { class: 'hc-t' }, h('strong', null, d.kind === 'engineer' || d.kind === 'cpf' ? person(d.title) : d.title), d.archived ? h('span', { class: 'badge mute' }, 'Archived') : null),
      h('div', { class: 'muted' }, d.subtitle || '')),
    counts.length ? h('div', { class: 'hc-counts' }, counts.map(([k, v]) => h('span', null, h('b', null, int(v)), ' ', fieldLabel(k).toLowerCase()))) : null,
    h('div', { class: 'hc-b' }, h('div', { class: 'kv compact' }, rows.flatMap(([k, v]) => [h('div', { class: 'k' }, fieldLabel(k)), h('div', { class: 'v' }, fmt(k, v))]))),
    x.checklist?.length ? h('div', { class: 'hc-check' }, x.checklist.map((c) => h('span', { class: c.status === 'PENDING' ? 'cross' : 'tick', title: `${fieldLabel(c.item)}: ${c.status.toLowerCase()}` }, icon(c.status === 'PENDING' ? 'close--filled' : 'checkmark--filled'), fieldLabel(c.item)))) : null,
    x.asset ? h('div', { class: 'hc-check' }, h('span', { class: 'muted' }, 'Asset: '), h('a', { class: 'mono', href: href('registers/assets', { open: x.asset.asset_key }) }, x.asset.asset_key), ` · ${[x.asset.make, x.asset.model].filter(Boolean).join(' ')}`) : null,
    d.kind === 'asset' && d.barcode_svg ? barcodeBlock(d.barcode_svg) : null,
    d.link ? h('div', { class: 'hc-f' }, h('a', { href: href(d.link.path, Object.fromEntries(Object.entries(d.link).filter(([k]) => k !== 'path'))) }, 'Open ', icon('arrow--right'))) : null);
  card.addEventListener('pointerenter', () => clearTimeout(hideTimer));
  card.addEventListener('pointerleave', scheduleHide);
  return card;
}

function place(target) {
  const r = target.getBoundingClientRect();
  const w = Math.min(el.classList.contains('job') ? 660 : el.classList.contains('asset') ? 330 : el.classList.contains('small') ? 300 : 420, window.innerWidth - 16);
  el.style.width = w + 'px';
  el.style.maxHeight = Math.max(200, window.innerHeight - 24) + 'px';
  if (el.classList.contains('job')) {
    // a repair job card sits in the middle of the screen, but never over the job no it belongs to: if the middle would cover it,
    // the card moves just to its right; only when there is no room for that either does it fall back to above / below the job no
    const vw = window.innerWidth, vh = window.innerHeight, ch = el.offsetHeight;
    let x = (vw - w) / 2;
    if (x < r.right + 12 && x + w > r.left - 12) x = r.right + 12 + w <= vw - 8 ? r.right + 12 : r.left - 12 - w >= 8 ? r.left - 12 - w : null;
    if (x != null) { el.style.left = x + 'px'; el.style.top = Math.max(8, (vh - ch) / 2) + 'px'; return; }
  }
  let left = Math.min(Math.max(8, r.left), window.innerWidth - w - 8);
  el.style.left = left + 'px';
  const h2 = el.offsetHeight;
  const below = window.innerHeight - r.bottom;
  el.style.top = (below >= Math.min(h2, 320) + 12 || below > r.top ? Math.min(r.bottom + 6, window.innerHeight - h2 - 8) : Math.max(8, r.top - h2 - 6)) + 'px';
  el.style.maxHeight = Math.max(200, window.innerHeight - 24) + 'px';
}

async function show(target) {
  const kind = target.dataset.card, id = target.dataset.id;
  const key = kind + '/' + id;
  owner = target;
  let d = cache.get(key);
  if (!d || Date.now() - d.at > 60000) {
    hide(true, true);
    el = h('div', { class: 'hcard loading', role: 'status' }, 'Loading…');
    document.body.append(el);
    place(target);
    try {
      const data = kind === 'maint' ? { card: 'maint', ...(await get(`/api/maint/jobs/${encodeURIComponent(id)}/card`)) } : await get(`/api/card/${kind}/${encodeURIComponent(id)}`);
      d = { at: Date.now(), data }; cache.set(key, d);
    }
    catch (e) {
      if (owner !== target) return;
      el.replaceChildren(h('span', { class: 'muted' }, e.status === 404 ? 'No details on record.' : 'Details are not available right now.'));
      return;
    }
  }
  if (owner !== target) return;
  hide(true, true);
  el = build(d.data);
  document.body.append(el);
  place(target);
}

function hide(now, keepTitle) {   // keepTitle: only swapping one card for another, the pointer is still on the link
  clearTimeout(timer); clearTimeout(hideTimer);
  if (now) { el?.remove(); el = null; if (!keepTitle) release(); }
}
// a centred job card is further from the pointer, so it waits longer before closing (time to move onto it)
function scheduleHide() { clearTimeout(hideTimer); hideTimer = setTimeout(() => { hide(true); owner = null; }, el?.classList.contains('job') ? 700 : 220); }

export function initHoverCards() {
  const find = (e) => (e.target instanceof Element ? e.target.closest('[data-card]') : null);
  document.addEventListener('pointerover', (e) => {
    if (e.pointerType === 'touch') return;
    const t = find(e);
    if (!t || t === owner && el) { if (t) clearTimeout(hideTimer); return; }
    clearTimeout(timer); clearTimeout(hideTimer);
    hold(t);
    timer = setTimeout(() => show(t), 320);
  });
  document.addEventListener('pointerout', (e) => {
    const t = find(e);
    if (!t) return;
    clearTimeout(timer);
    if (!(e.relatedTarget instanceof Element && e.relatedTarget.closest('.hcard'))) scheduleHide();
  });
  document.addEventListener('focusin', (e) => { const t = find(e); if (t) { hold(t); show(t); } });
  document.addEventListener('focusout', (e) => { if (find(e)) scheduleHide(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && el) { hide(true); owner = null; } });
  document.addEventListener('scroll', (e) => { if (el && !(e.target.closest && e.target.closest('.hcard'))) { hide(true); owner = null; } }, true);
  // touch: a first tap opens the card, a second tap follows the link
  document.addEventListener('click', (e) => {
    const t = find(e);
    if (t && e.pointerType === 'touch' && owner !== t) { e.preventDefault(); show(t); }
    else if (el && !e.target.closest('.hcard') && !t) { hide(true); owner = null; }
  }, true);
}
