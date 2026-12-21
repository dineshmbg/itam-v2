// Checks the help content and writes HELP-COVERAGE.md. Fails (exit 1) when a language, topic part, label, link or source file is missing.
// Usage: node tools/help-check.mjs [--write]
import fs from 'node:fs';
import path from 'node:path';

const front = path.resolve(import.meta.dirname, '..'), portal = path.resolve(front, '..');
const dir = path.join(front, 'src/js/help/content');
const { parse } = await import('data:text/javascript;base64,' + fs.readFileSync(path.join(front, 'src/js/help/parse.js')).toString('base64'));
const files = Object.fromEntries(fs.readdirSync(dir).filter((f) => f.endsWith('.txt')).sort().map((f) => [f, fs.readFileSync(path.join(dir, f), 'utf8')]));
const { topics, problems } = parse(files);
const fail = (m) => problems.push(m);

// ---- every topic is complete, every link leads somewhere
const REFERENCE = new Set(['statuses', 'errors', 'glossary', 'limits']);   // lists, not portal pages: no demo of their own
const ids = new Set();
for (const t of topics) {
  if (ids.has(t.id)) fail(`${t.id}: used twice`);
  ids.add(t.id);
  for (const k of ['title', 'what', 'who', 'where', 'rel']) if (!t[k]) fail(`${t.id}: no ${k}`);
  if (REFERENCE.has(t.id)) continue;
  for (const k of ['shot', 'want', 'check']) if (!t[k] && !(t.flow && k === 'shot')) fail(`${t.id}: no ${k}`);
  for (const k of ['step', 'do', 'read']) if (!t[k].length) fail(`${t.id}: no ${k}`);
  if (!t.opt.length && !t.flow) fail(`${t.id}: no options`);
  if (t.err.length < 3 || t.err.length > 6) fail(`${t.id}: ${t.err.length} mistakes, needs 3 to 6`);
}
for (const t of topics) for (const r of t.rel || []) if (!ids.has(r)) fail(`${t.id}: related topic ${r} does not exist`);

