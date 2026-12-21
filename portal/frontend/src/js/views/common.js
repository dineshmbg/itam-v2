import { h, icon } from '../core/dom.js';
import { int } from '../core/format.js';
import { current, href } from '../core/router.js';
import { colorVar } from '../ui/charts.js';

/** Bookkeeping tables: a live-update that touches only these never changes anything a dashboard shows. */
export const NOISE = new Set(['portal_activity', 'portal_session', 'portal_backup', 'notify_log', 'portal_import']);

/** A checkbox the way the portal draws them: the native input stays (keyboard, screen readers), the Carbon glyphs are what people see. */
export const checkOpt = (input, text) => h('label', { class: 'opt' }, input, icon('checkbox', 'glyph off'), icon('checkbox--checked--filled', 'glyph on'), h('span', { class: 'name' }, text));

export function pageHead(title, sub, right) {
  const route = current().path.join('/');
  const help = route.startsWith('help') ? null : h('a', { class: 'btn ghost icon hp-ask', href: href('help', { for: route }), 'aria-label': 'Help for this page', title: 'Help for this page' }, icon('help', 'lg'));
  return h('div', { class: 'page-head' }, h('div', null, h('h1', null, title), sub ? h('div', { class: 'sub', 'data-sub': '' }, sub) : null), h('div', { class: 'page-tools' }, right, help));
}

export function panel(title, { hint, cls = '', flush = false } = {}, ...body) {
  return h('section', { class: 'panel ' + cls }, h('div', { class: 'panel-h' }, h('h2', null, title), hint ? h('span', { class: 'hint' }, hint) : null), h('div', { class: 'panel-b' + (flush ? ' flush' : '') }, body));
}

/** Flat KPI strip. items: {id, label, value, sub, tone, href, ico} */
export function kpiStrip(items) {
  const el = h('div', { class: 'kpis', role: 'group', 'aria-label': 'Key figures' });
  items.forEach((k) => el.append(kpiCell(k)));
  return el;
}
// Whole-number figures count up to their value (first paint) or from the old value (live refresh); anything else (percentages, text) is set as is.
const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
function countTo(el, from, to, text) {
  if (reduced() || !Number.isFinite(to) || from === to) { el.textContent = text; return; }
  cancelAnimationFrame(el._raf);
  const t0 = performance.now(), dur = Math.min(600, 250 + Math.abs(to - from));
  const step = (t) => {
    const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 4);
    el.textContent = p < 1 ? int(Math.round(from + (to - from) * e)) : text;
    if (p < 1) el._raf = requestAnimationFrame(step);
  };
  el._raf = requestAnimationFrame(step);
}
const asInt = (v) => (/^\d[\d,]*$/.test(String(v)) ? Number(String(v).replace(/,/g, '')) : NaN);

export function kpiCell(k) {
  const tag = k.href ? 'a' : 'div';
  const c = h(tag, { class: 'kpi', 'data-id': k.id, 'data-tone': k.tone || null, href: k.href || null },
    h('span', { class: 'kpi-l' }, k.ico ? icon(k.ico) : null, k.label), h('span', { class: 'kpi-v' }, k.value), h('span', { class: 'kpi-s' }, k.sub || ''));
  c.dataset.raw = String(k.value);
  const n = asInt(k.value);
  if (Number.isFinite(n)) { const v = c.querySelector('.kpi-v'); v.textContent = int(0); countTo(v, 0, n, String(k.value)); }
  return c;
}
/** Update KPI cells in place and flash the ones whose value changed (live refresh). */
export function kpiUpdate(strip, items) {
  items.forEach((k) => {
    const c = strip.querySelector(`[data-id="${k.id}"]`);
    if (!c) return;
    const changed = c.dataset.raw !== String(k.value);
    const v = c.querySelector('.kpi-v'), from = asInt(c.dataset.raw), to = asInt(k.value);
    if (changed && Number.isFinite(from) && Number.isFinite(to)) countTo(v, from, to, String(k.value)); else v.textContent = k.value;
    c.querySelector('.kpi-s').textContent = k.sub || '';
    c.dataset.raw = String(k.value);
    if (k.tone) c.dataset.tone = k.tone; else delete c.dataset.tone;
    if (changed) { c.classList.remove('changed'); void c.offsetWidth; c.classList.add('changed'); }
  });
}

