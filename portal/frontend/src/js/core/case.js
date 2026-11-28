// The portal's one text-case rule (the user's, 2026-11-28): everything is shown in Proper Case, EXCEPT
//   - Asset (CI) and serial numbers, and any word that contains a digit (models such as C9200-24PXG, host names such as ROOM-3),
//   - codes written with underscores (location codes such as ANK_NEWBDG_A_NW, statuses such as IN_USE),
//   - abbreviations (CPU, SNMP, PM, AMC, ONGC ...), roman numerals (GGS III),
//   - e-mail addresses, web addresses and anything inside an element marked data-keep-case, .mono, code or an input.
// Data is stored in UPPER case; this only changes how it is SHOWN. The same rule is mirrored in Python for reports (app/textcase.py).
export const ABBR = new Set(`ITAM ONGC AMC PM RMA OEM CPF CI IP IPS CPU RAM ROM SNMP SNMPV2C VM VMS UPS SFP HR CIPL ID IDS IT OK TCP UDP ICMP DNS NTP TLS SSL
WINRM WMI HDD SSD NAS SAN LAN WAN WIFI MAC OS PC PCS USB VLAN LLDP CDP ARP KPI KPIS MTTA MTTR CSV PDF XLSX XLS GB MB TB KB HP HPE IBM LG NA N/A NOC SLA
BWA GGS CTF GCS EPS WTP DSA OCB ANK ISP MPLS AD LDAP NTLM SMTP API URL TV AC PO GST QA SR SRS UID PIN OTP CC BCC AV EOL EOS POE SN CEO GM DGM AGM CGM ED WRTY CCD
I II III IV V VI VII VIII IX X XI XII`.split(/\s+/));

const LETTER = /\p{L}/u;
const isUpperText = (s) => LETTER.test(s) && s === s.toUpperCase() && s !== s.toLowerCase();
const cap = (p) => (ABBR.has(p.toUpperCase()) ? p.toUpperCase() : p.charAt(0).toUpperCase() + p.slice(1).toLowerCase());

function word(w) {
  if (/\d|_|@|:\/\//.test(w)) return w;                                    // CI, serials, models, codes, e-mail, links: as they are
  const m = w.match(/^([^\p{L}\p{N}]*)(.*?)([^\p{L}\p{N}]*)$/u);           // keep punctuation round a word: "(CI)" -> "(CI)", "SITE," -> "Site,"
  const [, pre, core, post] = m;
  if (!core) return w;
  if (ABBR.has(core.toUpperCase())) return pre + core.toUpperCase() + post;
  if (/[-/]/.test(core) && ABBR.has(core.split(/[-/]/)[0].toUpperCase())) return w;      // a code such as ANK-NAS-BACKUP or ANK-INF
  return pre + core.split(/([-/.'])/).map((p) => (/^[-/.']$/.test(p) ? p : cap(p))).join('') + post;
}

/** Proper Case for one piece of text, following the rule above. Text that is already mixed case is left alone. */
export function proper(s) {
  if (s == null) return s;
  const t = String(s);
  if (!isUpperText(t)) return t;
  return t.replace(/\S+/g, word);
}

/** Fields that are identifiers and are never re-cased: Asset (CI), serials, keys, e-mail, user names, addresses, host names, location codes
 *  (mirrors keep_column in app/textcase.py). */
const KEEP = new Set(['asset_key', 'ci_no', 'ci', 'username', 'user_name_id', 'ip_address', 'mgmt_ip', 'mgmt_addr', 'mac', 'mac_address', 'hostname', 'host',
  'location_code', 'metric_key', 'partition_name', 'ref_name', 'credential_ref']);
export const keepField = (key) => { const k = String(key || '').toLowerCase(); return KEEP.has(k) || k.includes('serial') || k.includes('email') || k.endsWith('_key'); };

// ---------------------------------------------------------------- live conversion of text the server sends in UPPER case
const SKIP = 'input, textarea, script, style, code, pre, .mono, .email, [data-keep-case], [contenteditable]';
function fixNode(n) {
  const p = n.parentElement;
  if (!p || p.closest(SKIP)) return;
  const v = n.data;
  if (v.length > 1 && isUpperText(v)) { const out = proper(v); if (out !== v) n.data = out; }
}
function walk(root) {
  if (root.nodeType === 3) { fixNode(root); return; }
  if (root.nodeType !== 1 || root.closest?.(SKIP)) return;
  const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) fixNode(n);
}

/** Watch the whole page: every text node that appears (tables, drawers, dialogs, toasts) is shown in Proper Case. */
export function startCaseWatch(root = document.body) {
  walk(root);
  new MutationObserver((list) => {
    for (const m of list) {
      if (m.type === 'characterData') fixNode(m.target);
      else m.addedNodes.forEach(walk);
    }
  }).observe(root, { childList: true, subtree: true, characterData: true });
}