// ---- every menu item and page has a topic, every section has five questions
const shell = fs.readFileSync(path.join(front, 'src/js/ui/shell.js'), 'utf8');
const nav = shell.slice(shell.indexOf('ALL_NAV'), shell.indexOf('];', shell.indexOf('ALL_NAV')));
const menu = [...nav.matchAll(/\['([a-z][a-z/-]*)', '([^']+)', '[a-z0-9-]+'/g)].map((m) => m[1]).filter((p) => p !== 'help' && !p.includes('monitoring'));
const routes = new Set(topics.map((t) => t.route));
for (const p of [...menu, 'pm/wo', 'pm/checklists', 'maint/job', 'registers/employees', 'registers/pm']) if (!routes.has(p)) fail(`no help topic for the page #/${p}`);
const sections = [...new Set(topics.map((t) => t.section))];
for (const s of sections.filter((x) => x !== 'reference')) { const n = topics.filter((t) => t.section === s).reduce((a, t) => a + t.faq.length, 0); if (n < 5) fail(`section ${s}: ${n} questions, needs 5`); }

// ---- every label and every quoted message stands in the source files named beside it
const norm = (s) => s.toLowerCase().replace(/\\u2026/g, '…').replace(/\\'/g, "'").replace(/[’‘]/g, "'").replace(/\s+/g, ' ');
const cache = {};
const read = (f) => (cache[f] ??= fs.existsSync(path.join(portal, f)) ? norm(fs.readFileSync(path.join(portal, f), 'utf8')) : null);
const proven = (label, src) => label.split(/\{[^}]*\}|…$/).map((s) => norm(s).trim()).filter((s) => s.length > 1).every((s) => src.some((f) => read(f)?.includes(s)));
// A message can come from shared code (edit.py, auth.py ...), so messages are looked up in all of the portal's code.
const under = (d) => fs.readdirSync(path.join(portal, d), { recursive: true }).map((f) => path.join(d, f)).filter((f) => /\.(py|js)$/.test(f));
const code = [...under('app'), ...under('frontend/src/js/views'), ...under('frontend/src/js/ui'), ...under('frontend/src/js/core')];
let labels = 0;
for (const t of topics) for (const [kind, rows] of [['opt', t.opt], ['read', t.read], ['err', t.err]]) for (const r of rows) {
  for (const f of r.src) if (read(f) === null) fail(`${r.at}: source file ${f} does not exist`);
  if (!r.src.length) fail(`${r.at}: no source file`);
  if (!r.label || r.label.includes(' | ')) continue;                      // described in our own words, not a label on the screen
  for (const l of (kind === 'err' ? [r.label] : r.label.split(' + '))) { labels += 1; if (r.src.length && !proven(l.trim(), r.src) && !(kind === 'err' && proven(l, code))) fail(`${r.at}: "${l.trim()}" is not in ${r.src.join(', ')}`); }
}

// ---- nothing private in the text: only documentation addresses, sample names and sample numbers
const all = Object.values(files).join('\n') + fs.readFileSync(path.join(front, 'src/js/help/help.js'), 'utf8');
const SAFE_IP = /^(192\.0\.2\.|0\.0\.0\.0)/;
for (const ip of all.match(/\b\d{1,3}(\.\d{1,3}){3}\b/g) || []) if (!SAFE_IP.test(ip)) fail(`real-looking address ${ip}`);
for (const m of all.match(/[\w.+-]+@[\w-]+\.[\w.]+/g) || []) if (!/@example\.(com|org|net)$/.test(m)) fail(`real-looking e-mail ${m}`);
for (const m of all.match(/\bANK[A-Z0-9-]{3,}/g) || []) if (!/^ANKCHECK/.test(m)) fail(`real-looking host name ${m}`);
for (const m of all.match(/\b\d{5,6}\b/g) || []) if (!/^(90000\d|100000|101010|13306|55001|27001|19770)$/.test(m)) fail(`real-looking number ${m}`);

// ---- the same rows exist in all three languages by construction; a missing one is already in problems
const SHOTS = path.join(front, 'src/help-shots');
const shotOf = (t) => (t.shot ? (fs.existsSync(path.join(SHOTS, `${t.shot.id}.png`)) ? 'real' : 'pending-spec') : 'not needed');
const count = (k) => topics.reduce((a, t) => a + t[k].length, 0);
const summary = { topics: topics.length, options: count('opt'), columns: count('read'), mistakes: count('err'), questions: count('faq'), terms: count('gloss'), labels,
  demos: topics.filter((t) => t.do.length).length, shots: topics.filter((t) => shotOf(t) === 'real').length, pending: topics.filter((t) => shotOf(t) === 'pending-spec').length };

if (process.argv.includes('--write')) {
  const esc = (s) => s.replace(/\|/g, '/');
  const out = ['# Help coverage', '', 'Written by `node tools/help-check.mjs --write` (in `portal/frontend`). Do not edit by hand.', '',
    'One row for every option, column and status. "yes" means the text exists in that language; the check fails when one is missing.', '',
    '| | English | Hindi | Gujarati |', '|---|---|---|---|',
    ...['topics', 'options', 'columns', 'mistakes', 'questions', 'terms', 'demos'].map((k) => `| ${k} | ${summary[k]} | ${summary[k]} | ${summary[k]} |`), '',
    `Screenshots: ${summary.shots} real, ${summary.pending} pending. Labels proven in the code: ${labels}.`, ''];
  const has = (v, i) => (v.every((x) => (Array.isArray(x[0]) ? x.every((y) => y[i]) : x[i])) ? 'yes' : 'MISSING');
  for (const s of sections) {
    out.push(`## ${s}`, '', '| Section | Page/Report | Option/Column | English topic | Hindi topic | Gujarati topic | Demo | Screenshot | Source file evidence |', '|---|---|---|---|---|---|---|---|---|');
    for (const t of topics.filter((x) => x.section === s)) for (const [kind, rows] of [['option', t.opt], ['column / status', t.read], ['term', t.gloss]]) for (const r of rows) {
      const texts = r.cells || [r.name, r.text];
      out.push(`| ${s} | ${t.id} (#/${t.route}) | ${kind}: ${esc((r.label || r.cells[0][0]).split(' | ')[0])} | ${has(texts, 0)} | ${has(texts, 1)} | ${has(texts, 2)} | ${t.do.length ? 'yes' : 'reference list'} | ${shotOf(t)} | ${r.src.join(', ')} |`);
    }
    out.push('');
  }
  fs.writeFileSync(path.join(portal, 'HELP-COVERAGE.md'), out.join('\n'));
}
console.log(JSON.stringify(summary));
if (problems.length) { console.log(problems.join('\n')); console.log(`${problems.length} problem(s)`); process.exitCode = 1; } else console.log('help content: OK');
