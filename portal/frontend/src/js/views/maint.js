// Maintenance Register: assets brought to the office for repair - register, job card (six stages + timeline), reports and the lists.
// Rules live on the server (portal/app/maint.py); this file only shows them. Approved design: samples/Maintenance_Register_Demo.html.
import { get, send } from '../core/api.js';
import { debounce, h, hilite, icon } from '../core/dom.js';
import { date, dec, humanize, int, person, when } from '../core/format.js';
import * as router from '../core/router.js';
import { isAdmin, user } from '../core/session.js';
import { entity } from '../ui/hovercard.js';
import { confirmBox, openModal } from '../ui/modal.js';
import { toast } from '../ui/toast.js';
import { checkOpt, errorBlock, kpiStrip, loading, pageHead, panel } from './common.js';
import { frow } from './pm-wo-common.js';

const STAGES = ['Receive', 'Diagnose', 'Repair', 'Test', 'Close report', 'Hand over'];
const TONE = { RECEIVED: 'info', DIAGNOSIS: 'info', REPAIR: 'info', AWAITING_PART: 'warn', WITH_VENDOR: 'warn', TESTING: 'info', READY: 'ok', HANDED_OVER: 'mute', CANCELLED: 'mute' };
const COV = { WARRANTY: ['Warranty', 'ok'], AMC: ['AMC', 'info'], OUT_OF_COVER: ['Out of cover', 'bad'] };
let META = null;
const meta = async () => (META ||= await get('/api/maint/meta'));
const badge = (t, tone) => h('span', { class: 'badge ' + tone }, t);
const statusBadge = (s) => badge(META?.status?.[s] || humanize(s), TONE[s] || 'mute');
const covBadge = (c) => { const [t, tone] = COV[c] || COV.OUT_OF_COVER; return badge(t, tone); };
const opt = (v, t, sel) => h('option', { value: v, selected: sel ? true : null }, t ?? v);
const select = (id, items, value, first) => h('select', { id }, first ? opt('', first) : null, items.map((x) => (Array.isArray(x) ? opt(x[0], x[1], x[0] === value) : opt(x, x, x === value))));
const days = (s) => (s == null ? '—' : `${dec(s / 86400)} d`);
const docUrl = (no, which) => `/api/maint/jobs/${encodeURIComponent(no)}/doc/${which}`;
const isDesk = () => META && ['ADMIN', 'HELPDESK'].includes(META.access);
const fail = (e) => toast(e.message, 'bad');
const cpfMail = (cpf) => (/^\d+$/.test(String(cpf ?? '').trim()) && Number(cpf) > 0 ? `${Number(cpf)}@ongc.co.in` : '');   // every ONGC mailbox is <CPF no>@ongc.co.in

function stageOf(j) {
  if (j.status === 'RECEIVED' || j.status === 'DIAGNOSIS') return 1;
  if (['REPAIR', 'AWAITING_PART', 'WITH_VENDOR'].includes(j.status)) return 2;
  if (j.status === 'TESTING') return j.test_result === 'PASS' ? 4 : 3;
  return 5;
}

// ================================================================ register
export function mountMaintRegister(root) {
  let dead = false;
  const f = { q: '', status: 'OPEN', kind: '', flag: '' };
  const head = h('div'), strip = h('div'), body = h('div');
  root.append(h('div', { class: 'page', 'data-mod': 'spr' }, head, strip, body));
  body.append(loading());
  const search = h('input', { type: 'text', placeholder: 'Job no, NOC ticket, CPF, asset, serial, host name', 'aria-label': 'Search jobs', class: 'no-upper' });
  search.addEventListener('input', debounce(() => { f.q = search.value; load(); }, 300));
  const pick = (id, items, key) => { const s = select(id, items, f[key]); s.addEventListener('change', () => { f[key] = s.value; load(); }); return s; };

  async function load() {
    try {
      await meta();
      const d = await get('/api/maint/jobs', Object.fromEntries(Object.entries(f).filter(([, v]) => v)));
      if (!dead) draw(d);
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }

  function draw(d) {
    head.replaceChildren(pageHead('Maintenance register', 'Assets brought to the office for repair, from the helpdesk counter back to the user.',
      [isDesk() ? h('a', { class: 'btn cta', href: '#/maint/new' }, icon('add'), 'Receive asset') : null,
        isDesk() ? h('a', { class: 'btn', href: '#/maint/reports' }, icon('report'), 'Reports') : null]));
    const k = d.kpi;
    strip.replaceChildren(kpiStrip([
      { id: 'open', label: 'Open jobs', value: int(k.open) },
      { id: 'wait', label: 'Awaiting part / vendor', value: int(k.waiting), tone: k.waiting ? 'warn' : null },
      { id: 'late', label: 'Over target days', value: int(k.overdue), tone: k.overdue ? 'bad' : 'ok' },
      { id: 'noc', label: 'NOC no pending', value: int(k.noc), tone: k.noc ? 'warn' : 'ok' },
      { id: 'rev', label: 'Reports not reviewed', value: int(k.review), tone: k.review ? 'warn' : 'ok' },
      { id: 'unc', label: `Uncollected ${META.uncollected_days}+ days`, value: int(k.uncollected), tone: k.uncollected ? 'warn' : 'ok' },
      { id: 'avg', label: 'Avg days to hand over (30 d)', value: k.avg_days == null ? '—' : dec(k.avg_days) },
    ]));
    const filters = h('div', { class: 'mr-form', style: { marginBottom: '10px' } },
      frow('mr-q', 'Search', search),
      frow('mr-st', 'Status', pick('mr-st', [['OPEN', 'All open'], ...Object.entries(META.status), ['CLOSED', 'Closed (handed over / cancelled)'], ['ALL', 'Everything']], 'status')),
      frow('mr-k', 'Asset type', pick('mr-k', [['', 'All types'], ...META.kinds.map((x) => [x, humanize(x)])], 'kind')),
      frow('mr-f', 'Needs attention', pick('mr-f', [['', 'Any'], ['NOC', 'NOC no pending'], ['REVIEW', 'Report not reviewed'], ['UNCOLLECTED', 'Uncollected']], 'flag')));
    const rows = d.rows.map((r) => h('tr', { class: 'mr-hit', tabindex: '0', onClick: () => router.go('maint/job/' + r.job_no), onKeydown: (e) => { if (e.key === 'Enter') router.go('maint/job/' + r.job_no); } },
      h('td', { class: 'mono' }, r.job_no), h('td', { class: 'nowrap' }, when(r.received_at)), h('td', null, humanize(r.kind)), h('td', { class: 'mono' }, r.asset_key),
      h('td', null, r.owner_name ? person(r.owner_name) : '—'), h('td', null, r.problem_cat), h('td', { class: 'mono' }, r.noc_ticket || ''),
      h('td', null, r.engineer_key ? person(r.engineer_key) : h('span', { class: 'faint' }, 'Not assigned')), h('td', null, covBadge(r.coverage)),
      h('td', null, statusBadge(r.status), r.uncollected ? [' ', badge('Uncollected', 'warn')] : null, r.has_report && !r.reviewed_at ? [' ', badge('Not reviewed', 'mute')] : null),
      h('td', { class: 'num' + (r.overdue ? ' bad' : '') }, int(r.age_days))));
    body.replaceChildren(panel('Jobs', { flush: true, hint: `${int(d.rows.length)} shown` }, h('div', { style: { padding: '12px 16px 0' } }, filters),
      h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' },
        h('thead', null, h('tr', null, ['Job no', 'Received', 'Type', 'Asset', 'Owner', 'Problem', 'NOC ticket', 'Engineer', 'Coverage', 'Status', 'Days'].map((t) => h('th', null, t)))),
        h('tbody', null, rows.length ? rows : h('tr', null, h('td', { colspan: '11', class: 'muted' }, 'No jobs match.')))))));
  }
  load();
  return { destroy() { dead = true; } };
}

