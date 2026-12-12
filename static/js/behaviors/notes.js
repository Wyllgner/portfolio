// @ts-check
// Notas do texto (DESIGN.md › Note popover and note sheet): o marcador abre a nota num popover
// no desktop e na folha no celular, com a nota copiada da lista do fim. Sem JS, o marcador
// só leva à lista.

import { show as pop } from './popover.js';
import { show as lift } from './sheet.js';

const desktop = matchMedia('(width >= 800px)');

/** @param {HTMLElement} target @param {HTMLAnchorElement} marker @param {HTMLElement} note */
function fill(target, marker, note) {
  const format = document.querySelector('[data-note-format]');
  const title = format?.getAttribute('data-note-format')?.replace('{n}', marker.textContent ?? '');
  const heading = target.querySelector('[data-note-heading]') ?? target.querySelector('.sheet__title');
  if (heading && title) heading.textContent = title;
  const copy = /** @type {HTMLElement} */ (note.cloneNode(true));
  copy.querySelectorAll('.sec-num, .back').forEach((el) => el.remove());
  target.querySelector('[data-note-text]')?.replaceChildren(...copy.childNodes);
  target.querySelectorAll('[data-note-go]').forEach((go) => go.setAttribute('href', `#${note.id}`));
}

/** @param {HTMLElement} body */
export function init(body) {
  const panel = document.getElementById('nota');
  const sheet = document.getElementById('folha-nota');
  for (const marker of body.querySelectorAll('a.fn')) marker.setAttribute('aria-haspopup', 'dialog');

  body.addEventListener('click', (event) => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const marker = event.target instanceof Element ? event.target.closest('a.fn') : null;
    if (!(marker instanceof HTMLAnchorElement)) return;
    const note = document.getElementById(decodeURIComponent(marker.hash.slice(1)));
    if (!note) return;
    if (desktop.matches && panel) {
      event.preventDefault();
      fill(panel, marker, note);
      pop(marker, panel);
    } else if (!desktop.matches && sheet instanceof HTMLDialogElement) {
      event.preventDefault();
      fill(sheet, marker, note);
      lift(sheet, marker);
    }
  });
}
