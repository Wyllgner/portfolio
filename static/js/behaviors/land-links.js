// @ts-check
// Links que pousam (data-land): levam o alvo ao meio da tela e o acendem na cor dele. Num
// popover ou numa folha, fecham primeiro e só então vão. Quem chega por um endereço que
// aponta para um alvo de pouso (tabindex="-1") também o vê acender.

import { jump, target } from '../land.js';
import { hide } from './popover.js';

/** @param {HTMLElement} root */
export function init(root) {
  root.addEventListener('click', (event) => {
    if (event.defaultPrevented) return;
    const hit = target(event);
    if (!hit || !hit.link.hasAttribute('data-land')) return;
    event.preventDefault();
    const sheet = hit.link.closest('dialog');
    if (sheet?.open) {
      sheet.addEventListener('close', () => jump(hit.found, hit.link.hash), { once: true });
      /** @type {HTMLElement | null} */ (sheet.querySelector('[data-sheet-close]'))?.click();
      return;
    }
    if (hit.link.closest('[popover]')) hide();
    jump(hit.found, hit.link.hash);
  });

  const arrived = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (arrived && arrived.getAttribute('tabindex') === '-1') jump(arrived, location.hash);
}
