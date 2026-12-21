// The help language: kept in this browser only. Small on purpose - the menu and every page title load it, the help text itself loads with the Help page.
export const CODES = { en: 'en-IN', hi: 'hi-IN', gu: 'gu-IN' };
const WORD = { en: 'Help', hi: 'सहायता', gu: 'મદદ' };
const KEY = 'itam.help.lang';

export function getLang() {
  try { const v = localStorage.getItem(KEY); return v in CODES ? v : 'en'; } catch { return 'en'; }
}
export const helpWord = () => WORD[getLang()];
export function setLang(v) {
  try { localStorage.setItem(KEY, v); } catch { /* private window: the choice lasts until the page closes */ }
  document.querySelectorAll('[data-help-word]').forEach((el) => { el.textContent = WORD[v]; el.lang = CODES[v]; });
}
