// @ts-check
// Artigos e prêmios apontam uns para os outros: a etiqueta de prêmio leva ao prêmio, "Ver o
// artigo" leva ao artigo, e o alvo acende na cor dele. Na folha do celular, o prêmio fecha a
// folha antes de ir. Quem chega por um endereço com âncora também vê o alvo acender.

import { jump, target } from '../land.js';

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
    jump(hit.found, hit.link.hash);
  });

  const arrived = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (arrived && arrived.matches('.paper, .award')) jump(arrived, location.hash);
}
