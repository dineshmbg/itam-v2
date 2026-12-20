// PM to do: this quarter's assets, each with two buttons - All OK or Problem. The second-check and owner buttons only appear when the
// server has sign-off switched on (pmwo.SIGN_OFF, off since 2026-12-20).
import { get, send } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { toast } from '../ui/toast.js';
import { date, int, pct, person } from '../core/format.js';
import * as router from '../core/router.js';
import { isAdmin } from '../core/session.js';
import { columnsDialog, loadColumns } from '../ui/columns.js';
import { entity } from '../ui/hovercard.js';
import { errorBlock, loading, pageHead } from './common.js';
import { finishDialog, ownerDialog, stateBadges, verifyDialog } from './pm-wo-common.js';

const TABS = [['open', 'To do'], ['all', 'Everything'], ['overdue', 'Late'], ['verify', 'Waiting for second check'], ['owner', "Waiting for owner's OK"], ['deferral', 'Asked for more time'], ['closed', 'Finished']];
const COUNT_OF = { all: 'total', open: 'open', overdue: 'overdue', verify: 'verify', owner: 'owner', deferral: 'deferral', closed: 'closed' };
const PAGE = 300;

// Every column the list can show, in the default order. The person's own order/visibility is saved as the "pm_work" view.
const COLS = [
  { key: 'asset', label: 'Asset', render: (r) => [entity('asset', r.asset_key, r.asset_key), r.model ? h('div', { class: 'faint' }, r.model) : null] },
  { key: 'class', label: 'Class', render: (r) => [r.asset_class || '', r.sign_off && h('span', { class: 'crit', title: `Criticality ${r.criticality}${r.verify_required ? ' - technical verification required' : ''}` }, r.criticality)] },
  { key: 'engineer', label: 'Engineer', render: (r) => (r.engineer_name ? person(r.engineer_name) : h('span', { class: 'badge bad' }, 'Unassigned')) },
  { key: 'location', label: 'Location', render: (r) => r.location_code || '' },
  { key: 'owner', label: 'Used by', render: (r) => [r.owner_name ? person(r.owner_name) : r.owner_dept || h('span', { class: 'faint' }, '—'), r.owner_kind === 'SECTION' ? h('div', { class: 'faint' }, 'section') : null] },
  { key: 'due', label: 'Due', signOff: true, render: (r) => [date(r.eff_due), r.defer_status === 'APPROVED' ? h('div', { class: 'faint' }, 'deferred') : null] },
  { key: 'stage', label: 'Status', render: (r) => h('a', { href: `#/pm/wo/${r.wo_id}`, title: `Open ${r.wo_no}` }, stateBadges(r).map(([t, tone]) => h('span', { class: 'badge ' + tone, style: { marginRight: '4px' } }, t)), r.open_findings ? h('span', { class: 'badge bad' }, `${r.open_findings} problem${r.open_findings > 1 ? 's' : ''}`) : null) },
];

