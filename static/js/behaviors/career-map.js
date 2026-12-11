// @ts-check
// Mapa da carreira: cada período leva à sua entrada no currículo, que acende na cor da faixa
// e apaga devagar. Estreito, o mapa rola de lado e abre em "hoje".

const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const HOLD = 1200;

/** @type {WeakMap<HTMLElement, number>} */
const held = new WeakMap();

/** @param {HTMLElement} entry */
function land(entry) {
  entry.focus({ preventScroll: true });
  clearTimeout(held.get(entry));
  entry.classList.add('is-landed');
  if (reduce.matches) {
    held.set(entry, window.setTimeout(() => entry.classList.remove('is-landed'), HOLD));
  } else {
    requestAnimationFrame(() => requestAnimationFrame(() => entry.classList.remove('is-landed')));
  }
}

/** @param {HTMLElement} map */
export function init(map) {
  const scroller = map.querySelector('.career-map__scroll');
  if (scroller && scroller.scrollWidth > scroller.clientWidth) {
    scroller.scrollLeft = scroller.scrollWidth;
  }

  /** @type {AbortController | undefined} */
  let pending;

  map.addEventListener('click', (event) => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target instanceof Element ? event.target.closest('a[href^="#"]') : null;
    if (!(link instanceof HTMLAnchorElement)) return;
    const entry = document.getElementById(decodeURIComponent(link.hash.slice(1)));
    if (!entry) return;
    event.preventDefault();

    pending?.abort();
    const controller = new AbortController();
    const { signal } = controller;
    pending = controller;

    entry.scrollIntoView({ block: 'center', behavior: reduce.matches ? 'auto' : 'smooth' });
    history.replaceState(history.state, '', link.hash);

    // Sem scrollend, a rolagem acaba quando os eventos de scroll param.
    let timer = 0;
    const done = () => {
      if (signal.aborted) return;
      controller.abort();
      land(entry);
    };
    /** @param {number} ms */
    const wait = (ms) => {
      clearTimeout(timer);
      timer = window.setTimeout(done, ms);
    };
    signal.addEventListener('abort', () => clearTimeout(timer));
    window.addEventListener('scrollend', done, { signal });
    window.addEventListener('scroll', () => wait(150), { passive: true, signal });
    wait(reduce.matches ? 0 : 700);
  });
}
