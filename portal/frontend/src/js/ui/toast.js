// Small transient notification (bottom of the window; the message goes away by itself).
import { h } from '../core/dom.js';

let polite = null, urgent = null;
function announce(text, tone) {
  if (!polite) {
    polite = h('div', { class: 'sr-only', role: 'status', 'aria-live': 'polite', 'aria-atomic': 'true' });
    urgent = h('div', { class: 'sr-only', role: 'alert', 'aria-live': 'assertive', 'aria-atomic': 'true' });
    document.body.append(polite, urgent);
  }
  const region = tone === 'bad' ? urgent : polite;
  region.textContent = '';
  setTimeout(() => { region.textContent = String(text); }, 60);       // a fresh change, so the same message twice is still read out
}

export function toast(text, tone) {
  announce(text, tone);
  const t = h('div', { class: 'toast' + (tone ? ' ' + tone : ''), 'aria-hidden': 'true' }, text);
  document.body.append(t);
  setTimeout(() => t.remove(), 3600);
}
