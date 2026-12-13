// @ts-check
// Figura com o código que a fez (DESIGN.md › Output cell): no desktop, "Ver código" abre o
// código na própria célula; no celular, o código sobe na folha, com a legenda e Copiar.

import { show as lift } from './sheet.js';

const desktop = matchMedia('(width >= 800px)');

/** @param {HTMLElement} body */
export function init(body) {
  const sheet = document.getElementById('folha-codigo');

  body.addEventListener('click', (event) => {
    const button = event.target instanceof Element ? event.target.closest('.out__reveal') : null;
    if (!(button instanceof HTMLButtonElement)) return;
    const figure = button.closest('.out');
    const pre = figure?.querySelector('.out__src pre');
    if (!figure || !pre) return;
    if (desktop.matches || !(sheet instanceof HTMLDialogElement)) {
      const open = button.getAttribute('aria-expanded') !== 'true';
      button.setAttribute('aria-expanded', String(open));
      figure.classList.toggle('is-open', open);
      return;
    }
    const caption = sheet.querySelector('[data-code-caption]');
    if (caption) caption.textContent = figure.querySelector('.cap')?.textContent ?? '';
    const copy = /** @type {HTMLElement} */ (pre.cloneNode(true));
    copy.removeAttribute('tabindex');
    sheet.querySelector('[data-code-target]')?.replaceChildren(copy);
    const copier = /** @type {HTMLElement | null} */ (sheet.querySelector('[data-copy]'));
    if (copier) copier.dataset.copy = pre.textContent ?? '';
    lift(sheet, button);
  });
}
