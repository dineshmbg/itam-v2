// Help: #/help (contents and search) and #/help/<topic-id>. #/help?for=<page> opens the topic of that page (the ? button beside every page title).
// The text lives in content/*.txt; parse.js explains the format. RULE: a changed page, button, column, report or message is not finished until its
// topic is changed in all three languages, UPDATED below is set, and `node tools/help-check.mjs` passes.
import { $, clear, debounce, h, hilite, icon } from '../core/dom.js';
import { current, go, href, patchParam } from '../core/router.js';
import { CODES, getLang, setLang } from './lang.js';
import { LANGS, parse } from './parse.js';
import c1 from './content/01-start.txt';
import c2 from './content/02-registers.txt';
import c3 from './content/03-dashboards.txt';
import c4 from './content/04-maintenance.txt';
import c5 from './content/05-pm.txt';
import c6 from './content/06-reports.txt';
import c7 from './content/07-data.txt';
import c8 from './content/08-admin.txt';
import c9 from './content/09-reference.txt';

const VERSION = '1.0', UPDATED = '20-12-2026';
const SHOTS = new Set(__HELP_SHOTS__);                                    // names of the pictures that exist (build.mjs)
export const { topics } = parse({ c1, c2, c3, c4, c5, c6, c7, c8, c9 });
const byId = new Map(topics.map((t) => [t.id, t]));
const START = ['sign-in', 'screen', 'workflow', 'roles', 'statuses'];
const NAMES = { en: 'English', hi: 'हिन्दी', gu: 'ગુજરાતી' };
// the order of the menu bar
const SECTIONS = { start: ['First steps', 'पहले कदम', 'પહેલાં પગલાં'], dashboards: ['Dashboards', 'Dashboards (डैशबोर्ड)', 'Dashboards (ડૅશબોર્ડ)'], registers: ['Registers', 'Registers (रजिस्टर)', 'Registers (રજિસ્ટર)'],
  maintenance: ['Maintenance', 'Maintenance (मरम्मत)', 'Maintenance (રિપેર)'], pm: ['PM', 'PM (प्रिवेंटिव मेंटेनेंस)', 'PM (પ્રિવેન્ટિવ મેન્ટેનન્સ)'], reports: ['Reports', 'Reports (रिपोर्ट)', 'Reports (રિપોર્ટ)'],
  data: ['Data tools', 'Data tools (डेटा के टूल)', 'Data tools (ડેટાનાં સાધન)'], admin: ['Administration', 'Administration (प्रशासन)', 'Administration (વહીવટ)'], reference: ['Words, rules and messages', 'शब्द, नियम और संदेश', 'શબ્દો, નિયમો અને સંદેશ'] };