// ================================================================ stage 1: receive (new job card)
function mountReceive(root) {
  let asset = null, lists = null;
  const out = h('div', { class: 'grid' });
  root.append(h('div', { class: 'page', 'data-mod': 'spr' }, pageHead('Receive asset', 'Helpdesk: find the asset, then fill in who brought it and the problem. The job no is given when you click Receive.',
    [h('a', { class: 'btn', href: '#/maint' }, icon('arrow--left', 'sm'), 'Register')]), out));

  const q = h('input', { id: 'mr-find', type: 'text', class: 'no-upper', placeholder: 'CPF no, name, host name or serial no (desktop, workstation, printer, UPS, scanner)', autocomplete: 'off' });
  const found = h('div'), card = h('div');
  const now = h('input', { type: 'text', id: 'mr-now', readonly: true, value: when(new Date().toISOString()) });
  const clock = setInterval(() => { now.value = when(new Date().toISOString()); }, 30000);
  // live list while typing: "CPF no - name" for people, "asset id - type - make/model" for serial / host / asset id matches
  const pop = h('div', { class: 'gs-pop', id: 'mr-find-pop', role: 'listbox', hidden: true });
  q.setAttribute('role', 'combobox'); q.setAttribute('aria-controls', 'mr-find-pop'); q.setAttribute('aria-expanded', 'false'); q.setAttribute('aria-autocomplete', 'list');
  let hits = [], idx = -1, ctl;
  const closePop = () => { pop.hidden = true; q.setAttribute('aria-expanded', 'false'); idx = -1; };
  function mark(i) {
    hits.forEach((x, n) => x.el.setAttribute('aria-selected', String(n === i)));
    idx = i;
    if (i >= 0) { hits[i].el.scrollIntoView({ block: 'nearest' }); q.setAttribute('aria-activedescendant', hits[i].el.id); }
  }
  async function pick(term) {
    closePop();
    try {
      const { rows, note } = await get('/api/maint/lookup', { q: term });
      if (!rows.length) { found.replaceChildren(note ? h('div', { class: 'mr-warn' }, note) : h('p', { class: 'muted' }, `No asset found for "${term}". Check the number, or look in Assets.`)); return; }
      if (rows.length === 1) { found.replaceChildren(); choose(rows[0]); return; }
      found.replaceChildren(h('p', { class: 'muted' }, `${rows.length} assets match - pick the one brought in:`), h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' }, h('tbody', null,
        rows.map((r) => h('tr', { class: 'mr-hit', onClick: () => { found.replaceChildren(); choose(r); } }, h('td', { class: 'mono' }, r.asset_key), h('td', null, humanize(r.asset_type)),
          h('td', null, `${r.make || ''} ${r.model || ''}`), h('td', { class: 'mono' }, r.hostname || ''), h('td', { class: 'mono' }, r.serial_no || ''), h('td', null, r.user_name ? person(r.user_name) : ''),
          h('td', null, r.open_job ? badge('Open job ' + r.open_job.job_no, 'warn') : r.blocked ? badge('Not covered', 'mute') : covBadge(r.coverage))))))));
    } catch (e) { fail(e); }
  }
  function renderPop(res, term) {
    hits = []; pop.replaceChildren();
    const group = (label, list, row) => {
      if (!list.length) return;
      const box = h('div', { class: 'gs-group', role: 'group', 'aria-label': label }, h('h3', null, h('span', null, label), h('span', null, String(list.length))));
      list.forEach((x) => {
        const [t, sub, key] = row(x);
        const el = h('div', { class: 'gs-item', role: 'option', id: 'mr-hit-' + hits.length, 'aria-selected': 'false' }, h('span', { class: 't' }, hilite(t, term)), h('span', { class: 's' }, hilite(sub, term)));
        const it = { el, key };
        el.addEventListener('mousedown', (e) => { e.preventDefault(); q.value = key; pick(key); });
        el.addEventListener('mousemove', () => mark(hits.indexOf(it)));
        hits.push(it); box.append(el);
      });
      pop.append(box);
    };
    group('People (CPF no - name)', res.people, (p) => [p.cpf, `${person(p.name || '')}${p.n > 1 ? ` - ${p.n} assets` : ''}`, p.cpf]);
    group('Assets (asset id - type - make/model)', res.assets, (a) => [a.asset_key, [humanize(a.asset_type), `${a.make || ''} ${a.model || ''}`.trim(), a.serial_no].filter(Boolean).join(' - '), a.asset_key]);
    if (!hits.length) pop.append(h('div', { class: 'gs-empty' }, `Nothing matches "${term}".`));
    pop.hidden = false; q.setAttribute('aria-expanded', 'true');
    mark(hits.length ? 0 : -1);
  }
  q.addEventListener('input', debounce(async () => {
    asset = null; card.replaceChildren(); found.replaceChildren(); refreshLists();
    const term = q.value.trim();
    if (term.length < 2) { closePop(); return; }
    ctl?.abort(); ctl = new AbortController();
    try { renderPop(await get('/api/maint/suggest', { q: term }, { signal: ctl.signal }), term); } catch (e) { if (e.name !== 'AbortError') fail(e); }
  }, 150));
  q.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); if (pop.hidden && hits.length) { pop.hidden = false; q.setAttribute('aria-expanded', 'true'); } mark(Math.min(hits.length - 1, idx + 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); mark(Math.max(0, idx - 1)); }
    else if (e.key === 'Enter') { e.preventDefault(); if (!pop.hidden && hits[idx]) { q.value = hits[idx].key; pick(hits[idx].key); } else if (q.value.trim().length >= 3) pick(q.value.trim()); }
    else if (e.key === 'Escape') closePop();
  });
  q.addEventListener('blur', () => setTimeout(closePop, 120));
  q.addEventListener('focus', () => { if (hits.length && !asset && q.value.trim().length >= 2) { pop.hidden = false; q.setAttribute('aria-expanded', 'true'); } });

  function choose(r) {
    if (r.open_job) { toast(`${r.asset_key} already has an open job - opening it.`); router.go('maint/job/' + r.open_job.job_no); return; }
    if (r.blocked) { card.replaceChildren(h('div', { class: 'mr-warn' }, r.blocked)); return; }
    asset = r;
    const kv = [['Asset (CI)', entity('asset', r.asset_key, r.asset_key)], ['Type / model', `${humanize(r.asset_type)} / ${r.make || ''} ${r.model || ''}`], ['Serial no', h('span', { class: 'mono' }, r.serial_no || '—')],
      ['Host name', h('span', { class: 'mono' }, r.hostname || '—')], ['Owner / CPF no', `${r.user_name ? person(r.user_name) : '—'}${r.cpf_no ? ' / ' + r.cpf_no : ''}`],
      ['Location', [r.location_code, r.floor_area, r.room].filter(Boolean).join(', ') || '—'], ['Coverage today', [covBadge(r.coverage), r.coverage !== 'OUT_OF_COVER' && r.cover_expiry_date ? ` till ${date(r.cover_expiry_date)}` : '']],
      ['Repair history', r.history ? `${r.history} earlier job${r.history === 1 ? '' : 's'}` : 'No earlier jobs']];
    card.replaceChildren(h('div', { class: 'kv compact' }, kv.map(([k, v]) => [h('div', { class: 'k' }, k), h('div', { class: 'v' }, v)])),
      ...r.warnings.map((w) => h('div', { class: 'mr-warn' }, icon('warning'), ' ', w)));
    mobile.value = r.user_mobile || '';
    email.value = r.owner_email || cpfMail(r.cpf_no);
    refreshLists();
  }

  const self = h('input', { type: 'radio', name: 'mr-by', value: 'SELF', checked: true }), other = h('input', { type: 'radio', name: 'mr-by', value: 'OTHER' });
  const bCpf = h('input', { type: 'text', id: 'mr-bcpf', inputmode: 'numeric', maxlength: '10' }), bName = h('input', { type: 'text', id: 'mr-bname', maxlength: '120' }), bMail = h('input', { id: 'mr-bmail', type: 'email', maxlength: '120' });
  const otherRow = h('div', { class: 'mr-form', hidden: true }, frow('mr-bcpf', 'CPF no of the person', bCpf), frow('mr-bname', 'Name', bName), frow('mr-bmail', 'Their e-mail (optional, gets a copy)', bMail));
  [self, other].forEach((x) => x.addEventListener('change', () => { otherRow.hidden = !other.checked; }));
  bCpf.addEventListener('change', async () => { if (!bCpf.value.trim()) return; try { const p = await get('/api/maint/person', { cpf: bCpf.value.trim() }); bName.value = person(p.name); bMail.value = p.email || cpfMail(bCpf.value); } catch (e) { toast(e.message, 'warn'); } });
  const mobile = h('input', { type: 'text', id: 'mr-mob', inputmode: 'tel', maxlength: '40' }), ext = h('input', { type: 'text', id: 'mr-ext', maxlength: '20' });
  const email = h('input', { id: 'mr-mail', type: 'email', maxlength: '120' });
  const prob = h('select', { id: 'mr-pcat' }), prio = select('mr-prio', [['NORMAL', 'Normal'], ['HIGH', 'High'], ['CRITICAL', 'Critical / VIP']], 'NORMAL');
  const ptext = h('textarea', { id: 'mr-ptext', maxlength: '4000', rows: '4' });
  const acc = h('div', { class: 'mr-checks' }), accOther = h('input', { type: 'text', id: 'mr-acco', maxlength: '300' });
  const cond = h('textarea', { id: 'mr-cond', maxlength: '2000', rows: '3' });
  const consent = h('input', { type: 'checkbox', checked: true });
  const photos = h('input', { id: 'mr-photos', type: 'file', accept: 'image/*', multiple: true });
  function refreshLists() {
    if (!asset) { prob.replaceChildren(opt('', 'Find the asset first')); acc.replaceChildren(h('p', { class: 'muted' }, 'Find the asset first.')); return; }
    get('/api/maint/lists', { kind: asset.kind }).then((l) => {
      lists = l;
      prob.replaceChildren(opt('', 'Choose…'), ...l.PROBLEM.map((x) => opt(x)));
      acc.replaceChildren(...l.ACCESSORY.map((x) => checkOpt(h('input', { type: 'checkbox', value: x }), x)));
    }).catch(fail);
  }
  refreshLists();
  const prioHint = () => `Target: ${META?.priority_days?.[prio.value] ?? '—'} day(s)`;
  const prioRow = frow('mr-prio', 'Priority', prio, prioHint());
  prio.addEventListener('change', () => { prioRow.querySelector('.hint').textContent = prioHint(); });

  const go = h('button', { class: 'btn cta', type: 'button', onClick: submit }, icon('printer'), 'Receive and print slip');
  async function submit() {
    if (!asset) { toast('Find the asset first.', 'bad'); q.focus(); return; }
    go.disabled = true;
    const win = window.open('', '_blank');   // opened inside the click, so the browser does not block it; filled once the job no is known
    try {
      const r = await send('/api/maint/receive', { asset_key: asset.asset_key, brought_by: other.checked ? 'OTHER' : 'SELF', brought_cpf: bCpf.value, brought_name: bName.value, brought_email: bMail.value,
        mobile: mobile.value, ext: ext.value, owner_email: email.value, problem_cat: prob.value, problem_text: ptext.value, priority: prio.value,
        accessories: [...acc.querySelectorAll('input:checked')].map((x) => x.value), accessories_other: accOther.value, condition_text: cond.value, format_consent: consent.checked });
      const pics = await uploadPhotos(r.job_no, photos.files);
      if (win) win.location = docUrl(r.job_no, 'slip');
      doneDialog(r, pics);
    } catch (e) { win?.close(); fail(e); } finally { go.disabled = false; }
  }
  function doneDialog(r, pics) {
    const steps = ['Checked the required fields', 'Checked that the asset has no other open job', `Job no ${r.job_no} given and job card saved - status Received, by Helpdesk`,
      'Asset details and coverage saved on the job as they are today', 'Timeline and activity log updated', 'Receipt slip opened for printing (the slip file is not stored)',
      r.mail.ok ? `Slip e-mailed to ${email.value}` : `Slip NOT e-mailed: ${r.mail.error} - use Resend on the job card`, pics ? `${pics} condition photo(s) saved` : null, 'Job moved to stage 2 - waiting for an engineer'].filter(Boolean);
    openModal({ title: `Job ${r.job_no} received`, body: h('ol', { class: 'tight' }, steps.map((s) => h('li', null, s))),
      actions: [{ label: 'Print slip again', onClick: () => { window.open(docUrl(r.job_no, 'slip'), '_blank', 'noopener'); return false; } }, { label: 'Open job card', primary: true, onClick: () => router.go('maint/job/' + r.job_no) }] });
  }

  meta().then(() => {
    prioRow.querySelector('.hint').textContent = prioHint();
    out.replaceChildren(
      panel('1. Find the asset', { cls: 'span-12' }, h('div', { class: 'mr-form' }, h('div', { class: 'wide' }, frow('mr-find', 'Find by CPF no, name, host name or serial no', h('div', { class: 'mr-ac' }, q, pop), 'Results show while you type: people as CPF no - name, assets as asset id - type - make/model. Pick one with the mouse or the arrow keys and Enter.')),
        frow('mr-job', 'Job no (automatic)', h('input', { type: 'text', id: 'mr-job', readonly: true, value: 'Given when you click Receive' })), frow('mr-now', 'Received on (system date and time)', now),
        frow('mr-rby', 'Received by', h('input', { type: 'text', id: 'mr-rby', readonly: true, value: 'Helpdesk' }))), found, card),
      panel('Who brought it', { cls: 'span-6' }, h('div', { class: 'radio-row', role: 'radiogroup', 'aria-label': 'Brought by', style: { display: 'flex', gap: '18px', marginBottom: '8px' } },
        h('label', null, self, ' Self (asset owner)'), h('label', null, other, ' Sent through someone')), otherRow,
        h('div', { class: 'mr-form' }, frow('mr-mob', 'Mobile no *', mobile), frow('mr-ext', 'Office ext', ext),
          h('div', { class: 'wide' }, frow('mr-mail', "Owner's e-mail *", email, "Filled as the owner's CPF no @ongc.co.in - change it if needed. The receipt slip and every report go here.")))),
      panel('Problem and condition', { cls: 'span-6' }, h('div', { class: 'mr-form' }, frow('mr-pcat', 'Problem category *', prob), prioRow,
        h('div', { class: 'wide' }, frow('mr-ptext', 'Problem reported by the user *', ptext)), h('div', { class: 'wide' }, frow('mr-cond', 'Physical condition on receipt', cond)),
        h('div', { class: 'wide' }, frow('mr-photos', 'Condition photos (up to 4)', photos)))),
      panel('Accessories received', { cls: 'span-12' }, acc, h('div', { class: 'mr-form', style: { marginTop: '8px' } }, frow('mr-acco', 'Other', accOther)),
        checkOpt(consent, "User agrees the disk may be formatted if needed (data backup is the user's responsibility)"),
        h('div', { class: 'btn-row', style: { justifyContent: 'flex-end', marginTop: '12px' } }, go)));
    q.focus();
  }).catch((e) => out.replaceChildren(errorBlock(e)));
  return { destroy() { clearInterval(clock); } };
}

