// @ts-check
// Índice de seções do celular, como o dos Contatos do iOS: aparece quando as listas começam,
// e tocar ou deslizar o dedo por ele pula na hora para cada seção, com um toque de vibração.
// O toque já pulou no pointerdown; o clique só conta quando vem do teclado.

/** @param {HTMLElement} nav */
export function init(nav) {
  const links = /** @type {HTMLAnchorElement[]} */ ([...nav.querySelectorAll('a[href^="#"]')]);
  const sections = links.map((a) => document.getElementById(decodeURIComponent(a.hash.slice(1))));
  const first = sections[0];
  if (!first) return;
  let current = -1;
  let frame = 0;

  /** @param {number} index */
  const go = (index) => {
    const section = sections[index];
    if (!section || index === current) return;
    current = index;
    section.scrollIntoView({ block: 'start', behavior: 'instant' });
    history.replaceState(history.state, '', links[index].hash);
    navigator.vibrate?.(4);
  };

  /** @param {number} y */
  const at = (y) => {
    const index = links.findIndex((a) => y < a.getBoundingClientRect().bottom);
    return index === -1 ? links.length - 1 : index;
  };

  const show = () => {
    frame = 0;
    nav.classList.toggle('is-on', first.getBoundingClientRect().top < window.innerHeight / 2);
  };

  nav.addEventListener('pointerdown', (event) => {
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    nav.setPointerCapture(event.pointerId);
    nav.classList.add('is-scrub');
    current = -1;
    go(at(event.clientY));
  });
  nav.addEventListener('pointermove', (event) => {
    if (nav.hasPointerCapture(event.pointerId)) go(at(event.clientY));
  });
  const end = () => nav.classList.remove('is-scrub');
  nav.addEventListener('pointerup', end);
  nav.addEventListener('pointercancel', end);
  nav.addEventListener('click', (event) => {
    const link = event.target instanceof Element ? event.target.closest('a') : null;
    if (!link) return;
    event.preventDefault();
    if (event.detail !== 0) return;
    current = -1;
    go(links.indexOf(/** @type {HTMLAnchorElement} */ (link)));
  });

  window.addEventListener(
    'scroll',
    () => {
      frame ||= requestAnimationFrame(show);
    },
    { passive: true },
  );
  show();
}
