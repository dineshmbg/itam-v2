// Monitoring data retention: how long measurements are kept, exactly what would be removed, and a switch that stays OFF until an administrator confirms it.
// Only measurements are covered; assets, targets, alerts, evidence and the activity log are never removed by this job.
import { get, send } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { date, when } from '../core/format.js';
import { toast } from '../ui/toast.js';
import { openModal } from '../ui/modal.js';
import { checkOpt, errorBlock, pageHead, panel } from './common.js';

const table = (heads, rows) => h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' }, h('thead', null, h('tr', null, heads.map((t) => h('th', { scope: 'col' }, t)))), h('tbody', null, rows)));
const mb = (b) => (b >= 1e9 ? (b / 1e9).toFixed(2) + ' GB' : (b / 1e6).toFixed(1) + ' MB');
const day = (d) => date(String(d).slice(0, 10));
let fid = 0;
const field = (label, input, hint) => { const id = 'rt-f' + (++fid); input.id = id; return h('div', { class: 'frow' }, h('label', { class: 'flabel', for: id }, label), input, hint ? h('div', { class: 'hint' }, hint) : null); };

export function mountMonitoringRetention(root) {
  let dead = false, grants = [];
  const body = h('div', { class: 'grid' });
  root.append(h('div', { class: 'page' }, pageHead('Data retention', 'How long monitoring measurements are kept. Switched off until an administrator turns it on.'), body));

  function editDialog(r) {
    const keep = h('input', { type: 'text', inputmode: 'numeric', value: String(r.policy.keep_days) });
    const on = h('input', { type: 'checkbox', checked: r.policy.enabled });
    const phrase = h('input', { type: 'text', autocomplete: 'off', placeholder: r.confirm_phrase });
    openModal({ title: 'Retention policy', lead: 'Switching on, or shortening the period while on, permanently removes measurements older than the period. Switching off is always allowed.',
      body: h('div', null, field('Keep measurements for (days)', keep, `${r.limits.min_keep} to ${r.limits.max_keep}. Only whole days older than this are ever removed.`), h('div', { class: 'frow' }, checkOpt(on, ' Remove measurements older than this period')),
        field('Confirmation', phrase, `Needed to switch on or shorten: type ${r.confirm_phrase}`)),
      actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/retention', { keep_days: keep.value, enabled: on.checked, confirm: phrase.value }).then(() => { toast('Retention policy saved'); load(); }) }] });
  }

  async function load() {
    try {
      const [me, r] = await Promise.all([get('/api/mon/me'), get('/api/mon/retention')]);
      if (dead) return;
      grants = me.grants;
      const p = r.policy, on = p.enabled;
      const banner = h('div', { class: 'mon-banner ' + (on ? 'demo' : 'live') + ' span-12', role: 'status' }, icon(on ? 'warning' : 'information'), h('div', null,
        on ? [h('strong', null, 'Clean-up is ON. '), `Measurements older than ${p.keep_days} days are removed automatically, one whole day at a time. `] : [h('strong', null, 'Clean-up is OFF. '), 'Nothing is ever removed; the measurement table only grows. '],
        `Stored: ${r.stored.days} day(s), ${mb(r.stored.bytes)}${r.stored.oldest ? ', oldest ' + day(r.stored.oldest) : ''}.`));
      const act = grants.includes('admin') ? h('button', { class: 'btn', type: 'button', onClick: () => editDialog(r) }, 'Change policy') : null;
      const plan = r.plan.length ? table(['Day', 'Rows', 'Size'], r.plan.map((x) => h('tr', null, h('td', null, day(x.day)), h('td', null, String(x.row_count)), h('td', null, mb(x.bytes)))))
        : h('p', { class: 'muted pad' }, `Nothing is older than ${p.keep_days} days, so nothing would be removed.`);
      const runs = r.runs.length ? table(['Removed at', 'Day', 'Rows', 'Size', 'Keep period'], r.runs.map((x) => h('tr', null, h('td', null, when(x.ran_at)), h('td', null, day(x.day)), h('td', null, String(x.row_count)), h('td', null, mb(x.bytes)), h('td', null, x.keep_days + ' days'))))
        : h('p', { class: 'muted pad' }, 'Nothing has ever been removed.');
      body.replaceChildren(banner,
        h('div', { class: 'span-12' }, panel('Policy', { hint: p.updated_by ? `Last changed by ${p.updated_by}, ${when(p.updated_at)}` : 'Default policy, never changed' }, h('p', null, `Keep ${p.keep_days} days. ${on ? 'ON' : 'OFF'}.`), p.last_run_note ? h('p', { class: 'muted small' }, `${p.last_run_note} (${when(p.last_run_at)})`) : null, act)),
        h('div', { class: 'span-12' }, panel('What would be removed', { hint: `${r.plan.length} day(s), ${r.plan_rows} rows, ${mb(r.plan_bytes)} - shown whether or not the clean-up is on`, flush: true }, plan)),
        h('div', { class: 'span-12' }, panel('Removal history', { hint: 'Kept after the data is gone', flush: true }, runs)));
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }
  load();
  return { destroy() { dead = true; } };
}