async function uploadPhotos(no, files) {
  let n = 0;
  for (const f of [...(files || [])].slice(0, 4)) {
    try {
      const data = await shrink(f);
      await send(`/api/maint/jobs/${encodeURIComponent(no)}/photo`, { name: f.name, mime: 'image/jpeg', data });
      n += 1;
    } catch (e) { toast(`Photo ${f.name}: ${e.message}`, 'warn'); }
  }
  return n;
}

function shrink(file) {
  // scale to at most 1280 px and re-encode as JPEG, so a phone photo fits the 600 KB limit
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, 1280 / Math.max(img.width, img.height));
      const c = document.createElement('canvas');
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(img.src);
      resolve(c.toDataURL('image/jpeg', 0.8).split(',')[1]);
    };
    img.onerror = () => reject(new Error('not a picture'));
    img.src = URL.createObjectURL(file);
  });
}

// ================================================================ job card (stages 2-6)
export function mountMaintJob(root) {
  const [, sub, no] = router.current().path;
  if (sub === 'new') return mountReceive(root);
  let dead = false, j = null, view = null;
  const head = h('div'), body = h('div', { class: 'grid' });
  root.append(h('div', { class: 'page', 'data-mod': 'spr' }, head, body));
  body.append(loading());

  async function load(keepView) {
    try {
      await meta();
      j = await get('/api/maint/jobs/' + encodeURIComponent(no));
      if (dead) return;
      if (!keepView || view == null) view = stageOf(j);
      draw();
    } catch (e) { if (!dead) body.replaceChildren(h('div', { class: 'span-12' }, errorBlock(e, load))); }
  }
  const act = async (step, payload, msg) => {
    const r = await send(`/api/maint/jobs/${encodeURIComponent(j.job_no)}/${step}`, payload || {});
    toast(msg);
    if (r.mail && !r.mail.ok) toast(`E-mail not sent: ${r.mail.error}`, 'warn');
    await load();
    return r;
  };
  const tryAct = (...a) => act(...a).catch(fail);
  const open = () => !['HANDED_OVER', 'CANCELLED'].includes(j.status);

  function draw() {
    const s = j.snapshot;
    head.replaceChildren(pageHead(`Job ${j.job_no}`, [humanize(j.kind), ' ', entity('asset', j.asset_key, j.asset_key), ` · owner ${j.owner_name ? person(j.owner_name) : '—'}`,
      j.noc_ticket ? [' · NOC ticket ', h('span', { class: 'mono' }, j.noc_ticket)] : null, ' · ', statusBadge(j.status), j.overdue ? [' ', badge('Over target', 'bad')] : null],
      [h('a', { class: 'btn', href: '#/maint' }, icon('arrow--left', 'sm'), 'Register')]));
    const cur = j.status === 'CANCELLED' ? -1 : stageOf(j);
    const done = (i) => j.status === 'HANDED_OVER' || i < cur;
    const stepper = h('div', { class: 'span-12 wo-flow' }, h('ol', { class: 'wo-stepper mr-steps', 'aria-label': 'Stages of this job' }, STAGES.map((t, i) => h('li', {
      class: (done(i) ? 'done' : i === cur ? 'now' : '') + (i === view ? ' sel' : ''), 'aria-current': i === view ? 'step' : null, tabindex: '0', role: 'button',
      onClick: () => { view = i; draw(); }, onKeydown: (e) => { if (e.key === 'Enter') { view = i; draw(); } } },
    h('span', { class: 'n' }, done(i) ? icon('checkmark') : i + 1), h('span', null, h('strong', null, t), h('small', null, done(i) ? 'done' : i === cur ? 'now' : i === view ? 'viewing' : ''))))),
    j.status === 'CANCELLED' ? h('p', { class: 'wo-next' }, `Cancelled: ${j.cancel_reason}`) : null);

    const facts = h('div', { class: 'kv compact' }, [['Asset (CI)', entity('asset', j.asset_key, j.asset_key)], ['Model', `${s.make || ''} ${s.model || ''}`.trim() || '—'], ['Serial no', h('span', { class: 'mono' }, s.serial_no || '—')],
      ['Host name', h('span', { class: 'mono' }, s.hostname || '—')], ['Owner', `${j.owner_name ? person(j.owner_name) : '—'}${j.owner_cpf ? ' / ' + j.owner_cpf : ''}`], ['E-mail', h('span', { class: 'email' }, j.owner_email)],
      ['Mobile / ext', `${j.mobile}${j.ext ? ' / ' + j.ext : ''}`], ['Coverage at receipt', covBadge(s.coverage)], ['Engineer', j.engineer_key ? person(j.engineer_name || j.engineer_key) : 'Not assigned'],
      ['Priority', `${humanize(j.priority)} (target ${META.priority_days[j.priority]} d)`], ['Turnaround', `${days(j.turnaround.total_s)} total · ${days(j.turnaround.net_s)} net of waiting`]]
      .map(([k, v]) => [h('div', { class: 'k' }, k), h('div', { class: 'v' }, v)]));
    const docs = h('div', { class: 'btn-row' }, h('a', { class: 'btn', href: docUrl(j.job_no, 'slip'), target: '_blank', rel: 'noopener' }, icon('document'), 'Receipt slip'),
      j.has_report ? h('a', { class: 'btn', href: docUrl(j.job_no, 'report'), target: '_blank', rel: 'noopener' }, icon('document'), 'Diagnosis report') : null,
      j.has_handover ? h('a', { class: 'btn', href: docUrl(j.job_no, 'handover'), target: '_blank', rel: 'noopener' }, icon('document'), 'Hand-over note') : null);
    const admin = j.can.admin ? h('div', { class: 'btn-row' },
      j.has_report && !j.reviewed_at ? h('button', { class: 'btn', type: 'button', onClick: () => tryAct('review', {}, 'Report marked reviewed') }, icon('checkmark'), 'Mark report reviewed') : null,
      open() ? h('button', { class: 'btn danger', type: 'button', onClick: () => reasonDialog('Cancel this job', 'The job stays on record as cancelled.', 'cancel', 'Job cancelled') }, 'Cancel job…') : null,
      ['READY', 'HANDED_OVER'].includes(j.status) ? h('button', { class: 'btn', type: 'button', onClick: () => reasonDialog('Reopen this job', 'It goes back to Repair; the closing report must be written again.', 'reopen', 'Job reopened') }, icon('undo'), 'Reopen…') : null) : null;
    const review = j.has_report ? h('p', { class: 'muted small' }, j.reviewed_at ? `Report reviewed by ${j.reviewed_by}, ${when(j.reviewed_at)}` : 'Report not reviewed yet') : null;
    const timeline = h('ul', { class: 'wo-timeline' }, j.events.map((e) => h('li', null, e.text,
      e.kind === 'MAIL' && e.detail && !e.detail.ok && (j.can.desk || j.can.work) ? [' ', h('button', { class: 'btn ghost', type: 'button', onClick: () => send(`/api/maint/jobs/${encodeURIComponent(j.job_no)}/resend`, { what: e.detail.what }).then((r) => { toast(r.ok ? 'E-mail sent' : `Still not sent: ${r.error}`, r.ok ? null : 'bad'); load(true); }).catch(fail) }, icon('send'), 'Resend')] : null,
      h('div', { class: 'faint' }, `${when(e.at)} · ${e.by_user}`))));
    const stagePanel = [receiveView, diagnoseView, repairView, testView, closeView, handoverView][view]();
    body.replaceChildren(stepper, h('div', { class: 'span-8 stack-v' }, stagePanel),
      h('div', { class: 'span-4 stack-v' }, nocPanel(), panel('Asset and owner', { flush: true }, facts), panel('Documents', {}, docs, review, admin), panel('Timeline', { flush: true }, timeline)));
  }

  function reasonDialog(title, lead, step, msg) {
    const r = h('textarea', { id: 'mr-reason', maxlength: '300' });
    openModal({ title, lead, body: frow('mr-reason', 'Reason', r), actions: [{ label: 'Back' }, { label: title.split(' ')[0], danger: step === 'cancel', primary: step !== 'cancel', onClick: () => act(step, { reason: r.value }, msg) }] });
  }

  const ro = (pairs) => h('div', { class: 'kv compact' }, pairs.map(([k, v]) => [h('div', { class: 'k' }, k), h('div', { class: 'v' }, v ?? '—')]));
  const btns = (...b) => h('div', { class: 'btn-row', style: { justifyContent: 'flex-end', marginTop: '12px' } }, b);

  function receiveView() {
    const add = j.can.desk && open() && j.photos.length < 4 ? h('input', { type: 'file', accept: 'image/*', 'aria-label': 'Add a condition photo', onChange: async (e) => { if (await uploadPhotos(j.job_no, e.target.files)) { toast('Photo saved'); load(true); } } }) : null;
    return panel('1. Received', {}, ro([['Received on', when(j.received_at)], ['Received by', 'Helpdesk'], ['Brought by', j.brought_by === 'SELF' ? 'Self (asset owner)' : `${person(j.brought_name || '')}${j.brought_cpf ? ', CPF ' + j.brought_cpf : ''} - on behalf of the owner`],
      ['Problem', `${j.problem_cat} - ${j.problem_text}`], ['Accessories', [...(j.accessories || []), j.accessories_other].filter(Boolean).join(', ') || 'None'], ['Condition', j.condition_text], ['Format consent', j.format_consent ? 'Yes' : 'No']]),
    h('h3', { class: 'flabel', style: { marginTop: '12px' } }, 'Condition photos'),
    h('div', { class: 'mr-photos' }, j.photos.length ? j.photos.map((p) => h('a', { href: `/api/maint/jobs/${encodeURIComponent(j.job_no)}/photo/${p}`, target: '_blank', rel: 'noopener' }, h('img', { src: `/api/maint/jobs/${encodeURIComponent(j.job_no)}/photo/${p}`, alt: 'Condition photo' }))) : h('span', { class: 'muted' }, 'None.'), add));
  }

  function nocPanel() {
    const can = j.status !== 'CANCELLED' && (j.can.desk || j.can.work);
    if (!can) return panel('NOC ticket no', {}, h('p', { class: 'mono' }, j.noc_ticket || '—'));
    const noc = h('input', { type: 'text', id: 'mr-noc', class: 'mono', maxlength: '60', value: j.noc_ticket || '', 'aria-label': 'NOC ticket no' });
    return panel('NOC ticket no', { hint: j.noc_ticket ? null : 'not entered yet' }, h('div', { class: 'mr-inline' }, noc,
      h('button', { class: 'btn', type: 'button', onClick: () => tryAct('noc', { noc_ticket: noc.value }, 'NOC ticket no saved') }, j.noc_ticket ? 'Update' : 'Save')),
    h('p', { class: 'hint' }, 'From the NOC ticketing system. Optional while the job is in progress - enter or correct it at any time, even after hand-over.'));
  }

  function diagnoseView() {
    const editable = j.can.work && ['DIAGNOSIS', 'REPAIR'].includes(j.status);
    let assign;
    if (j.can.desk && open()) {
      const s = select('mr-eng', META.engineers.map((e) => [e.key, person(e.name)]), j.engineer_key, 'Choose an engineer…');
      // the main action of this stage is Assign until someone is assigned; after that it is Save diagnosis
      assign = h('div', { class: 'mr-inline' }, s, h('button', { class: j.engineer_key ? 'btn' : 'btn cta', type: 'button', onClick: () => tryAct('assign', { engineer_key: s.value }, 'Engineer assigned') }, j.engineer_key ? 'Change engineer' : 'Assign'));
    } else assign = h('div', null, j.engineer_key ? person(j.engineer_name || j.engineer_key) : 'Not assigned yet');
    const top = h('div', { class: 'mr-form two' }, frow('mr-eng', 'Assigned engineer', assign),
      frow('mr-dstart', 'Diagnosis started', h('div', { id: 'mr-dstart', class: 'mr-value' }, j.diag_at ? when(j.diag_at) : 'When an engineer is assigned')));
    if (!editable) {
      return panel('2. Diagnose', {}, top, h('hr', { class: 'mr-rule' }),
        j.fault_cat ? ro([['Fault category', j.fault_cat], ['Repair route', META.routes[j.repair_route]], ['Observations', j.observations], ['Root cause', j.root_cause]])
          : h('p', { class: 'muted' }, j.engineer_key ? 'Waiting for the assigned engineer to diagnose.' : 'Assign an engineer to start the diagnosis.'));
    }
    const fault = select('mr-fault', j.lists.FAULT, j.fault_cat, 'Choose…');
    const route = select('mr-route', Object.entries(META.routes), j.repair_route, 'Choose…');
    const obs = h('textarea', { id: 'mr-obs', rows: '4', maxlength: '4000' }, j.observations || '');
    const root_ = h('input', { type: 'text', id: 'mr-root', maxlength: '1000', value: j.root_cause || '' });
    return panel('2. Diagnose', {}, top, h('hr', { class: 'mr-rule' }),
      h('div', { class: 'mr-form two' }, frow('mr-fault', `Fault category (${humanize(j.kind)}) *`, fault), frow('mr-route', 'Repair route *', route),
        h('div', { class: 'wide' }, frow('mr-obs', "Engineer's observations *", obs)), h('div', { class: 'wide' }, frow('mr-root', 'Root cause *', root_))),
      btns(h('button', { class: j.engineer_key ? 'btn cta' : 'btn primary', type: 'button', onClick: () => tryAct('diagnose', { fault_cat: fault.value, repair_route: route.value, observations: obs.value, root_cause: root_.value }, 'Diagnosis saved') }, 'Save diagnosis')));
  }

  function repairView() {
    const work = j.can.work && ['REPAIR', 'AWAITING_PART', 'WITH_VENDOR', 'TESTING'].includes(j.status);
    const actions = j.events.filter((e) => ['ACTION', 'PART', 'STATUS'].includes(e.kind) && e.event_id).slice().reverse();
    const txt = h('textarea', { id: 'mr-act', rows: '3', maxlength: '4000' });
    const waiting = ['AWAITING_PART', 'WITH_VENDOR'].includes(j.status);
    const w = j.wait_detail || {};
    const parts = j.parts.map((p) => h('tr', { class: p.void_reason ? 'muted' : null }, h('td', null, p.part, p.void_reason ? h('div', { class: 'faint' }, `Entered by mistake: ${p.void_reason}`) : null),
      h('td', { class: 'mono' }, p.old_serial || ''), h('td', { class: 'mono' }, p.new_serial || ''), h('td', null, p.source ? humanize(p.source) : ''),
      h('td', null, badge(META.coverage[p.coverage] + (p.cost != null ? ` (Rs ${p.cost})` : ''), p.coverage === 'CHARGEABLE' ? 'bad' : 'ok')), h('td', { class: 'mono' }, p.ref || ''),
      h('td', null, p.disposal ? humanize(p.disposal) : ''), h('td', null, work && !p.void_reason ? h('button', { class: 'btn ghost', type: 'button', title: 'Mark this line as entered by mistake', onClick: () => voidPart(p) }, 'Wrong line…') : null)));
    return [
      panel('3. Repair - actions taken', {}, h('ul', { class: 'wo-timeline' }, actions.length ? actions.map((e) => h('li', null, e.text, h('div', { class: 'faint' }, `${when(e.at)} · ${e.by_user}`))) : h('li', null, 'Nothing yet.')),
        waiting ? h('div', { class: 'mr-warn' }, `${META.status[j.status]} since ${when(j.wait_since)}`, w.vendor ? ` - ${w.vendor}${w.docket ? ', docket ' + w.docket : ''}` : '', w.expected ? `, expected ${date(w.expected)}` : '', w.note ? ` - ${w.note}` : '') : null,
        work ? [frow('mr-act', 'Add an action (name and time are stamped automatically)', txt), h('div', { class: 'btn-row' },
          h('button', { class: 'btn', type: 'button', onClick: () => tryAct('action', { text: txt.value }, 'Action added') }, icon('add'), 'Add action'),
          !waiting ? h('button', { class: 'btn', type: 'button', onClick: () => waitDialog('AWAITING_PART') }, icon('pause'), 'Set awaiting part…') : null,
          !waiting ? h('button', { class: 'btn', type: 'button', onClick: () => waitDialog('WITH_VENDOR') }, icon('send'), 'Send to vendor…') : null,
          waiting ? h('button', { class: 'btn', type: 'button', onClick: () => tryAct('resume', {}, 'Back to repair') }, icon('play'), j.status === 'AWAITING_PART' ? 'Part received' : 'Back from vendor') : null)] : null),
      panel('Parts replaced', { flush: true }, h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' },
        h('thead', null, h('tr', null, ['Part', 'Old serial', 'New serial', 'Source', 'Covered under', 'Vendor / OEM ref', 'Faulty part', ''].map((t) => h('th', null, t)))),
        h('tbody', null, parts.length ? parts : h('tr', null, h('td', { colspan: '8', class: 'muted' }, 'No parts replaced.'))))),
      work ? h('div', { style: { padding: '12px 16px' } }, h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: partDialog }, icon('add'), 'Add part…'),
        j.status === 'REPAIR' ? h('button', { class: 'btn cta', type: 'button', onClick: () => tryAct('repair-done', {}, 'Sent to testing') }, 'Repair done - go to testing') : null)) : null),
    ];
  }

  function waitDialog(kind) {
    const exp = h('input', { id: 'mr-exp', type: 'date' }), note = h('input', { type: 'text', id: 'mr-wnote', maxlength: '500' });
    const vendor = h('input', { type: 'text', id: 'mr-vendor', maxlength: '120' }), docket = h('input', { type: 'text', id: 'mr-docket', maxlength: '80' });
    openModal({ title: kind === 'WITH_VENDOR' ? 'Send to vendor / OEM' : 'Awaiting part', lead: 'The owner is e-mailed a delay notice. The waiting time is counted separately in the turnaround.',
      body: h('div', null, kind === 'WITH_VENDOR' ? [frow('mr-vendor', 'Vendor / OEM *', vendor), frow('mr-docket', 'Docket / challan no', docket)] : null, frow('mr-exp', 'Expected by', exp), frow('mr-wnote', 'Note', note)),
      actions: [{ label: 'Back' }, { label: 'Save and notify owner', primary: true, onClick: () => act('wait', { kind, expected: exp.value, note: note.value, vendor: vendor.value, docket: docket.value }, META.status[kind]) }] });
  }

  function partDialog() {
    const names = h('datalist', { id: 'mp-names' });
    const part = h('input', { type: 'text', id: 'mp-part', maxlength: '200', list: 'mp-names', autocomplete: 'off', class: 'mr-caps' }), oldS = h('input', { type: 'text', id: 'mp-old', maxlength: '80' }), newS = h('input', { type: 'text', id: 'mp-new', maxlength: '80' });
    const source = select('mp-src', META.sources.map((x) => [x, humanize(x)]), '', 'Choose…'), cov = select('mp-cov', Object.entries(META.coverage), s0(), 'Choose…');
    const cost = h('input', { id: 'mp-cost', type: 'number', min: '0', step: '0.01' }), ref = h('input', { type: 'text', id: 'mp-ref', maxlength: '120' });
    const disp = select('mp-disp', META.disposal.map((x) => [x, humanize(x)]), '', 'Choose…');
    const costRow = frow('mp-cost', 'Cost (Rs) *', cost); costRow.hidden = true;
    cov.addEventListener('change', () => { costRow.hidden = cov.value !== 'CHARGEABLE'; });
    const suggest = debounce(() => get('/api/maint/parts', { q: part.value }).then((r) => names.replaceChildren(...r.rows.map((x) => h('option', { value: x })))).catch(() => {}), 250);
    part.addEventListener('input', () => { const at = part.selectionStart; part.value = part.value.toUpperCase(); part.setSelectionRange(at, at); suggest(); });
    suggest();
    part.addEventListener('change', () => { if (/(HDD|SSD|HARD ?DIS[KC]|DISK|NVME)/i.test(part.value)) disp.value = 'KEPT BY ONGC (DATA SECURITY)'; });
    function s0() { const c = j.snapshot.coverage; return c === 'OUT_OF_COVER' ? '' : c; }
    openModal({ title: 'Add a replaced part', lead: 'A faulty hard disk or SSD always stays with ONGC (data security).',
      body: h('div', { class: 'mr-form' }, h('div', { class: 'wide' }, frow('mp-part', 'Part *', part, 'Pick a part used before, or type a new one.'), names), frow('mp-old', 'Old part serial', oldS), frow('mp-new', 'New part serial', newS), frow('mp-src', 'Source', source),
        frow('mp-cov', 'Covered under *', cov), costRow, frow('mp-ref', 'Vendor / OEM case or order ref', ref), frow('mp-disp', 'Faulty part', disp)),
      actions: [{ label: 'Back' }, { label: 'Add part', primary: true, onClick: () => act('part', { part: part.value, old_serial: oldS.value, new_serial: newS.value, source: source.value, coverage: cov.value, cost: cost.value, ref: ref.value, disposal: disp.value }, 'Part added') }] });
  }

  function voidPart(p) {
    const r = h('input', { type: 'text', id: 'mp-void', maxlength: '300' });
    openModal({ title: 'Wrong part line', lead: `"${p.part}" stays on record, marked as entered by mistake.`, body: frow('mp-void', 'Why is it wrong?', r),
      actions: [{ label: 'Back' }, { label: 'Mark as wrong', danger: true, onClick: () => act('part/void', { part_id: p.part_id, reason: r.value }, 'Line marked') }] });
  }

  function testView() {
    const editable = j.can.work && j.status === 'TESTING' && j.test_result !== 'PASS';
    const prev = j.test_checks || {};
    const ans = new Map(j.lists.TEST.map((t) => [t, prev[t] || 'PASS']));
    let passBtn = null;
    const sync = () => { if (passBtn) passBtn.disabled = [...ans.values()].includes('FAIL'); };
    const radios = (item, i) => h('div', { class: 'mr-rg', role: 'radiogroup', 'aria-label': item }, [['PASS', 'Pass', 'pass'], ['FAIL', 'Fail', 'fail'], ['NA', 'N/A', 'na']].map(([v, t, cls]) =>
      h('label', { class: 'mr-rb ' + cls }, h('input', { type: 'radio', name: 'mr-t' + i, value: v, checked: ans.get(item) === v ? true : null, onChange: () => { ans.set(item, v); sync(); } }), t)));
    const list = j.lists.TEST.map((t, i) => h('div', { class: 'mr-test' }, h('span', null, t), editable ? radios(t, i) : badge({ PASS: 'Pass', FAIL: 'Fail', NA: 'N/A' }[prev[t]] || 'Not checked', { PASS: 'ok', FAIL: 'bad' }[prev[t]] || 'mute')));
    if (!editable) {
      return panel(`4. Testing (${humanize(j.kind)} checklist)`, {}, list, j.test_findings ? ro([['Findings', j.test_findings], ['Result', j.test_result === 'PASS' ? badge('Pass', 'ok') : badge('Fail', 'bad')], ['Tested by', `${j.tested_by} · ${when(j.tested_at)}`]])
        : h('p', { class: 'muted' }, j.status === 'TESTING' ? 'Waiting for the assigned engineer.' : 'Testing starts once the repair is done.'));
    }
    const findings = h('textarea', { id: 'mr-find2', rows: '4', maxlength: '4000' });
    queueMicrotask(sync);
    return panel(`4. Testing (${humanize(j.kind)} checklist)`, {}, list, h('div', { class: 'mr-form', style: { marginTop: '12px' } }, h('div', { class: 'wide' }, frow('mr-find2', 'Test findings *', findings)),
      frow('mr-tby', 'Tested by', h('input', { type: 'text', id: 'mr-tby', readonly: true, value: user()?.display_name ? person(user().display_name) : '' }))),
    btns(h('button', { class: 'btn', type: 'button', onClick: () => tryAct('test', { result: 'FAIL', findings: findings.value, checks: Object.fromEntries(ans) }, 'Test failed - back to repair') }, 'Fail - back to repair'),
      passBtn = h('button', { class: 'btn cta', type: 'button', title: 'Not while a check is marked Fail', onClick: () => tryAct('test', { result: 'PASS', findings: findings.value, checks: Object.fromEntries(ans) }, 'Test passed') }, 'Pass - write closing report')));
  }

  function closeView() {
    const editable = j.can.work && ['DIAGNOSIS', 'REPAIR', 'TESTING'].includes(j.status) && j.fault_cat;
    if (!editable) {
      return panel('5. Closing - diagnosis report', {}, j.outcome ? ro([['Outcome', META.outcomes[j.outcome]], ['Resolution', j.resolution], ['Advice', j.advice], ['Closed by', `${j.closed_by} · ${when(j.ready_at)}`], ['NOC ticket no', j.noc_ticket]])
        : h('p', { class: 'muted' }, 'Written by the engineer after a passed test (or when the asset is not repairable).'), j.has_report ? btns(h('a', { class: 'btn', href: docUrl(j.job_no, 'report'), target: '_blank', rel: 'noopener' }, icon('document'), 'Open diagnosis report')) : null);
    }
    const outcome = select('mr-out', Object.entries(META.outcomes), j.test_result === 'PASS' ? 'REPAIRED' : j.repair_route === 'NOT_REPAIRABLE' ? 'NOT_REPAIRABLE' : '', 'Choose…');
    const res = h('textarea', { id: 'mr-res', rows: '4', maxlength: '4000' }), adv = h('input', { type: 'text', id: 'mr-adv', maxlength: '1000' });
    return panel('5. Closing - diagnosis report', {}, h('div', { class: 'mr-form' }, frow('mr-out', 'Final outcome *', outcome), frow('mr-tat', 'Turnaround (calculated)', h('input', { type: 'text', id: 'mr-tat', readonly: true, value: `${days(j.turnaround.total_s)} total · ${days(j.turnaround.net_s)} net` })),
      h('div', { class: 'wide' }, frow('mr-res', 'Resolution summary *', res)), h('div', { class: 'wide' }, frow('mr-adv', 'Advice to the user', adv))),
    btns(h('button', { class: 'btn cta', type: 'button', onClick: () => tryAct('close', { outcome: outcome.value, resolution: res.value, advice: adv.value }, 'Report saved and e-mailed') }, icon('send'), 'Close report and send')));
  }

  function handoverView() {
    if (j.status === 'HANDED_OVER') {
      return panel('6. Handed over', {}, ro([['Handed to', `${person(j.handed_to_name || '')}${j.handed_to_cpf ? ', CPF ' + j.handed_to_cpf : ''}`], ['Reason (not the owner)', j.handed_reason], ['Handed over on', when(j.handed_at)],
        ['Engineer', j.handed_engineer ? person(j.handed_engineer) : '—'], ['Helpdesk', j.handed_helpdesk], ['Accessories returned', (j.accessories_returned || []).join(', ') || 'None'], ['Note', j.accessories_note],
        ['Checks', (j.handover_checks || []).join(', ')], ['Feedback', j.feedback ? `${j.feedback} / 5` : null], ['Remarks', j.user_remarks]]));
    }
    if (!(j.can.desk && j.status === 'READY')) return panel('6. Hand over', {}, h('p', { class: 'muted' }, j.status === 'CANCELLED' ? 'Cancelled.' : 'The helpdesk hands the asset over once the closing report is done.'));
    const own = h('input', { type: 'radio', name: 'mr-to', checked: true }), oth = h('input', { type: 'radio', name: 'mr-to' });
    const tCpf = h('input', { type: 'text', id: 'mr-tcpf', inputmode: 'numeric', maxlength: '10' }), tName = h('input', { type: 'text', id: 'mr-tname', readonly: true }), reason = h('input', { type: 'text', id: 'mr-treason', maxlength: '300' });
    const otherRow = h('div', { class: 'mr-form', hidden: true }, frow('mr-tcpf', 'CPF no *', tCpf), frow('mr-tname', 'Name', tName), h('div', { class: 'wide' }, frow('mr-treason', 'Reason / authorised by owner *', reason)));
    [own, oth].forEach((x) => x.addEventListener('change', () => { otherRow.hidden = !oth.checked; }));
    tCpf.addEventListener('change', async () => { try { tName.value = person((await get('/api/maint/person', { cpf: tCpf.value.trim() })).name); } catch (e) { tName.value = ''; toast(e.message, 'warn'); } });
    const accBoxes = (j.accessories || []).map((a) => h('input', { type: 'checkbox', value: a, checked: true }));
    const note = h('input', { type: 'text', id: 'mr-anote', maxlength: '500' });
    const checks = j.lists.HANDOVER.map((c) => h('input', { type: 'checkbox', value: c }));
    const fb = select('mr-fb', [['5', '5 - Excellent'], ['4', '4 - Good'], ['3', '3 - Fair'], ['2', '2 - Poor'], ['1', '1 - Very poor']], '', 'Not given');
    const remarks = h('input', { type: 'text', id: 'mr-rem', maxlength: '500' });
    const desk = select('mr-desk', [['Helpdesk', 'Helpdesk']], 'Helpdesk');
    return panel('6. Hand over', {}, h('div', { style: { display: 'flex', gap: '18px', marginBottom: '8px' }, role: 'radiogroup', 'aria-label': 'Handed to' },
      h('label', null, own, ` Asset owner (${j.owner_name ? person(j.owner_name) : '—'})`), h('label', null, oth, " Someone else on the owner's behalf")), otherRow,
    h('div', { class: 'mr-form' }, frow('mr-hon', 'Handed over on (system date and time)', h('input', { type: 'text', id: 'mr-hon', readonly: true, value: when(new Date().toISOString()) })),
      frow('mr-heng', 'Engineer (assigned)', h('input', { type: 'text', id: 'mr-heng', readonly: true, value: j.engineer_key ? person(j.engineer_name || j.engineer_key) : '—' })), frow('mr-desk', 'Helpdesk', desk)),
    h('div', { class: 'grid', style: { marginTop: '10px' } },
      h('div', { class: 'span-6' }, h('div', { class: 'flabel' }, 'Accessories returned (received at stage 1)'), accBoxes.length ? accBoxes.map((b) => checkOpt(b, b.value)) : h('p', { class: 'muted' }, 'None were received.'),
        frow('mr-anote', 'Note (required if something is not returned)', note)),
      h('div', { class: 'span-6' }, h('div', { class: 'flabel' }, `Hand-over checks (${humanize(j.kind)})`), checks.map((b) => checkOpt(b, b.value)))),
    h('div', { class: 'mr-form', style: { marginTop: '10px' } }, frow('mr-fb', 'User feedback', fb), h('div', { class: 'wide' }, frow('mr-rem', 'User remarks', remarks))),
    btns(h('a', { class: 'btn', href: docUrl(j.job_no, 'report'), target: '_blank', rel: 'noopener' }, icon('document'), 'Diagnosis report'),
      h('button', { class: 'btn cta', type: 'button', onClick: () => confirmBox({ title: `Hand over and close job ${j.job_no}?`, lead: 'The hand-over note is made and the owner is e-mailed every report. The job then becomes read-only.', confirm: 'Hand over and close' })
        .then((ok) => ok && tryAct('handover', { to: oth.checked ? 'OTHER' : 'OWNER', to_cpf: tCpf.value, reason: reason.value, accessories_returned: accBoxes.filter((b) => b.checked).map((b) => b.value), accessories_note: note.value,
          handover_checks: checks.filter((b) => b.checked).map((b) => b.value), feedback: fb.value, user_remarks: remarks.value, helpdesk: desk.value }, 'Handed over - job closed')) }, icon('checkmark'), 'Hand over and close job')));
  }

  load();
  return { destroy() { dead = true; } };
}