export function legend(items, hrefFn) {
  return h('div', { class: 'legend' }, items.map((it, i) => {
    const inner = [h('i', { class: 'sw', style: { background: it.color || colorVar(i) } }), it.label, it.n != null ? h('b', null, int(it.n)) : null];
    return hrefFn ? h('a', { href: hrefFn(it, i) }, inner) : h('span', null, inner);
  }));
}

/** Compact horizontal bars (accessible list, each row can be a link). rows: {label, n, href?} */
export function barRows(rows, { max, tone } = {}) {
  const m = max || Math.max(1, ...rows.map((r) => r.n));
  return h('div', { class: 'bars' }, rows.map((r) => {
    const tag = r.href ? 'a' : 'div';
    return h(tag, { class: 'bar-row', href: r.href || null }, h('span', { class: 'bar-l', title: r.label }, r.label),
      h('span', { class: 'bar-t' }, h('i', { style: { width: (100 * r.n / m) + '%', background: r.color || (tone ? `var(--c-${tone})` : null) } })), h('span', { class: 'bar-n' }, int(r.n)));
  }));
}

export const regHref = (ds, params) => href('registers/' + ds, params);

export function errorBlock(e, retry) {
  return h('div', { class: 'err', role: 'alert' }, icon('error--filled', 'lg'), h('div', null, h('strong', null, 'Could not load this view. '), e.message || 'Unknown error', ' ',
    retry ? h('button', { class: 'link-btn', type: 'button', onClick: retry }, 'Try again') : null));
}

export const canvas = (label, cls = '') => h('div', { class: 'chart-box ' + cls }, h('canvas', { role: 'img', 'aria-label': label }));

export const loading = () => h('div', { class: 'loading-line', role: 'status' }, 'Loading…');

export function updatedNote() { return h('span', { class: 'updated', 'data-updated': '' }, ''); }

/** A "More" menu for a page toolbar: each item runs the given button's own action, so moving a button into the menu changes nothing it does.
 *  Keyboard: Enter/Space opens, Esc closes and returns focus, arrows move between items. */
export function moreMenu(buttons, label = 'More') {
  const btn = h('button', { class: 'btn', type: 'button', 'aria-haspopup': 'menu', 'aria-expanded': 'false' }, icon('overflow-menu--horizontal'), label, icon('chevron--down', 'sm'));
  const menu = h('div', { class: 'menu', role: 'menu', hidden: true });
  const wrap = h('div', { class: 'usr-wrap more-wrap' }, btn, menu);
  const close = () => { menu.hidden = true; btn.setAttribute('aria-expanded', 'false'); };
  buttons.forEach((b) => menu.append(h('button', { role: 'menuitem', type: 'button', title: b.title || null, onClick: () => { close(); b.click(); } },
    ...[...b.childNodes].map((n) => n.cloneNode(true)))));
  btn.addEventListener('click', (e) => { e.stopPropagation(); menu.hidden = !menu.hidden; btn.setAttribute('aria-expanded', String(!menu.hidden)); if (!menu.hidden) menu.querySelector('button')?.focus(); });
  document.addEventListener('click', (e) => { if (!menu.hidden && !wrap.contains(e.target)) close(); });
  menu.addEventListener('keydown', (e) => {
    const items = [...menu.querySelectorAll('[role="menuitem"]')], i = items.indexOf(document.activeElement);
    if (e.key === 'Escape') { close(); btn.focus(); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); items[(i + 1) % items.length].focus(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
  });
  return wrap;
}
