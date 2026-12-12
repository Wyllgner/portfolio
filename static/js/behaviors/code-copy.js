// @ts-check
// Cada célula de código com título ganha um botão de copiar no cabeçalho. Só com JS, porque
// sem JS não há como copiar.

import { init as copy } from './copy.js';

/** @param {HTMLElement} body */
export function init(body) {
  const template = document.getElementById('copiar-codigo');
  if (!(template instanceof HTMLTemplateElement)) return;
  body.querySelectorAll('figure.codecell').forEach((cell, i) => {
    const pre = cell.querySelector('pre');
    const head = cell.querySelector('.out-head');
    const button = template.content.firstElementChild?.cloneNode(true);
    if (!pre || !head || !(button instanceof HTMLButtonElement)) return;
    pre.id ||= `codigo-${i + 1}`;
    button.dataset.copy = pre.textContent ?? '';
    button.dataset.copySelect = `#${pre.id}`;
    head.append(button);
    copy(button);
  });
}