// ================================================================ reports
export function mountMaintReports(root) {
  const body = h('div', { class: 'grid' });
  root.append(h('div', { class: 'page', 'data-mod': 'spr' }, pageHead('Maintenance reports', 'Turnaround, parts by coverage, repeat failures and the most-faulty models.', [h('a', { class: 'btn', href: '#/maint' }, icon('arrow--left', 'sm'), 'Register')]), body));
  body.append(loading());
  const table = (cols, rows) => h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' }, h('thead', null, h('tr', null, cols.map(([, t]) => h('th', null, t)))),
    h('tbody', null, rows.length ? rows.map((r) => h('tr', null, cols.map(([k, , f]) => h('td', { class: typeof r[k] === 'number' ? 'num' : null }, f ? f(r[k], r) : r[k] ?? '—')))) : h('tr', null, h('td', { colspan: String(cols.length), class: 'muted' }, 'Nothing yet.')))));
  Promise.all([meta(), get('/api/maint/summary')]).then(([, s]) => {
    body.replaceChildren(
      panel('Turnaround by engineer (handed over)', { cls: 'span-6', flush: true }, table([['engineer_key', 'Engineer', (v) => (v ? person(v) : '—')], ['jobs', 'Jobs'], ['avg_days', 'Avg days'], ['avg_net_days', 'Avg days net of waiting'], ['feedback', 'Avg feedback']], s.by_engineer)),
      panel('By asset type', { cls: 'span-6', flush: true }, table([['kind', 'Type', humanize], ['jobs', 'Jobs'], ['open', 'Open'], ['avg_days', 'Avg days to hand over']], s.by_kind)),
      panel('Parts by coverage', { cls: 'span-6', flush: true, hint: 'what warranty and AMC saved' }, table([['coverage', 'Covered under', (v) => META.coverage[v]], ['parts', 'Parts'], ['cost', 'Cost (Rs, chargeable)']], s.parts)),
      panel('Repeat repairs (2+ jobs in 90 days)', { cls: 'span-6', flush: true }, table([['asset_key', 'Asset', (v) => entity('asset', v, v)], ['model', 'Model'], ['jobs', 'Jobs']], s.repeat)),
      panel('Most-faulty models', { cls: 'span-12', flush: true }, table([['model', 'Model'], ['kind', 'Type', humanize], ['jobs', 'Jobs']], s.models)));
  }).catch((e) => body.replaceChildren(errorBlock(e)));
  return {};
}

