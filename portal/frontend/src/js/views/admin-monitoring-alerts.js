// Monitoring alerts: what is wrong now (with the evidence and who is on it), the rules that raise alerts, maintenance windows, and e-mail set-up.
// Honest by design: e-mail says "set up needed" until a test message has succeeded; a refused measurement never counts as healthy; every action is logged.
import { get, send } from '../core/api.js';
import { h, icon } from '../core/dom.js';
import { when } from '../core/format.js';
import { toast } from '../ui/toast.js';
import { openModal } from '../ui/modal.js';
import { errorBlock, pageHead, panel } from './common.js';

const STATE = { pending: ['warn', 'pending', 'Pending'], firing: ['bad', 'warning--filled', 'Firing'], acknowledged: ['mute', 'checkmark--outline', 'Acknowledged'], resolved: ['ok', 'checkmark--filled', 'Resolved'] };
const SEV = { critical: ['bad', 'Critical'], warning: ['warn', 'Warning'] };
const NSTATUS = { sent: ['ok', 'Sent'], pending: ['warn', 'Waiting to send'], failed: ['bad', 'Failed'], skipped: ['mute', 'Not sent'] };
const COND = { gt: 'is above', lt: 'is below', eq: 'equals', no_data: 'sends no data for' };
const table = (heads, rows) => h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl' }, h('thead', null, h('tr', null, heads.map((t) => h('th', { scope: 'col' }, t)))), h('tbody', null, rows)));
const badge = (map, k) => h('span', { class: 'badge ' + map[k][0] }, map[k][1] && map[k].length > 2 ? icon(map[k][1]) : null, map[k][map[k].length - 1]);
const field = (label, input, hint) => h('div', { class: 'frow' }, h('label', { class: 'flabel' }, label), input, hint ? h('div', { class: 'hint' }, hint) : null);
const inp = (v = '', props = {}) => h('input', { type: 'text', value: String(v ?? ''), ...props });

