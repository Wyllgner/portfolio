// @ts-check
// Índice "Nesta página": marca a seção que está sendo lida (a última cujo topo passou de 35%
// da janela, ou a última no fim da página). No desktop a pílula desliza até ela; quando o
// índice é uma faixa, a faixa rola para deixar a atual no meio. Um link com data-index-skip
// (para um cartão fixo, que nunca passa) fica no índice mas nunca vira o atual.

const reduce = matchMedia('(prefers-reduced-motion: reduce)');

/** @param {HTMLElement} nav */
export function init(nav) {
  const links = /** @type {HTMLAnchorElement[]} */ ([
    ...nav.querySelectorAll('a[href^="#"]:not([data-index-skip])'),
  ]);
  const sections = links.map((a) => document.getElementById(decodeURIComponent(a.hash.slice(1))));
  const pill = /** @type {HTMLElement | null} */ (nav.querySelector('[data-pill]'));
  const strip = nav.querySelector('ol');
  // No celular, uma pílula fora do índice pode dizer onde se está (data-index-label/num).
  const label = document.querySelector('[data-index-label]');
  const num = document.querySelector('[data-index-num]');
  let current = -1;
  let frame = 0;

  const place = () => {
    const link = links[current];
    if (pill && link) pill.style.transform = `translateY(${link.offsetTop}px)`;
  };

  const centre = () => {
    const link = links[current];
    if (!strip || !link || strip.scrollWidth <= strip.clientWidth) return;
    const offset = link.getBoundingClientRect().left - strip.getBoundingClientRect().left;
    strip.scrollTo({
      left: strip.scrollLeft + offset - (strip.clientWidth - link.offsetWidth) / 2,
      behavior: reduce.matches ? 'auto' : 'smooth',
    });
  };

  const update = () => {
    frame = 0;
    const line = window.innerHeight * 0.35;
    let index = 0;
    sections.forEach((section, i) => {
      if (section && section.getBoundingClientRect().top <= line) index = i;
    });
    const root = document.documentElement;
    if (window.innerHeight + window.scrollY >= root.scrollHeight - 4) index = sections.length - 1;
    if (index === current) return;
    current = index;
    links.forEach((a, i) => {
      if (i === index) a.setAttribute('aria-current', 'true');
      else a.removeAttribute('aria-current');
    });
    const link = links[index];
    if (label && link) {
      label.textContent = link.querySelector('.sec-num + span')?.textContent ?? link.textContent;
    }
    if (num && link) num.textContent = link.querySelector('.sec-num')?.textContent ?? '';
    place();
    centre();
  };

  window.addEventListener(
    'scroll',
    () => {
      frame ||= requestAnimationFrame(update);
    },
    { passive: true },
  );
  new ResizeObserver(place).observe(nav);
  update();
  requestAnimationFrame(() => nav.classList.add('is-ready'));
}
