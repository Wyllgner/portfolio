// @ts-check
// Barra que reage à rolagem: no desktop ganha a linha de baixo; no celular fica
// transparente enquanto o título grande da página está à vista (.is-top).

/** @param {HTMLElement} bar */
export function init(bar) {
  const onScroll = () => bar.classList.toggle('is-scrolled', window.scrollY > 4);
  onScroll();
  window.addEventListener('scroll', onScroll, { passive: true });

  const title = document.querySelector('main h1');
  if (!title) return;

  /** @type {IntersectionObserver | undefined} */
  let observer;
  const observe = () => {
    observer?.disconnect();
    observer = new IntersectionObserver(
      ([entry]) => bar.classList.toggle('is-top', entry.isIntersecting),
      { rootMargin: `-${bar.offsetHeight}px 0px 0px 0px` },
    );
    observer.observe(title);
  };
  new ResizeObserver(observe).observe(bar);
}
