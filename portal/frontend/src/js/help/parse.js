// Reads the help content files (help/content/*.txt). Used by the Help page and by tools/help-check.mjs, so both always see the same text.
//
//   key: name = EN | HI | GU          a text that several rows use; a cell "~name" inserts it
//   @ name   ...   inc: name          a block of rows that several topics share
//   = topic-id ; section ; route      starts a topic
//   src: file, file                   where the following rows are proven in the code (relative to portal/)
//   title/what/who/where/step/flow/want/check: EN | HI | GU
//   opt: Label + Label :: what :: when :: what changes :: caution
//   read: Label + Label :: meaning :: ok|warn|bad|info|mute
//   shot: id :: caption    do: action :: result    err: symptom :: cause :: fix    faq: question :: answer    rel: id, id
//   gloss: EN | HI | GU :: meaning    note: EN | HI | GU    text: heading :: body
export const LANGS = ['en', 'hi', 'gu'];
const LISTS = ['step', 'opt', 'read', 'do', 'err', 'faq', 'gloss', 'note', 'text'];

export function parse(files) {
  const keys = {}, blocks = {}, topics = [], problems = [];
  let cur = null, src = [], file = '', no = 0;
  const bad = (m) => problems.push(`${file}:${no}: ${m}`);
  const tri = (cell, literal) => {
    const c = (cell ?? '').trim();
    if (c.startsWith('~')) { const k = keys[c.slice(1)]; if (!k) bad(`unknown key ${c}`); return k || [c, c, c]; }
    const p = c.split(' | ').map((s) => s.trim());
    if (p.length === 1 && literal && p[0]) return [p[0], p[0], p[0]];
    if (p.length !== 3 || p.some((s) => !s)) { bad(`needs English | Hindi | Gujarati: ${c.slice(0, 80)}`); return [p[0] || '', p[1] || p[0] || '', p[2] || p[0] || '']; }   // a missing language falls back to English
    return p;
  };
  const row = (tag, rest) => {
    const cells = rest.split(' :: ');
    const at = { src, at: `${file}:${no}` };
    const want = { opt: [5], read: [2, 3], do: [2], err: [3], faq: [2], gloss: [2], text: [2], shot: [2] }[tag];
    if (want && !want.includes(cells.length)) bad(`${tag} has ${cells.length} cells`);
    if (tag === 'opt') return { ...at, label: cells[0].trim(), name: tri(cells[0], true), cells: cells.slice(1).map((c) => tri(c)) };
    if (tag === 'read') return { ...at, label: cells[0].trim(), name: tri(cells[0], true), text: tri(cells[1]), tone: (cells[2] || '').trim() };
    if (tag === 'shot') return { ...at, id: cells[0].trim(), alt: tri(cells[1]) };
    if (tag === 'err') return { ...at, label: cells[0].includes(' | ') ? '' : cells[0].trim(), cells: [tri(cells[0], true), tri(cells[1]), tri(cells[2])] };
    if (tag === 'flow') return rest.split(' ; ').map((c) => tri(c));
    if (['do', 'faq', 'gloss', 'text'].includes(tag)) return { ...at, cells: cells.map((c) => tri(c)) };
    return tri(rest);
  };
  for (const [name, text] of Object.entries(files)) {
    file = name; no = 0; cur = null; src = [];
    for (const raw of text.split(/\r?\n/)) {
      no += 1;
      const line = raw.trim();
      if (!line || line.startsWith('#')) continue;
      if (line.startsWith('@ ')) { cur = { rows: [] }; blocks[line.slice(2).trim()] = cur; src = []; continue; }
      if (line.startsWith('= ')) {
        const [id, section, route] = line.slice(2).split(';').map((s) => s.trim());
        cur = { id, section, route, rows: [] }; topics.push(cur); src = [];
        continue;
      }
      const m = /^(\w+): (.*)$/.exec(line);
      if (!m) { bad(`not understood: ${line.slice(0, 60)}`); continue; }
      const [, tag, rest] = m;
      if (tag === 'key') { const k = /^(\w+) = (.*)$/.exec(rest); if (k) keys[k[1]] = tri(k[2]); else bad('key needs a name'); continue; }
      if (!cur) { bad('a row before the first topic'); continue; }
      if (tag === 'src') src = rest.split(',').map((s) => s.trim());
      else if (tag === 'inc') { const b = blocks[rest.trim()]; if (b) cur.rows.push(...b.rows); else bad(`unknown block ${rest}`); }
      else if (tag === 'rel') cur.rows.push(['rel', rest.split(',').map((s) => s.trim())]);
      else if ([...LISTS, 'title', 'what', 'who', 'where', 'flow', 'shot', 'want', 'check'].includes(tag)) cur.rows.push([tag, row(tag, rest)]);
      else bad(`unknown row type ${tag}`);
    }
  }
  for (const t of topics) {
    for (const l of LISTS) t[l] = t.rows.filter((r) => r[0] === l).map((r) => r[1]);
    for (const [tag, v] of t.rows) if (!LISTS.includes(tag)) t[tag] = v;
    delete t.rows;
  }
  return { topics, problems };
}
