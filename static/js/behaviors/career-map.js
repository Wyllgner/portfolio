// @ts-check
// Mapa da carreira: cada período leva à sua entrada no currículo, que acende na cor da faixa
// e apaga devagar. Estreito, o mapa rola de lado e abre em "hoje".

import { jump, target } from '../land.js';

/** @param {HTMLElement} map */
export function init(map) {
  const scroller = map.querySelector('.career-map__scroll');
  if (scroller && scroller.scrollWidth > scroller.clientWidth) {
    scroller.scrollLeft = scroller.scrollWidth;
  }

  map.addEventListener('click', (event) => {
    const hit = target(event);
    if (!hit) return;
    event.preventDefault();
    jump(hit.found, hit.link.hash);
  });
}
