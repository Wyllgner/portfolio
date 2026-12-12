// @ts-check
// Pouso: leva um alvo da página ao meio da tela, atualiza o endereço e, quando a rolagem
// acaba, passa o foco a ele e o acende na cor dele, que apaga devagar (DESIGN.md › The
// Landed Tint Rule). Com movimento reduzido, pula e a cor some de uma vez.

const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const HOLD = 1200;

/** @type {WeakMap<HTMLElement, number>} */
const held = new WeakMap();
/** @type {AbortController | undefined} */
let pending;

/** @param {HTMLElement} target */
function land(target) {
  target.focus({ preventScroll: true });
  clearTimeout(held.get(target));
  target.classList.add('is-landed');
  if (reduce.matches) {
    held.set(target, window.setTimeout(() => target.classList.remove('is-landed'), HOLD));
  } else {
    requestAnimationFrame(() => requestAnimationFrame(() => target.classList.remove('is-landed')));
  }
}

/** @param {HTMLElement} target @param {string} hash */
export function jump(target, hash) {
  pending?.abort();
  const controller = new AbortController();
  const { signal } = controller;
  pending = controller;

  target.scrollIntoView({ block: 'center', behavior: reduce.matches ? 'auto' : 'smooth' });
  history.replaceState(history.state, '', hash);

  // Sem scrollend, a rolagem acaba quando os eventos de scroll param.
  let timer = 0;
  const done = () => {
    if (signal.aborted) return;
    controller.abort();
    land(target);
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
}

/** Um clique comum num link para dentro da página: o alvo, ou null para deixar o navegador. */
export function target(/** @type {MouseEvent} */ event) {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
    return null;
  }
  const link = event.target instanceof Element ? event.target.closest('a[href^="#"]') : null;
  if (!(link instanceof HTMLAnchorElement)) return null;
  const found = document.getElementById(decodeURIComponent(link.hash.slice(1)));
  return found ? { link, found } : null;
}