export function mountMonitoringAlerts(root) {
  let dead = false, grants = [];
  const body = h('div', { class: 'grid' });
  root.append(h('div', { class: 'page' }, pageHead('Monitoring alerts', 'What needs attention, the rules that raise it, quiet periods, and e-mail.'), body));
  const can = (g) => grants.includes(g);

  async function load() {
    try {
      const [me, al, ru, mw, em] = await Promise.all([get('/api/mon/me'), get('/api/mon/alerts'), get('/api/mon/rules'), get('/api/mon/maintenance'),
        get('/api/mon/alert-email').catch(() => null)]);
      if (dead) return;
      grants = me.grants;
      body.replaceChildren(...[mode(me), alertsPanel(al), rulesPanel(ru), windowsPanel(mw), em ? emailPanel(em) : null].filter(Boolean));
    } catch (e) { if (!dead) body.replaceChildren(errorBlock(e, load)); }
  }
  const act = async (fn, ok) => { try { await fn(); toast(ok); load(); return true; } catch (e) { toast(e.message, 'bad'); return false; } };

  function mode(me) {
    return me.mode === 'demo' ? h('div', { class: 'mon-banner demo span-12', role: 'status' }, icon('warning'), h('div', null, h('strong', null, 'DEMO DATA. '), 'These alerts come from simulated devices. Demo alerts are never e-mailed.')) : null;
  }

  async function openAlert(a) {
    const d = await get(`/api/mon/alerts/${a.alert_id}`);
    const ev = d.events.map((e) => h('tr', null, h('td', null, when(e.ts)), h('td', null, e.kind.replaceAll('_', ' ')), h('td', null, e.actor), h('td', null, e.detail?.note || e.detail?.text || e.detail?.to || (e.detail?.value != null ? String(e.detail.value) : ''))));
    const nt = d.notifications.map((n) => h('tr', null, h('td', null, n.channel === 'email' ? 'E-mail' : 'Portal'), h('td', null, badge(NSTATUS, n.status)), h('td', null, n.detail || '')));
    const note = inp('', { placeholder: 'Add a note (what you saw, what you did)', 'aria-label': 'Note', maxlength: '500' });
    const who = inp(d.alert.assigned_to || '', { placeholder: 'User name', 'aria-label': 'Assign to' });
    const live = d.alert.state !== 'resolved';
    const m = openModal({ title: d.alert.message, wide: true, lead: `${d.alert.rule_name} - opened ${when(d.alert.opened_at)}`, body: h('div', null,
      d.alert.runbook ? h('p', null, icon('launch'), ' What to do: ', h('a', { href: d.alert.runbook, target: '_blank', rel: 'noopener noreferrer' }, d.alert.runbook)) : null,
      d.alert.description ? h('p', { class: 'muted small' }, d.alert.description) : null,
      h('h3', null, 'What happened'), table(['When', 'What', 'Who', 'Detail'], ev),
      h('h3', null, 'Who was told'), nt.length ? table(['Where', 'Outcome', 'Detail'], nt) : h('p', { class: 'muted small' }, 'Nobody has been notified yet (a pending alert has not fired).'),
      can('ack') && live ? h('div', null, h('h3', null, 'Your action'), field('Note', note), field('Assign to', who), h('div', { class: 'btn-row' },
        d.alert.state === 'firing' ? h('button', { class: 'btn', type: 'button', onClick: async () => { if (await act(() => send(`/api/mon/alerts/${a.alert_id}/ack`, { note: note.value }), 'Acknowledged')) m.close(); } }, 'Acknowledge') : null,
        h('button', { class: 'btn', type: 'button', onClick: async () => { if (await act(() => send(`/api/mon/alerts/${a.alert_id}/note`, { text: note.value }), 'Note added')) m.close(); } }, 'Add note'),
        h('button', { class: 'btn', type: 'button', onClick: async () => { if (await act(() => send(`/api/mon/alerts/${a.alert_id}/assign`, { assignee: who.value }), 'Assigned')) m.close(); } }, 'Assign'),
        h('button', { class: 'btn danger', type: 'button', onClick: async () => { if (await act(() => send(`/api/mon/alerts/${a.alert_id}/resolve`, { note: note.value }), 'Resolved')) m.close(); } }, 'Resolve')),
      h('p', { class: 'muted small' }, 'Resolving by hand does not hide a real problem: if the measurement is still wrong the alert opens again.')) : null) });
  }

  function alertsPanel(al) {
    const rows = al.rows.map((a) => h('tr', null, h('td', null, badge(SEV, a.severity)), h('td', null, badge(STATE, a.state)),
      h('td', null, h('button', { class: 'link-btn', type: 'button', onClick: () => openAlert(a).catch((e) => toast(e.message, 'bad')) }, a.message)),
      h('td', null, when(a.opened_at)), h('td', null, a.assigned_to || '—'), h('td', null, a.reopen_count || '')));
    return panel('Alerts needing attention', { cls: 'span-12', flush: true, hint: `${al.rows.length} open in ${al.mode} mode` },
      rows.length ? table(['Severity', 'State', 'What', 'Opened', 'Assigned to', 'Reopened'], rows) : h('p', { class: 'empty' }, 'No open alerts. That means no enabled rule is breached right now - not that everything is monitored. Check the rules below and the coverage on the Monitoring page.'));
  }

  function ruleDialog(r) {
    r = r || { condition: 'gt', severity: 'warning', for_s: 300, enabled: false, email: false };
    const name = inp(r.name), metric = h('select', null, ...ru.metrics.map((m) => h('option', { value: m, selected: m === r.metric }, m)));
    const cond = h('select', null, ...Object.entries(COND).map(([k, v]) => h('option', { value: k, selected: k === r.condition }, v)));
    const thr = inp(r.threshold, { inputmode: 'decimal' }), clr = inp(r.clear_threshold, { inputmode: 'decimal' }), dur = inp(r.for_s, { inputmode: 'numeric' });
    const sev = h('select', null, ...['warning', 'critical'].map((s) => h('option', { value: s, selected: s === r.severity }, SEV[s][1])));
    const on = h('input', { type: 'checkbox', checked: !!r.enabled }), mail = h('input', { type: 'checkbox', checked: !!r.email }), run = inp(r.runbook, { placeholder: 'https://wiki/...' });
    const sync = () => { metric.disabled = cond.value === 'no_data'; thr.disabled = clr.disabled = cond.value === 'no_data'; };
    cond.addEventListener('change', sync); sync();
    const num = (el) => (el.value.trim() === '' ? null : el.value.trim());
    openModal({ title: r.rule_id ? 'Edit rule' : 'New rule', lead: 'Rules only read measurements; they never change a server.', body: h('div', null,
      field('Name', name), field('Measurement', metric, 'Ignored for "sends no data".'), field('Condition', cond), field('Threshold', thr, 'Units are those of the measurement (bytes, %, ms, days).'),
      field('Clear threshold', clr, 'Optional. The alert only clears beyond this value, so it does not flap.'), field('For how long (seconds)', dur, 'The condition must hold this long before the alert fires. For "no data": how long without a successful poll.'),
      field('Severity', sev), field('Runbook link', run), h('label', { class: 'opt' }, on, ' Rule is on'), h('label', { class: 'opt' }, mail, ' Also e-mail (critical at once, warnings in a digest)')),
    actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/rules', { rule_id: r.rule_id, name: name.value, metric: cond.value === 'no_data' ? '' : metric.value, condition: cond.value, threshold: num(thr), clear_threshold: num(clr),
      for_s: dur.value, severity: sev.value, enabled: on.checked, email: mail.checked, runbook: run.value }).then(() => { toast('Rule saved'); load(); }) }] });
  }
  let ru = { metrics: [], rules: [] };

  function rulesPanel(r) {
    ru = r;
    const rows = r.rules.map((x) => h('tr', null, h('td', null, x.name), h('td', null, x.condition === 'no_data' ? `A host ${COND.no_data} ${Math.round(x.for_s / 60)} min` : `${x.metric} ${COND[x.condition]} ${x.threshold} for ${x.for_s} s`),
      h('td', null, badge(SEV, x.severity)), h('td', null, x.enabled ? 'On' : 'Off'), h('td', null, x.email ? 'Yes' : 'No'), h('td', null, can('configure') ? h('button', { class: 'btn ghost', type: 'button', onClick: () => ruleDialog(x) }, icon('edit'), 'Edit') : '')));
    const tools = can('configure') ? h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: () => ruleDialog() }, icon('add'), 'New rule'),
      h('button', { class: 'btn', type: 'button', onClick: () => act(async () => { const o = await send('/api/mon/rules/starter', {}); toast(`${o.added} starter rule(s) added, all switched off`); }, 'Starter rules checked') }, 'Add starter rules')) : null;
    return panel('Rules', { cls: 'span-12', flush: true, hint: 'nothing is active until you switch a rule on' }, tools, rows.length ? table(['Name', 'Raises an alert when', 'Severity', 'State', 'E-mail', ''], rows) : h('p', { class: 'empty' }, 'No rules yet. "Add starter rules" adds a sensible set, switched off.'));
  }

  function windowDialog() {
    const name = inp('', { placeholder: 'e.g. Monthly patching' }), asset = inp('', { placeholder: 'Asset number (empty = every asset)', inputmode: 'numeric' });
    const from = h('input', { type: 'datetime-local' }), to = h('input', { type: 'datetime-local' }), why = inp('');
    openModal({ title: 'New maintenance window', lead: 'Alerts still open and are recorded, but nobody is e-mailed while the window is running.', body: h('div', null, field('Name', name), field('Asset number', asset), field('From', from), field('Until', to), field('Reason', why)),
      actions: [{ label: 'Cancel' }, { label: 'Save', primary: true, onClick: () => send('/api/mon/maintenance', { name: name.value, asset_id: asset.value ? Number(asset.value) : null, starts_at: from.value ? new Date(from.value).toISOString() : '', ends_at: to.value ? new Date(to.value).toISOString() : '', reason: why.value }).then(() => { toast('Window saved'); load(); }) }] });
  }

  function windowsPanel(mw) {
    const now = Date.now();
    const rows = mw.windows.map((w) => { const live = Date.parse(w.starts_at) <= now && Date.parse(w.ends_at) > now;
      return h('tr', null, h('td', null, w.name), h('td', null, w.hostname || 'Every asset'), h('td', null, when(w.starts_at)), h('td', null, when(w.ends_at)), h('td', null, live ? h('span', { class: 'badge warn' }, 'Running') : Date.parse(w.ends_at) <= now ? 'Finished' : 'Planned'),
        h('td', null, live && can('configure') ? h('button', { class: 'btn ghost', type: 'button', onClick: () => act(() => send(`/api/mon/maintenance/${w.window_id}/end`, {}), 'Window ended') }, 'End now') : '')); });
    return panel('Maintenance windows', { cls: 'span-12', flush: true }, can('configure') ? h('div', { class: 'btn-row' }, h('button', { class: 'btn', type: 'button', onClick: windowDialog }, icon('add'), 'New window')) : null,
      rows.length ? table(['Name', 'Applies to', 'From', 'Until', 'State', ''], rows) : h('p', { class: 'empty' }, 'No maintenance windows.'));
  }

  function emailPanel(em) {
    const to = inp(em.to.join(', '), { placeholder: 'ops@company.com, lead@company.com', 'aria-label': 'Recipients' }), on = h('input', { type: 'checkbox', checked: em.enabled }), dig = inp(em.digest_minutes, { inputmode: 'numeric', 'aria-label': 'Digest minutes' });
    const save = () => act(() => send('/api/mon/alert-email', { enabled: on.checked, to: to.value.split(',').map((s) => s.trim()).filter(Boolean), digest_minutes: dig.value }), 'E-mail settings saved');
    return panel('Alert e-mail', { cls: 'span-12', hint: em.ready ? 'Ready: alerts that have e-mail switched on will be sent' : 'Set-up needed: no alert e-mail is sent yet' },
      em.ready ? h('p', null, h('span', { class: 'badge ok' }, icon('checkmark--filled'), 'Ready'), ` Test message succeeded ${when(em.verified_at)}.`)
        : h('div', { class: 'mon-banner live', role: 'status' }, icon('information'), h('div', null, h('strong', null, 'Not sending yet. '), em.needs.join(' '))),
      field('Recipients (comma-separated)', to, 'Changing them means sending a new test message.'), field('Warning digest every (minutes)', dig, 'Critical alerts are sent at once; warnings are collected into one message.'),
      h('label', { class: 'opt' }, on, ' Send alert e-mail'), h('div', { class: 'btn-row' }, h('button', { class: 'btn primary', type: 'button', onClick: save }, icon('save'), 'Save'),
        h('button', { class: 'btn', type: 'button', onClick: () => act(() => send('/api/mon/alert-email/test', {}), 'Test message sent') }, icon('send'), 'Send test message')),
      h('p', { class: 'muted small' }, 'Uses the mail server set up under Administration > E-mail. Alerts from demo data are never e-mailed.'));
  }

  load();
  return { destroy() { dead = true; } };
}
