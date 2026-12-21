import { h, icon, clear } from '../core/dom.js';
import { clock } from '../core/format.js';
import { getTheme, setTheme } from '../core/theme.js';
import * as live from '../core/live.js';
import * as session from '../core/session.js';
import { createSearch } from './search.js';
import { accountDialog } from '../views/login.js';
import { SHOW_MONITORING } from '../core/features.js';
import { helpWord } from '../help/lang.js';

// One entry per menu on the menu bar. [path, label, icon, adminOnly, mod, line] - line: true = a hairline above this item. adminOnly: true = admins (and Users with extended access); 'strict' = real administrators only; 'lead' = admins, plus a Team Leader/SI User; 'lead_strict' = real administrators, plus a Team Leader/SI User;
// 'parts' = admins, plus a User individually granted
// Calls/Inward/Outward/OEM RMA access (session.hasCallPartsAccess()) - see Manage user -> Module access.
// mod: which --mod-* accent tints this item's icon (see tokens.css) - purely decorative wayfinding, never the only signal for anything.
const ALL_NAV = [
  ['Dashboard', [
    ['dashboard/assets', 'Assets', 'devices', false, 'assets'], ['dashboard/calls', 'Call tracker', 'phone', false, 'calls'], ['dashboard/engineers', 'Engineers', 'user--multiple', true, 'eng'], ['pm', 'PM dashboard', 'analytics', false, 'pm'], ['dashboard/monitoring', 'Monitoring', 'chart--line', 'strict', 'adm'],
  ]],
  ['Registers', [
    ['registers/assets', 'Assets', 'data-table', false, 'assets'], ['registers/calls', 'Calls', 'catalog', 'parts', 'calls'], ['registers/inward', 'Inward', 'package', 'parts', 'spr'],
    ['registers/outward', 'Outward', 'box', 'parts', 'spr'], ['registers/rma', 'OEM RMA', 'tools', 'parts', 'spr'],
    ['registers/engineers', 'Engineers', 'user--avatar', false, 'eng', true],
  ]],
  ['Maintenance', [['maint', 'Repair register', 'tools', 'maint', 'spr'], ['maint/new', 'Receive asset', 'add', 'maint_desk', 'spr'], ['maint/reports', 'Repair reports', 'report', 'maint_desk', 'spr'], ['maint/lists', 'Repair lists', 'catalog', true, 'spr']]],
  ['PM', [['pm/work', 'PM to do', 'checkmark--outline', false, 'pm'], ['pm/findings', 'Problems to fix', 'warning', false, 'pm'], ['pm/history', 'Past quarters', 'time', false, 'pm'], ['pm/cycles', 'Close quarter', 'calendar', 'lead', 'pm']]],
  ['Reports', [['reports', 'Report builder', 'report', false, 'rep'], ['reports/inventory', 'My inventory report', 'compare', false, 'rep'], ['reports/amc', 'AMC removals', 'close', false, 'rep']]],
  ['Monitoring', [['admin/monitoring', 'Monitoring setup', 'settings', 'strict', 'adm'], ['admin/monitoring-alerts', 'Alerts', 'warning', 'strict', 'adm'], ['admin/monitoring-inventory', 'Inventory', 'data--base', 'strict', 'adm'], ['admin/monitoring-scan', 'Network scanner', 'search', 'strict', 'adm'], ['admin/monitoring-topology', 'Network map', 'network--3', 'strict', 'adm'], ['admin/monitoring-reports', 'Reports', 'report', 'strict', 'adm'], ['admin/monitoring-retention', 'Data retention', 'archive', 'strict', 'adm']]],
  ['Data tools', [['admin/import', 'Data import', 'upload', 'strict', 'data'], ['admin/match', 'Inventory match', 'compare', 'lead_strict', 'data'], ['admin/amc', 'Remove from AMC', 'close', 'lead_strict', 'data'], ['admin/amc-requests', 'AMC removal requests', 'catalog', 'lead_strict', 'data'], ['admin/backup', 'Backup and restore', 'data--base', 'strict', 'data'], ['admin/update', 'Software update', 'restart', 'strict', 'data']]],
  ['Administration', [['admin/users', 'Users and security', 'user--multiple', 'lead_strict', 'adm'], ['admin/email', 'E-mail and alerts', 'email', 'strict', 'adm'], ['admin/activity', 'Activity log', 'time', 'lead_strict', 'adm'],
    ['integrity', 'Data integrity', 'security', 'strict', 'adm', true], ['audit', 'Change log', 'catalog', 'strict', 'adm']]],
  ['Help', [['help', 'Help', 'help', false, 'help']]],      // always the last menu; its words follow the help language (help/lang.js)
];
const NAV = ALL_NAV.map(([g, items]) => [g, items.filter((it) => SHOW_MONITORING || !it[0].includes('monitoring'))]).filter(([, items]) => items.length);