const UI = {
  title: ['Help', 'सहायता', 'મદદ'], sub: ['Every page of the portal in plain words, with examples.', 'पोर्टल का हर पेज आसान शब्दों में, उदाहरण के साथ।', 'પોર્ટલનું દરેક પેજ સરળ શબ્દોમાં, ઉદાહરણ સાથે.'],
  lang: ['Help language', 'सहायता की भाषा', 'મદદની ભાષા'], search: ['Search the help', 'सहायता में खोजें', 'મદદમાં શોધો'], print: ['Print', 'प्रिंट करें', 'પ્રિન્ટ કરો'],
  contents: ['All topics', 'सभी विषय', 'બધા વિષય'], startHere: ['Start here', 'यहाँ से शुरू करें', 'અહીંથી શરૂ કરો'], version: ['Help version', 'सहायता संस्करण', 'મદદ આવૃત્તિ'], updated: ['last updated', 'पिछला अपडेट', 'છેલ્લો સુધારો'],
  found: ['topics found', 'विषय मिले', 'વિષય મળ્યા'], none: ['Nothing found. Try one short word.', 'कुछ नहीं मिला। एक छोटा शब्द लिखें।', 'કંઈ મળ્યું નહીં. એક નાનો શબ્દ લખો.'], missing: ['This help topic does not exist.', 'यह विषय मौजूद नहीं है।', 'આ વિષય નથી.'],
  open: ['Open this page', 'यह पेज खोलें', 'આ પેજ ખોલો'], what: ['What it is and when to use it', 'यह क्या है और कब उपयोग करें', 'આ શું છે અને ક્યારે વાપરવું'], who: ['Who can use it', 'कौन उपयोग कर सकता है', 'કોણ વાપરી શકે'],
  where: ['Where to find it', 'कहाँ मिलेगा', 'ક્યાં મળશે'], flow: ['The path of the work', 'काम का रास्ता', 'કામનો રસ્તો'], steps: ['How to use it', 'कैसे उपयोग करें', 'કેવી રીતે વાપરવું'],
  opts: ['Every button, filter and field', 'हर बटन, फ़िल्टर और बॉक्स', 'દરેક બટન, ફિલ્ટર અને બૉક્સ'], reads: ['How to read it', 'इसे कैसे पढ़ें', 'આ કેવી રીતે વાંચવું'],
  opt: ['Option', 'विकल्प', 'વિકલ્પ'], does: ['What it does', 'क्या करता है', 'શું કરે છે'], when: ['When to use it', 'कब उपयोग करें', 'ક્યારે વાપરવું'], changes: ['What changes', 'क्या बदलता है', 'શું બદલાય છે'], caution: ['Caution', 'सावधानी', 'સાવચેતી'],
  item: ['Column, figure or state', 'कॉलम, आँकड़ा या स्थिति', 'કૉલમ, આંકડો કે સ્થિતિ'], means: ['What it means', 'अर्थ', 'અર્થ'],
  demo: ['Try an example', 'एक उदाहरण', 'એક ઉદાહરણ'], sample: ['Demo / Sample data — not live data', 'डेमो / नमूना डेटा — असली डेटा नहीं', 'ડેમો / નમૂનાનો ડેટા — સાચો ડેટા નથી'], see: ['You see:', 'आप देखेंगे:', 'તમને દેખાશે:'],
  check: ['Check: you should now see', 'जाँचें: अब आपको यह दिखना चाहिए:', 'તપાસો: હવે તમને આ દેખાવું જોઈએ:'], pending: ['Screenshot pending — capture spec', 'स्क्रीनशॉट बाकी — चित्र का विवरण', 'સ્ક્રીનશૉટ બાકી — ચિત્રની વિગત'],
  errs: ['Common mistakes and messages', 'आम गलतियाँ और संदेश', 'સામાન્ય ભૂલો અને સંદેશ'], symptom: ['What you see', 'क्या दिखता है', 'શું દેખાય છે'], cause: ['Cause', 'कारण', 'કારણ'], fix: ['What to do', 'क्या करें', 'શું કરવું'],
  faq: ['Questions', 'सवाल', 'પ્રશ્નો'], rel: ['Related topics', 'जुड़े विषय', 'સંબંધિત વિષય'], meaning: ['Meaning', 'अर्थ', 'અર્થ'], notes: ['Translation notes: please check these words', 'अनुवाद नोट: कृपया ये शब्द जाँचें', 'અનુવાદ નોંધ: કૃપા કરી આ શબ્દો તપાસો'], topic: ['Topic', 'विषय', 'વિષય'],
};
const TONE = { ok: 'checkmark--filled', warn: 'warning--alt--filled', bad: 'error--filled', info: 'information--filled', mute: 'circle-dash' };

