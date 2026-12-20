// Shared bits of the PM work-order screens: status wording, and the small windows (owner answer, verify, send back, link a call, close a finding).
import { get, send } from '../core/api.js';
import { h } from '../core/dom.js';
import { date } from '../core/format.js';
import { toast } from '../ui/toast.js';
import { openModal } from '../ui/modal.js';

const today = () => new Date().toISOString().slice(0, 10);
export const frow = (id, label, el, hint) => h('div', { class: 'frow' }, h('label', { class: 'flabel', for: id }, label), el, hint ? h('div', { class: 'hint' }, hint) : null);
export const SEVERITY = { CRITICAL: ['Critical', 'bad'], MAJOR: ['Major', 'warn'], MINOR: ['Minor', 'mute'] };
export const ACK = { PENDING: ['Waiting for owner', 'info'], ACKNOWLEDGED: ['Owner said OK', 'ok'], DEEMED: ['Accepted - no reply', 'warn'], DISPUTED: ['Owner disagreed', 'bad'], NA: ['No owner step', 'mute'] };

/** [[text, tone], ...] badges for a work-order row. */
export function stateBadges(r) {
  const out = [];
  if (r.state === 'CANCELLED') return [['Cancelled', 'mute']];
  if (r.state === 'CLOSED') out.push(r.legacy ? ['Done earlier (no checklist)', 'mute'] : ['Finished', 'ok']);
  else if (r.state === 'COMPLETED') {
    if (r.verify_required && !r.verified_by) out.push(['Waiting for second check', 'warn']);
    if (r.ack_state === 'PENDING') out.push(['Waiting for owner', 'info']);
  } else if (r.overdue) out.push([r.state === 'IN_PROGRESS' ? 'Late, started' : 'Late', 'bad']);
  else out.push(r.state === 'IN_PROGRESS' ? ['In progress', 'info'] : ['To do', 'mute']);
  if (r.defer_status === 'REQUESTED') out.push(['Wants more time', 'warn']);
  if (r.defer_status === 'APPROVED' && r.state !== 'CLOSED') out.push(['Given more time', 'mute']);
  if (r.ack_state === 'DISPUTED') out.push(['Owner disagreed', 'bad']);
  return out;
}


/** Record the owner's answer (an administrator does it on the owner's behalf until owners can sign in). */
export function ownerDialog({ ids, owner, onDone, dispute = false }) {
  const by = h('input', { id: 'ow-by', type: 'text', maxlength: '80', class: 'no-upper', value: owner || '', placeholder: 'Who confirmed (name, section)' });
  const note = h('textarea', { id: 'ow-note', maxlength: '300', placeholder: dispute ? 'What does the owner say is wrong?' : 'Optional: how it was confirmed (phone, e-mail, in person)' });
  openModal({
    title: dispute ? `The owner disagrees with this PM${ids.length > 1 ? ` (${ids.length} work orders)` : ''}` : `Owner says the PM is OK${ids.length > 1 ? ` (${ids.length} work orders)` : ''}`,
    lead: dispute ? 'The work order goes back to the engineer with a finding.' : 'You are recording the owner\'s confirmation on their behalf. It is logged with your name.',
    body: h('div', null, frow('ow-by', 'Owner / section that answered', by), frow('ow-note', dispute ? 'What is disputed' : 'Note', note)),
    actions: [{ label: 'Cancel' }, { label: dispute ? 'Send back to engineer' : "Record the owner's OK", primary: !dispute, danger: dispute, onClick: async () => {
      const r = await send('/api/pmwo/ack', { ids, action: dispute ? 'DISPUTE' : 'ACK', by: by.value, note: note.value });
      report(r, dispute ? 'sent back' : 'accepted');
      onDone?.(r);
    } }],
  });
}

export function verifyDialog({ ids, approve, onDone }) {
  const note = h('textarea', { id: 'vf-note', maxlength: '300', placeholder: approve ? 'Optional: what you checked' : 'Why is it being sent back?' });
  openModal({
    title: approve ? `Verify ${ids.length} work order${ids.length > 1 ? 's' : ''}` : 'Send back to the engineer',
    lead: approve ? 'Confirm the work was done properly. You cannot verify work you completed yourself.' : 'The work order returns to In progress and must be completed again.',
    body: frow('vf-note', approve ? 'Note' : 'Reason', note),
    actions: [{ label: 'Cancel' }, { label: approve ? 'Verify' : 'Send back', primary: approve, danger: !approve, icon: approve ? 'checkmark' : null, onClick: async () => {
      const r = await send('/api/pmwo/verify', { ids, approve, note: note.value });
      report(r, approve ? 'verified' : 'sent back');
      onDone?.(r);
    } }],
  });
}

/** Finish the PM: "All OK" for one or many assets, or a problem on one asset. For a single asset the list of what to check is shown. */
export async function finishDialog({ ids, asset, problem = false, onDone }) {
  let list = null;
  if (ids.length === 1 && !problem) {
    try { const d = await get('/api/pmwo/detail', { id: ids[0] }); list = h('ul', { class: 'wo-rules', style: { marginBottom: '16px' } }, d.results.map((r) => h('li', null, r.text))); } catch (e) { toast(e.message, 'bad'); return; }
  }
  const what = h('textarea', { id: 'fn-p', maxlength: '500', placeholder: 'For example: fan is noisy, toner low, UPS battery weak' });
  const d = h('input', { id: 'fn-d', type: 'date', value: today(), max: today() });
  const on = asset || `${ids.length} asset${ids.length > 1 ? 's' : ''}`;
  openModal({
    title: problem ? `Problem on ${on}` : `All OK on ${on}`,
    lead: problem ? 'The PM is finished and the problem goes to "Problems to fix" until it is solved.' : ids.length > 1 ? 'Use this only for assets you have checked. The PM is finished for all of them.' : 'You have checked these points and found nothing wrong. The PM is finished.',
    body: h('div', null, list, problem ? frow('fn-p', 'What is wrong?', what) : null, frow('fn-d', 'PM done on', d)),
    actions: [{ label: 'Cancel' }, { label: problem ? 'Save problem' : 'Finish PM', primary: true, icon: 'checkmark', onClick: async () => {
      const r = await send('/api/pmwo/batch', { ids, pm_date: d.value, ...(problem ? { problem: what.value } : {}) });
      if (ids.length === 1 && r.skipped.length) throw new Error(r.skipped[0].reason);      // stay in the window and say why
      report(r, 'done');
      onDone?.(r);
    } }],
  });
}