const hw = () => h('span', { 'data-help-word': '', lang: 'en' }, helpWord());
const THEMES = [['light', 'Light', 'light'], ['dark', 'Dark', 'asleep'], ['auto', 'Automatic (follows system)', 'screen']];

export function buildShell(app) {
  const shell = app;
  const oldHdr = shell.querySelector('.hdr');
  const nav = shell.querySelector('.nav');

  // Narrow screens only (hidden by field.css otherwise): the same menus as a list from the side.
  const menuBtn = h('button', { class: 'btn ghost icon nav-btn', type: 'button', 'aria-label': 'Menu', 'aria-expanded': 'false' }, icon('menu', 'lg'));
  const setSide = (on) => { shell.classList.toggle('nav-open', on); menuBtn.setAttribute('aria-expanded', String(on)); };
  menuBtn.addEventListener('click', () => setSide(!shell.classList.contains('nav-open')));

  const search = createSearch();

  const liveDot = h('span', { class: 'live', role: 'status', 'data-state': live.getState() === 'on' ? 'on' : 'connecting' }, h('span', { class: 'dot' }), h('span', { class: 'lt' }, 'Connecting…'));
  const setLive = () => {
    const s = live.getState();
    liveDot.dataset.state = s;
    liveDot.querySelector('.lt').textContent = s === 'on' ? (live.getLast() ? `Live · updated ${clock(live.getLast())}` : 'Live') : s === 'off' ? 'Offline' : 'Reconnecting…';
  };
  live.onState(setLive);
  live.onChange(() => { setLive(); liveDot.classList.add('flash'); setTimeout(() => liveDot.classList.remove('flash'), 900); });
  setLive();

  const seg = h('div', { class: 'seg', role: 'radiogroup', 'aria-label': 'Colour theme' },
    THEMES.map(([v, label, ic]) => h('button', { type: 'button', role: 'radio', 'aria-checked': String(getTheme() === v), 'aria-label': label, title: label, 'data-theme-v': v }, icon(ic))));
  seg.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-theme-v]');
    if (!b) return;
    setTheme(b.dataset.themeV);
    seg.querySelectorAll('button').forEach((x) => x.setAttribute('aria-checked', String(x === b)));
  });
  seg.addEventListener('keydown', (e) => {
    const bs = [...seg.querySelectorAll('button')];
    const i = bs.indexOf(document.activeElement);
    if (i < 0 || !['ArrowRight', 'ArrowLeft'].includes(e.key)) return;
    e.preventDefault();
    const n = bs[(i + (e.key === 'ArrowRight' ? 1 : bs.length - 1)) % bs.length];
    n.focus(); n.click();
  });

  const helpBtn = h('button', { class: 'btn ghost icon', type: 'button', 'aria-label': 'Keyboard shortcuts', title: 'Keyboard shortcuts' }, icon('keyboard', 'lg'));
  helpBtn.addEventListener('click', showHelp);

  // signed-in user menu
  const me = session.user();
  const userBtn = h('button', { class: 'btn ghost usr', type: 'button', 'aria-haspopup': 'menu', 'aria-expanded': 'false', title: 'Account' }, icon('user--avatar', 'lg'),
    h('span', { class: 'usr-t' }, h('span', { class: 'usr-n' }, me?.display_name || ''), h('span', { class: 'usr-r' }, (me?.role === 'ADMIN' ? 'Administrator' : me?.extended_access ? 'User · Extended access' : 'User') + (me?.read_only ? ' · Read-only' : ''))));
  const menu = h('div', { class: 'menu', role: 'menu', hidden: true },
    h('button', { role: 'menuitem', type: 'button', onClick: () => { closeMenu(); accountDialog(); } }, icon('user'), 'My account'),
    h('button', { role: 'menuitem', type: 'button', onClick: () => { closeMenu(); session.signOut(); } }, icon('logout'), 'Sign out'));
  const closeMenu = () => { menu.hidden = true; userBtn.setAttribute('aria-expanded', 'false'); };
  userBtn.addEventListener('click', (e) => { e.stopPropagation(); menu.hidden = !menu.hidden; userBtn.setAttribute('aria-expanded', String(!menu.hidden)); if (!menu.hidden) menu.querySelector('button').focus(); });
  document.addEventListener('click', (e) => { if (!menu.hidden && !menu.contains(e.target)) closeMenu(); });
  menu.addEventListener('keydown', (e) => { if (e.key === 'Escape') { closeMenu(); userBtn.focus(); } });

  const hdr = h('header', { class: 'hdr', role: 'banner' },
    menuBtn,
    h('a', { class: 'brand', href: '#/dashboard/calls', 'aria-label': 'ITAM Portal home' }, h('span', { class: 'brand-mark' }),
      h('span', { class: 'brand-text' }, h('span', { class: 'brand-line' }, h('strong', null, 'ITAM'), h('span', { class: 'brand-sub' }, 'Portal')))),
    search.el, h('span', { class: 'hdr-spacer' }),
    h('div', { class: 'hdr-tools' }, liveDot, seg, helpBtn, h('div', { class: 'usr-wrap' }, userBtn, menu)));
  oldHdr.replaceWith(hdr);

  clear(nav);
  NAV.forEach(([title, items]) => {
    const shown = items.filter(([, , , adminOnly]) => !adminOnly || (adminOnly === 'strict' || adminOnly === 'lead_strict' ? session.isFullAdmin() : session.isAdmin()) || (adminOnly.startsWith?.('lead') && session.hasLeadTools()) || (adminOnly === 'parts' && session.hasCallPartsAccess()) || (adminOnly === 'maint' && session.maintAccess() !== 'NONE') || (adminOnly === 'maint_desk' && session.maintAccess() === 'HELPDESK'));
    if (!shown.length) return;
    const id = 'nav-' + title.toLowerCase().replace(/\s+/g, '-');
    // the h2 heads the group in the narrow side list, the button opens it on the menu bar; field.css shows one of the two
    nav.append(h('div', { class: 'nav-group' }, h('h2', null, title === 'Help' ? hw() : title),
      h('button', { class: 'nav-top', type: 'button', 'aria-expanded': 'false', 'aria-controls': id }, title === 'Help' ? hw() : title, icon('chevron--down', 'sm')),
      h('div', { class: 'nav-items', id }, shown.map(([path, label, ic, , mod, line]) =>
      h('a', { class: 'nav-item' + (line ? ' nav-line' : ''), href: '#/' + path, 'data-path': path, title: label, style: mod ? { '--mod-c': `var(--mod-${mod})` } : null }, h('span', { class: 'ico-wrap' }, icon(ic, 'lg')), path === 'help' ? hw() : h('span', null, label))))));
  });
  nav.append(h('div', { class: 'nav-foot' }, h('div', null, 'Live view of the IT asset inventory.')));

  if (!shell.querySelector('.app-foot')) {
    shell.append(h('footer', { class: 'app-foot', role: 'contentinfo' },
      h('span', { class: 'af-l' }, h('span', { class: 'af-dot' }), 'ITAM Portal', h('span', { class: 'af-sep' }, '·'), 'IT asset management · Ankleshwar Asset'),
      h('span', { class: 'af-r' }, 'Authorised users only · activity is recorded')));
    // Dashboard tiles and panels glow where the pointer is (CSS reads --mx / --my).
    shell.addEventListener('pointermove', (e) => {
      const t = e.target.closest?.('.kpi, .panel');
      if (!t) return;
      const r = t.getBoundingClientRect();
      t.style.setProperty('--mx', `${e.clientX - r.left}px`); t.style.setProperty('--my', `${e.clientY - r.top}px`);
    }, { passive: true });
  }

  const closeBar = wireMenuBar(nav);
  nav.addEventListener('click', (e) => { if (e.target.closest('a.nav-item')) { closeBar(); setSide(false); } });
  return {
    setActive(path) {
      if (path.startsWith('pm/wo/') || path === 'pm/checklists') path = 'pm/work';      // PM pages without their own menu item keep the to do list highlighted
      const items = [...nav.querySelectorAll('a.nav-item')];
      const hit = items.filter((a) => path === a.dataset.path || path.startsWith(a.dataset.path + '/')).sort((x, y) => y.dataset.path.length - x.dataset.path.length)[0];
      items.forEach((a) => { if (a === hit) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
      nav.querySelectorAll('.nav-group').forEach((g) => g.classList.toggle('current', !!hit && g.contains(hit)));
    },
  };
}

// Menu bar behaviour: click opens a menu, and while one is open the pointer moves between menus; arrow keys, Home/End and Esc work too.
function wireMenuBar(nav) {
  const groups = [...nav.querySelectorAll('.nav-group')];
  const top = (g) => g.querySelector('.nav-top');
  const set = (g) => groups.forEach((x) => { x.classList.toggle('open', x === g); top(x).setAttribute('aria-expanded', String(x === g)); });
  const open = (g) => {
    set(g);
    const box = g.querySelector('.nav-items');
    box.classList.remove('flip');
    box.classList.toggle('flip', box.getBoundingClientRect().right > innerWidth - 8);      // keep the last menus on the screen
  };
  const close = () => set(null);
  groups.forEach((g) => {
    top(g).addEventListener('click', () => (g.classList.contains('open') ? close() : open(g)));
    g.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse' && groups.some((x) => x !== g && x.classList.contains('open'))) open(g); });
  });
  nav.addEventListener('keydown', (e) => {
    const g = e.target.closest('.nav-group');
    if (!g || !top(g).offsetParent) return;                  // the narrow side list is plain links
    const links = [...g.querySelectorAll('a.nav-item')], i = links.indexOf(document.activeElement), isOpen = g.classList.contains('open');
    const n = { ArrowDown: i + 1, ArrowUp: i < 0 ? links.length - 1 : i - 1, Home: 0, End: links.length - 1 }[e.key];
    if (e.key === 'Escape') { if (!isOpen) return; close(); top(g).focus(); }
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      const to = groups[(groups.indexOf(g) + (e.key === 'ArrowRight' ? 1 : groups.length - 1)) % groups.length];
      if (isOpen) open(to);
      top(to).focus();
    } else if (n !== undefined && (isOpen || e.key.startsWith('Arrow'))) { if (!isOpen) open(g); links[(n + links.length) % links.length].focus(); }
    else return;
    e.preventDefault(); e.stopPropagation();
  });
  nav.addEventListener('focusout', (e) => { if (e.relatedTarget && !nav.contains(e.relatedTarget)) close(); });
  document.addEventListener('click', (e) => { if (!nav.contains(e.target)) close(); });
  return close;
}