let L = 0;                                                                // index of the current language in every [en, hi, gu]
const T = (k) => UI[k][L];
const plain = (s) => s.replace(/[*`]/g, '');
/** *Label on the screen* -> bold, `value` -> code */
const rich = (s) => s.split(/(\*[^*]+\*|`[^`]+`)/).map((p) => (/^\*.+\*$/.test(p) ? h('strong', { class: 'hp-ui' }, p.slice(1, -1)) : /^`.+`$/.test(p) ? h('code', null, p.slice(1, -1)) : p));
const label = (s) => s.split(' + ').map((x, i) => [i ? ' · ' : null, x]);
const link = (t) => h('a', { href: href('help/' + t.id) }, t.title[L]);
/** A table that turns into labelled blocks on a phone. rows: [heading cell, ...cells] */
const table = (heads, rows, cls = '') => h('div', { class: 'hp-scroll' }, h('table', { class: 'tbl hp-tbl ' + cls }, h('thead', null, h('tr', null, heads.map((x) => h('th', { scope: 'col' }, x)))),
  h('tbody', null, rows.map(([first, ...rest]) => h('tr', null, h('th', { scope: 'row' }, first), rest.map((c, i) => h('td', { 'data-h': heads[i + 1] }, c)))))));
const sec = (title, ...body) => h('section', { class: 'hp-sec' }, h('h2', null, title), body);
const errTable = (rows, withTopic) => table([T('symptom'), T('cause'), T('fix'), ...(withTopic ? [T('topic')] : [])],
  rows.map(([r, t]) => [rich(r.cells[0][L].replaceAll('{}', '…')), rich(r.cells[1][L]), rich(r.cells[2][L]), ...(withTopic ? [link(t)] : [])]), 'hp-errs');

function shot(t) {
  const alt = t.shot.alt[L];
  return SHOTS.has(t.shot.id)
    ? h('figure', { class: 'hp-shot' }, h('img', { src: `/static/assets/help/${t.shot.id}.png`, alt: plain(alt), loading: 'lazy' }), h('figcaption', null, rich(alt)))
    : h('figure', { class: 'hp-shot hp-pending' }, h('figcaption', null, icon('camera'), h('strong', null, T('pending')), ': ', h('code', null, '#/' + t.route), ' — ', rich(alt)));
}

function article(t) {
  const rows = (list, f) => list.map(f);
  return h('article', { class: 'hp-art' },
    h('p', { class: 'hp-crumb' }, h('a', { href: href('help') }, T('title')), ' / ', SECTIONS[t.section][L]),
    h('div', { class: 'hp-title' }, h('h1', null, t.title[L]),
      h('div', { class: 'hp-acts' }, t.route.startsWith('help/') || t.route === 'pm/wo' || t.route === 'maint/job' ? null : h('a', { class: 'btn', href: href(t.route) }, icon('launch'), T('open')), h('button', { class: 'btn', type: 'button', onClick: () => window.print() }, icon('document'), T('print')))),
    h('dl', { class: 'hp-facts' }, ['what', 'who', 'where'].map((k) => h('div', null, h('dt', null, T(k)), h('dd', null, rich(t[k][L]))))),
    t.flow ? sec(T('flow'), h('ol', { class: 'hp-flow' }, t.flow.map((x) => h('li', null, h('span', null, rich(x[L])))))) : null,
    t.shot ? shot(t) : null,
    t.step.length ? sec(T('steps'), h('ol', { class: 'hp-steps' }, rows(t.step, (x) => h('li', null, rich(x[L]))))) : null,
    t.text.map((x) => sec(x.cells[0][L], h('p', null, rich(x.cells[1][L])))),
    t.opt.length ? sec(T('opts'), table(['opt', 'does', 'when', 'changes', 'caution'].map(T), rows(t.opt, (r) => [label(r.name[L]), ...r.cells.map((c) => rich(c[L]))]))) : null,
    t.read.length ? sec(T('reads'), table(['item', 'means'].map(T), rows(t.read, (r) => [r.tone ? h('span', { class: 'badge ' + r.tone }, icon(TONE[r.tone]), label(r.name[L])) : label(r.name[L]), rich(r.text[L])]), 'hp-two')) : null,
    t.do.length ? sec(T('demo'), h('div', { class: 'hp-demo' }, h('p', { class: 'hp-sample' }, icon('information--filled'), T('sample')), h('p', { class: 'hp-want' }, rich(t.want[L])),
      h('ol', { class: 'hp-steps' }, rows(t.do, (r) => h('li', null, rich(r.cells[0][L]), h('span', { class: 'hp-see' }, h('b', null, T('see')), ' ', rich(r.cells[1][L]))))),
      h('p', { class: 'hp-check' }, icon('checkmark--filled'), h('span', null, h('b', null, T('check')), ' ', rich(t.check[L]))))) : null,
    t.err.length ? sec(T('errs'), errTable(t.err.map((r) => [r, t]))) : null,
    t.id === 'errors' ? Object.keys(SECTIONS).map((s) => [s, topics.filter((x) => x.section === s).flatMap((x) => x.err.map((r) => [r, x]))]).filter(([, e]) => e.length).map(([s, e]) => sec(SECTIONS[s][L], errTable(e, true))) : null,
    t.gloss.length ? sec(t.title[L], table([...LANGS.map((x) => NAMES[x]), T('meaning')], rows(t.gloss, (r) => [r.cells[0][0], h('span', { lang: 'hi-IN' }, r.cells[0][1]), h('span', { lang: 'gu-IN' }, r.cells[0][2]), rich(r.cells[1][L])]))) : null,
    t.note.length ? sec(T('notes'), h('ul', { class: 'hp-list' }, rows(t.note, (x) => h('li', null, x[L])))) : null,
    t.faq.length ? sec(T('faq'), h('dl', { class: 'hp-faq' }, rows(t.faq, (r) => [h('dt', null, rich(r.cells[0][L])), h('dd', null, rich(r.cells[1][L]))]))) : null,
    sec(T('rel'), h('ul', { class: 'hp-rel' }, t.rel.map((id) => h('li', null, link(byId.get(id)))))));
}

const toc = (here) => Object.keys(SECTIONS).map((s) => [s, topics.filter((t) => t.section === s)]).map(([s, list]) =>
  h('section', { class: 'hp-tocsec' }, h('h2', null, SECTIONS[s][L]), h('ul', null, list.map((t) => h('li', null, h('a', { href: href('help/' + t.id), 'aria-current': t.id === here ? 'page' : null }, t.title[L]))))));

const home = () => h('div', { class: 'hp-home' },
  h('section', { class: 'hp-start' }, h('h2', null, T('startHere')), h('ol', null, START.map((id) => h('li', null, link(byId.get(id)), h('span', null, plain(byId.get(id).what[L])))))),
  h('nav', { class: 'hp-toc', 'aria-label': T('contents') }, toc()));

// search: every word must occur in the title or the text of the topic, in the language on the screen
const index = {};
const textOf = (v) => (Array.isArray(v) ? (v.length === 3 && v.every((x) => typeof x === 'string') ? v[L] : v.map(textOf).join(' ¶ ')) : v && typeof v === 'object' ? Object.entries(v).filter(([k]) => ['name', 'text', 'cells', 'alt'].includes(k)).map(([, x]) => textOf(x)).join(' ¶ ') : '');
const bodyOf = (t) => ((index[LANGS[L]] ??= new Map()).get(t.id) ?? index[LANGS[L]].set(t.id, plain(['title', 'what', 'who', 'where', 'step', 'opt', 'read', 'want', 'do', 'check', 'err', 'faq', 'gloss', 'text'].map((k) => textOf(t[k])).join(' ¶ '))).get(t.id));
export function search(q) {
  L = LANGS.indexOf(getLang());
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  return topics.map((t) => { const title = t.title[L].toLowerCase(), body = bodyOf(t).toLowerCase(); return [words.every((w) => body.includes(w)) ? words.filter((w) => title.includes(w)).length * 100 + Math.min(99, body.split(words[0]).length) : 0, t]; })
    .filter(([n]) => n).sort((a, b) => b[0] - a[0]).map(([, t]) => t);
}
function results(q) {
  const hits = search(q), w = q.toLowerCase().split(/\s+/)[0];
  return h('div', { class: 'hp-results' }, h('p', { role: 'status' }, hits.length ? `${hits.length} ${T('found')}` : T('none')), h('ul', null, hits.map((t) => {
    const part = bodyOf(t).split(' ¶ ').slice(1).find((x) => x.toLowerCase().includes(w)) || plain(t.what[L]);
    const at = Math.max(0, part.toLowerCase().indexOf(w) - 60);
    return h('li', null, link(t), h('small', null, SECTIONS[t.section][L]), h('span', null, at ? '…' : '', hilite(part.slice(at, at + 190), q)));
  })));
}

/** The topic for a page: the longest route that starts the address. */
const topicFor = (path) => topics.filter((t) => path === t.route || path.startsWith(t.route + '/')).sort((a, b) => b.route.length - a.route.length)[0];

export function mountHelp(root) {
  const { path, params } = current();
  if (params.has('for')) { const t = topicFor(params.get('for')); queueMicrotask(() => go(t ? 'help/' + t.id : 'help', null, { replace: true })); return {}; }
  const id = path[1], topic = byId.get(id);
  // data-keep-case: labels such as "PM" and the Hindi and Gujarati text stay exactly as written
  const page = root.appendChild(h('div', { class: 'page help', 'data-keep-case': true }));
  const draw = () => {
    L = LANGS.indexOf(getLang());
    page.lang = CODES[LANGS[L]];
    const body = h('div', { class: 'hp-body' });
    const show = () => {
      const q = input.value.trim();
      clear(body).append(q.length > 1 ? results(q) : topic ? h('div', { class: 'hp-two-col' }, h('nav', { class: 'hp-side', 'aria-label': T('contents') }, toc(id)), article(topic)) : home());
      if (id && !topic && q.length < 2) body.prepend(h('p', { class: 'rec-note warn', role: 'alert' }, icon('warning--alt--filled'), T('missing')));
      $('.hp-side [aria-current]', body)?.scrollIntoView({ block: 'nearest' });
    };
    const input = h('input', { type: 'search', value: current().params.get('q') || '', placeholder: T('search'), 'aria-label': T('search'), autocomplete: 'off' });
    input.addEventListener('input', debounce(() => { patchParam('q', input.value.trim()); show(); }, 150));
    const langs = h('div', { class: 'seg hp-lang', role: 'radiogroup', 'aria-label': T('lang') }, LANGS.map((v, i) => h('button', { type: 'button', role: 'radio', lang: CODES[v], 'aria-checked': String(i === L), tabindex: i === L ? 0 : -1, 'data-v': v,
      onClick: () => { setLang(v); draw(); $('.hp-lang [aria-checked="true"]', page).focus(); } }, NAMES[v])));
    langs.addEventListener('keydown', (e) => {
      const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (d) { e.preventDefault(); langs.children[(L + d + LANGS.length) % LANGS.length].click(); }
    });
    clear(page).append(h('div', { class: 'hp-bar' }, topic ? h('a', { class: 'hp-home-link', href: href('help') }, T('title')) : h('h1', null, T('title')), h('div', { class: 'field hp-find' }, input), langs),
      topic ? '' : h('p', { class: 'hp-sub' }, T('sub')), body, h('p', { class: 'hp-ver' }, `${T('version')} ${VERSION} · ${T('updated')} ${UPDATED}`));
    show();
    document.title = `${topic ? topic.title[L] : T('title')} · ITAM Portal`;
  };
  draw();
  return {};
}