// ================================================================ lists (administrators)
export function mountMaintLists(root) {
  let kind = 'DESKTOP';
  const body = h('div');
  const pick = select('ml-kind', ['DESKTOP', 'PRINTER', 'UPS', 'SCANNER', 'LAPTOP', 'SERVER'].map((k) => [k, humanize(k)]), kind);
  pick.addEventListener('change', () => { kind = pick.value; load(); });
  root.append(h('div', { class: 'page', 'data-mod': 'spr' }, pageHead('Maintenance lists', 'Problem categories, accessories, faults, test checklist and hand-over checks for each asset type. A retired item stays on old jobs.',
    [pick, h('a', { class: 'btn', href: '#/maint' }, icon('arrow--left', 'sm'), 'Register')]), body));
  const NAMES = { PROBLEM: 'Problem categories (stage 1)', ACCESSORY: 'Accessories (stages 1 and 6)', FAULT: 'Fault categories (stage 2)', TEST: 'Test checklist (stage 4)', HANDOVER: 'Hand-over checks (stage 6)' };
  async function load() {
    try {
      const l = await get('/api/maint/lists', { kind, all: '1' });
      body.replaceChildren(h('div', { class: 'grid' }, Object.entries(NAMES).map(([key, title]) => {
        const add = h('input', { type: 'text', maxlength: '120', 'aria-label': `New item for ${title}` });
        const save = (item, active) => send('/api/maint/lists', { kind, list: key, item, active }).then(() => { toast(active ? 'Saved' : 'Retired'); load(); }).catch(fail);
        return panel(title, { cls: 'span-6' }, h('ul', { class: 'tight' }, l[key].map((x) => h('li', { class: x.active ? null : 'faint' }, x.item, ' ',
          h('button', { class: 'btn ghost', type: 'button', onClick: () => save(x.item, !x.active) }, x.active ? 'Retire' : 'Bring back')))),
        isAdmin() ? h('div', { class: 'btn-row tight' }, add, h('button', { class: 'btn', type: 'button', onClick: () => save(add.value, true) }, icon('add'), 'Add')) : null);
      })));
    } catch (e) { body.replaceChildren(errorBlock(e, load)); }
  }
  load();
  return {};
}