export function mountPmWork(root) {
  let dead = false, timer = null, sum = null, rows = [], total = 0, cols = COLS.map((c) => ({ ...c, visible: true }));
  const p = router.current().params;
  const state = { quarter: p.get('quarter') || '', bucket: p.get('bucket') || 'open', q: p.get('q') || '', engineer: p.get('engineer') || '', cls: p.get('cls') || '' };
  const selected = new Set();
  const sub = h('span', null, 'Loading…');
  const tools = h('div', { class: 'btn-row tight' });
  const kpis = h('div');
  const tabs = h('div', { class: 'wo-tabs', role: 'tablist', 'aria-label': 'Stage' });
  const filters = h('div', { class: 'toolbar', role: 'search' });
  const bar = h('div', { class: 'wo-bulk', hidden: true, role: 'region', 'aria-label': 'Selected work orders' });
  const table = h('div', { class: 'tbl-wrap' });
  const more = h('div', { class: 'toolbar', hidden: true });
  root.append(h('div', { class: 'page', 'data-mod': 'pm' }, pageHead('PM to do', sub, tools), kpis, h('div', { class: 'spacer' }), h('section', { class: 'panel' }, tabs, filters, bar, table, more)));
  table.append(loading());

  const sync = () => router.setParams({ ...state, bucket: state.bucket === 'open' ? '' : state.bucket });
  const args = (extra = {}) => ({ ...(state.quarter ? { quarter: state.quarter } : {}), ...(state.bucket !== 'all' ? { bucket: state.bucket } : {}), ...(state.q ? { q: state.q } : {}), ...(state.engineer ? { engineer: state.engineer } : {}), ...(state.cls ? { cls: state.cls } : {}), ...extra });

  async function loadSummary() {
    sum = await get('/api/pmwo/summary', state.quarter ? { quarter: state.quarter } : {});
    if (dead) return;
    state.quarter = sum.quarter;
    const k = sum.kpi;
    sub.textContent = `${sum.quarter} · ${int(k.done)} of ${int(k.total)} done · ${sum.quarter === sum.current ? `${int(sum.days_left)} days left` : 'past quarter'}`;
    drawStages();
    drawTabs();
  }

  function drawStages() {
    const k = sum.kpi, f = sum.findings, admin = isAdmin();
    const open = k.todo + k.progress;
    const card = (n, title, count, line, bucket, turn, tone) => h('button', { type: 'button', class: 'wo-stage' + (turn ? ' turn' : ''), 'data-tone': tone || null, 'aria-pressed': String(state.bucket === bucket),
      onClick: () => { state.bucket = bucket; selected.clear(); sync(); drawTabs(); drawStages(); load(); } },
      h('span', { class: 'wo-stage-h' }, n ? h('span', { class: 'n' }, n) : null, title, turn ? h('span', { class: 'badge info' }, 'Your turn') : null), h('span', { class: 'wo-stage-v' }, int(count)), h('span', { class: 'wo-stage-s' }, line));
    if (!sum.sign_off) {
      kpis.replaceChildren(h('div', { class: 'wo-stages', role: 'group', 'aria-label': 'Where the PM work stands' },
        card(null, 'To do', open, k.overdue ? `${int(k.overdue)} late` : 'not done yet', 'open', false, k.overdue ? 'bad' : null),
        card(null, 'Done', k.done, `${pct(k.pct_done)} of all ${int(k.total)}`, 'done', false, 'ok'),
        card(null, 'Everything', k.total, 'done and not done', 'all', false, null),
        h('a', { class: 'wo-stage', href: '#/pm/findings', 'data-tone': f.open ? 'warn' : null }, h('span', { class: 'wo-stage-h' }, 'Problems to fix'), h('span', { class: 'wo-stage-v' }, int(f.open)), h('span', { class: 'wo-stage-s' }, f.open ? 'open the list' : 'nothing open'))));
      return;
    }
    const need = [];
    if (k.overdue) need.push(`${int(k.overdue)} late`);
    if (k.deferral) need.push(`${int(k.deferral)} asking for more time`);
    if (f.call_needed) need.push(`${int(f.call_needed)} problem${f.call_needed > 1 ? 's' : ''} need a call`);
    if (k.disputed) need.push(`${int(k.disputed)} sent back by the owner`);
    kpis.replaceChildren(
      h('div', { class: 'wo-stages', role: 'group', 'aria-label': 'Where the PM work stands' },
        card('1', 'Do the checks', open, k.progress ? `${int(k.progress)} already started` : 'not started yet', 'open', !admin && open > 0, k.overdue ? 'bad' : null),
        card('2', 'Second check', k.verify, 'a different person checks the work', 'verify', admin && k.verify > 0, k.verify ? 'warn' : null),
        card("3", "Owner's OK", k.owner, `no reply in ${sum.ack_days} days = accepted`, 'owner', admin && k.owner > 0, null),
        card('4', 'Finished', k.closed, `${pct(k.pct_done)} of all ${int(k.total)} done`, 'closed', false, 'ok')),
      h('div', { class: 'wo-attn' + (need.length ? ' has' : '') }, need.length ? [icon('warning--alt--filled'), h('strong', null, 'Needs attention: '), need.join(' · '), ' ', h('a', { href: '#/pm/findings' }, 'See problems found')] : [icon('checkmark--filled'), 'Nothing needs attention right now.']),
      h('details', { class: 'wo-how' }, h('summary', null, 'How a PM works'),
        h('ol', null, h('li', null, h('strong', null, 'Do the checks. '), 'The engineer opens the work order, marks each line Pass, Fail or N/A and signs. Many assets can be marked at once from the list.'),
          h('li', null, h('strong', null, 'Second check. '), 'For important equipment (and a sample of the rest) a different administrator confirms the work was done properly.'),
          h('li', null, h('strong', null, "Owner's OK. "), `The person (or section) that uses the asset confirms the visit happened. Until owners can sign in themselves, an administrator records their answer. No reply in ${sum.ack_days} days counts as accepted.`),
          h('li', null, h('strong', null, 'Finished. '), 'When both checks are done the work order closes. A failed line becomes a "problem found" that needs a call to CIPL.'))));
  }

  function drawTabs() {
    tabs.hidden = !sum.sign_off;      // the cards above are the only filter in the simple flow
    if (tabs.hidden) return;
    const k = sum.kpi;
    const cnt = { ...k, open: k.todo + k.progress };
    tabs.replaceChildren(...TABS.map(([id, label]) => h('button', { type: 'button', role: 'tab', 'aria-selected': String(state.bucket === id), class: 'wo-tab', onClick: () => { state.bucket = id; selected.clear(); sync(); drawTabs(); load(); } },
      label, h('span', { class: 'n' }, int(cnt[COUNT_OF[id]] ?? 0)))));
  }

  function drawFilters() {
    const q = h('input', { type: 'search', class: 'no-upper', placeholder: 'Search asset, engineer, location, user…', 'aria-label': 'Search', value: state.q, autocomplete: 'off' });
    q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => { state.q = q.value.trim(); selected.clear(); sync(); load(); }, 300); });
    const eng = isAdmin() ? h('select', { 'aria-label': 'Engineer', onChange: (e) => { state.engineer = e.target.value; selected.clear(); sync(); load(); } },
      [h('option', { value: '' }, 'Every engineer'), ...sum.by_engineer.map((r) => h('option', { value: r.label, selected: r.label === state.engineer }, r.label === 'UNASSIGNED' ? 'Unassigned' : person(r.label)))]) : null;
    const cls = h('select', { 'aria-label': 'Class', onChange: (e) => { state.cls = e.target.value; selected.clear(); sync(); load(); } },
      [h('option', { value: '' }, 'Every class'), ...sum.by_class.map((r) => h('option', { value: r.label, selected: r.label === state.cls }, r.label))]);
    const qs = sum.quarters.length > 1 ? h('select', { 'aria-label': 'Quarter', onChange: (e) => { state.quarter = e.target.value; selected.clear(); sync(); start(); } },
      sum.quarters.map((l) => h('option', { value: l, selected: l === state.quarter }, l))) : null;
    filters.replaceChildren(...[qs, h('div', { class: 'field' }, q), eng, cls].filter(Boolean));
  }

  function drawTools() {
    tools.replaceChildren(...[
      isAdmin() && !sum.generated ? h('button', { class: 'btn', type: 'button', onClick: generate }, icon('add'), 'Create this quarter\'s list') : null,
      h('button', { class: 'btn', type: 'button', onClick: () => columnsDialog({ name: 'pm_work', columns: cols, onApply: (next) => { cols = next || COLS.map((c) => ({ ...c, visible: true })); drawTable(); } }) }, icon('settings'), 'Columns'),
      h('a', { class: 'btn', href: '#/pm/checklists' }, icon('document'), 'What to check')].filter(Boolean));
  }

  async function generate() {
    try { const r = await send('/api/pmwo/generate', {}); toast(r.created ? `${int(r.created)} work orders created${r.legacy ? ` (${int(r.legacy)} already done this quarter)` : ''}` : 'Nothing to create - every asset already has its work order'); start(); } catch (e) { toast(e.message, 'bad'); }
  }

  async function load(offset = 0) {
    if (!offset) { table.replaceChildren(loading()); more.hidden = true; }
    try {
      const d = await get('/api/pmwo/list', args({ limit: PAGE, offset }));
      if (dead) return;
      rows = offset ? rows.concat(d.rows) : d.rows;
      total = d.total;
      drawTable();
    } catch (e) { if (!dead) table.replaceChildren(errorBlock(e, () => load())); }
  }

  function drawBar() {
    const n = selected.size;
    bar.hidden = !n;
    if (!n) return;
    const ids = [...selected];
    const b = state.bucket;
    const acts = [];
    if (['all', 'open', 'overdue'].includes(b)) acts.push(h('button', { class: 'btn primary', type: 'button', onClick: () => finishDialog({ ids, onDone: finished }) }, icon('checkmark'), `All OK on these ${n}…`));
    const signOff = sum.sign_off && isAdmin();
    if (signOff && ['all', 'verify'].includes(b)) acts.push(h('button', { class: 'btn', type: 'button', onClick: () => verifyDialog({ ids, approve: true, onDone: start }) }, icon('checkmark--outline'), 'Second check done'), h('button', { class: 'btn', type: 'button', onClick: () => verifyDialog({ ids, approve: false, onDone: start }) }, 'Send back…'));
    if (signOff && ['all', 'owner'].includes(b)) acts.push(h('button', { class: 'btn', type: 'button', onClick: () => ownerDialog({ ids, owner: ids.length === 1 ? rows.find((r) => r.wo_id === ids[0])?.owner_name : '', onDone: start }) }, icon('user'), "Owner says OK…"), h('button', { class: 'btn', type: 'button', onClick: () => ownerDialog({ ids, dispute: true, onDone: start }) }, 'Owner disagrees…'));
    bar.replaceChildren(h('strong', null, `${n} selected`), ...acts, h('button', { class: 'btn ghost', type: 'button', onClick: () => { selected.clear(); drawTable(); } }, 'Clear'));
  }

  const finished = () => { selected.clear(); start(); };
  const canFinish = (r) => ['OPEN', 'IN_PROGRESS'].includes(r.state) && sum.quarter === sum.current;
  const withResult = (cells, result) => [cells[0], result, ...cells.slice(1)];      // the buttons sit next to the asset, never scrolled out of sight
  const shown = () => cols.filter((c) => c.visible && (sum.sign_off || !c.signOff));

  function drawTable() {
    drawBar();
    if (!rows.length) { table.replaceChildren(h('div', { class: 'muted', style: { padding: '16px' } }, sum.kpi.total ? state.bucket === 'open' && !state.q && !state.engineer && !state.cls ? 'All done - nothing left for this quarter.' : 'Nothing matches.' : (isAdmin() ? 'No PM list yet for this quarter. Use "Create this quarter\'s list".' : 'The PM list for this quarter has not been created yet.'))); more.hidden = true; return; }
    const all = h('input', { type: 'checkbox', 'aria-label': 'Select all shown', checked: rows.length && rows.every((r) => selected.has(r.wo_id)) });
    all.addEventListener('change', () => { rows.filter((r) => sum.sign_off || canFinish(r)).forEach((r) => (all.checked ? selected.add(r.wo_id) : selected.delete(r.wo_id))); drawTable(); });
    table.replaceChildren(h('table', { class: 'tbl' },
      h('thead', null, h('tr', null, h('th', { style: { width: '32px' } }, all), withResult(shown().map((c) => h('th', null, c.label)), h('th', null, 'Result')))),
      h('tbody', null, rows.map((r) => {
        const cb = h('input', { type: 'checkbox', 'aria-label': `Select ${r.asset_key}`, checked: selected.has(r.wo_id), disabled: !sum.sign_off && !canFinish(r) ? true : null });
        cb.addEventListener('change', () => { if (cb.checked) selected.add(r.wo_id); else selected.delete(r.wo_id); drawBar(); });
        return h('tr', null, h('td', null, cb), withResult(shown().map((c) => h('td', null, c.render({ ...r, sign_off: sum.sign_off }))), h('td', null, canFinish(r) ? h('span', { class: 'btn-row tight wo-act' },
          h('button', { class: 'btn', type: 'button', 'aria-label': `All OK on ${r.asset_key}`, onClick: () => finishDialog({ ids: [r.wo_id], asset: r.asset_key, onDone: finished }) }, icon('checkmark'), 'All OK'),
          h('button', { class: 'btn', type: 'button', 'aria-label': `Problem on ${r.asset_key}`, onClick: () => finishDialog({ ids: [r.wo_id], asset: r.asset_key, problem: true, onDone: finished }) }, icon('warning'), 'Problem')) : null)));
      }))));
    more.hidden = rows.length >= total;
    more.replaceChildren(h('span', { class: 'muted' }, `Showing ${int(rows.length)} of ${int(total)}`), h('button', { class: 'btn', type: 'button', onClick: () => load(rows.length) }, 'Show more'));
  }

  async function start() {
    try { cols = await loadColumns('pm_work', COLS); await loadSummary(); if (dead) return; drawTools(); drawFilters(); await load(); } catch (e) { if (!dead) table.replaceChildren(errorBlock(e, start)); }
  }
  start();
  return { onLive: () => { loadSummary().catch(() => {}); }, destroy() { dead = true; clearTimeout(timer); } };
}