// Footer signature: fades in, centred in the middle of the footer, in a random chart colour, holds for 10 seconds, fades out -
// then nothing until the next pass roughly 10 minutes later. Purely decorative - nothing else in the portal reads or depends
// on this element.
const SIG_INTERVAL_MS = 10 * 60 * 1000;
const SIG_SHOW_MS = 10_000;
function scheduleSignatureSweep(el) {
  function sweep() {
    if (!el.isConnected) return;                                    // the shell is torn down on sign-out
    el.style.color = `var(--chart-${1 + Math.floor(Math.random() * 10)})`;
    el.classList.add('run');
    setTimeout(() => { el.classList.remove('run'); setTimeout(sweep, SIG_INTERVAL_MS); }, SIG_SHOW_MS);
  }
  setTimeout(sweep, 10_000);                                         // first pass soon after sign-in, then every 10 minutes
}

function showHelp() {
  import('./drawer.js').then(({ openDrawer }) => {
    const d = openDrawer({ title: 'Keyboard shortcuts', subtitle: 'Everything is reachable without a mouse.' });
    const rows = [['/  or  Ctrl + K', 'Search everything'], ['↑ ↓', 'Move through search results or table rows'], ['Enter', 'Open the selected result / row'],
      ['Esc', 'Close search, details or a floating window'], ['Tab', 'Move between filters, table and controls'], ['Space', 'Toggle a focused filter option']];
    d.body.append(h('div', { class: 'dsec' }, h('div', { class: 'help-grid' }, rows.flatMap(([k, t]) => [h('kbd', null, k), h('span', null, t)]))));
  });
}