export function report(r, word) {
  const n = r.done ?? r.completed ?? 0;
  toast(`${n} PM${n === 1 ? '' : 's'} ${word}${r.skipped?.length ? ` - ${r.skipped.length} skipped: ${r.skipped[0].wo_no} (${r.skipped[0].reason})` : ''}`, r.skipped?.length ? 'warn' : undefined);
}

export function linkCallDialog({ finding, onDone }) {
  const sr = h('input', { id: 'fc-sr', type: 'text', maxlength: '40', class: 'no-upper', placeholder: 'SR ID from the CIPL tracker' });
  openModal({
    title: 'Link a call to this problem', lead: 'Raise the call with CIPL first. The portal only links an SR ID that is already in the call tracker.',
    body: frow('fc-sr', 'SR ID', sr),
    actions: [{ label: 'Cancel' }, { label: 'Link call', primary: true, onClick: async () => { await send('/api/pmwo/finding', { id: finding.finding_id, sr_id: sr.value }); toast('Call linked'); onDone?.(); } }],
  });
}

export function closeFindingDialog({ finding, onDone }) {
  const note = h('textarea', { id: 'fc-note', maxlength: '300', placeholder: 'What was done to resolve it?' });
  openModal({
    title: 'Problem solved', body: frow('fc-note', 'What was done', note),
    actions: [{ label: 'Cancel' }, { label: 'Mark as solved', primary: true, onClick: async () => { await send('/api/pmwo/finding', { id: finding.finding_id, close: true, note: note.value }); toast('Problem solved'); onDone?.(); } }],
  });
}

export async function setSeverity(finding, severity, onDone) {
  await send('/api/pmwo/finding', { id: finding.finding_id, severity });
  toast('Severity changed');
  onDone?.();
}

export { today };

/** The four steps of a PM, and which are done / waiting on someone / not reached. [{n, label, who, state: done|now|todo|skip}] */
export function steps(d) {
  const open = d.state === 'OPEN' || d.state === 'IN_PROGRESS';
  const cancelled = d.state === 'CANCELLED';
  const second = d.verify_required;
  const secondDone = !second || !!d.verified_by;
  const ownerDone = ['ACKNOWLEDGED', 'DEEMED', 'NA'].includes(d.ack_state);
  const st = (done, now) => (cancelled ? 'skip' : done ? 'done' : now ? 'now' : 'todo');
  return [
    { n: 1, label: 'Do the checks', who: 'Engineer', state: st(!open && d.state !== 'OPEN', open) },
    { n: 2, label: 'Second check', who: second ? 'Administrator' : 'Not needed', state: second ? st(secondDone, d.state === 'COMPLETED' && !secondDone) : 'skip' },
    { n: 3, label: "Owner's OK", who: d.owner_kind === 'SECTION' ? 'Section' : 'Asset user', state: st(ownerDone, d.state === 'COMPLETED' && !ownerDone) },
    { n: 4, label: 'Finished', who: '', state: st(d.state === 'CLOSED', false) },
  ];
}

/** One plain sentence: what is happening to this work order and who has to do something now. */
export function nextText(d, { admin, mine }) {
  if (d.state === 'CANCELLED') return `Cancelled: ${d.cancel_reason || 'no reason recorded'}.`;
  if (d.state === 'CLOSED') return d.legacy ? 'PM was recorded directly on the asset, so there is no checklist.' : 'This PM is finished.';
  if (d.defer_status === 'REQUESTED') return admin ? 'The engineer asked for more time. Approve or decline it on the right.' : 'More time was asked for. An administrator will decide.';
  if (d.state === 'OPEN' || d.state === 'IN_PROGRESS') {
    if (!d.sign_off) return mine ? 'Check the points below, then press "All OK" or "Problem".' : `Waiting for ${d.engineer_name || 'an engineer'} to do the PM.`;
    const back = d.ack_state === 'DISPUTED' ? 'The owner was not happy with the first visit. ' : '';
    return mine ? `${back}Your turn: mark every line Pass, Fail or N/A, then press "Complete and sign".` : `${back}Waiting for ${d.engineer_name || 'an engineer'} to do the checks.`;
  }
  const waits = [];
  if (d.verify_required && !d.verified_by) waits.push(admin ? 'Your turn: check the work and press "Second check done" (you cannot check your own work)' : 'A second person must check this work');
  if (d.ack_state === 'PENDING') waits.push(admin ? `Ask the owner${d.owner_name ? ` (${d.owner_name})` : ''} if the PM was done, then press "Owner says OK"` : 'The owner will be asked to confirm');
  return `${waits.join('. ')}${d.ack_state === 'PENDING' ? `. If nobody answers by ${date(new Date(d.ack_due).toLocaleDateString('en-CA'))}, the PM counts as accepted.` : '.'}`;
}
