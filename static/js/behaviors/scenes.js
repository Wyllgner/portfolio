// @ts-check
// Cenas do índice de projetos: cada uma conta a sua história uma vez ao aparecer, uma depois
// da outra, e de novo quando o ponteiro volta ao cartão. Paradas, mostram o quadro final.

const GAP = 900;
const VISIBLE = 0.6;

/** @param {HTMLElement} list */
export function init(list) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  let free = 0;

  /** @type {Map<Element, { rewind: () => void, enter: () => void }>} */
  const scenes = new Map();
  for (const svg of list.querySelectorAll('.scene')) {
    // As animações que acabaram somem de getAnimations(): a lista é guardada antes de começar
    const parts = svg.getAnimations({ subtree: true });
    let timer = 0;
    let started = false;

    const play = () => {
      for (const part of parts) {
        part.currentTime = 0;
        part.play();
      }
    };
    scenes.set(svg, {
      enter() {
        if (started) return;
        started = true;
        const now = performance.now();
        const wait = Math.max(0, free - now);
        free = now + wait + GAP;
        timer = window.setTimeout(play, wait);
      },
      rewind() {
        window.clearTimeout(timer);
        started = false;
        for (const part of parts) {
          part.pause();
          part.currentTime = 0;
        }
      },
    });

    svg.closest('.proj')?.addEventListener('pointerenter', (event) => {
      if (!(event instanceof PointerEvent) || event.pointerType !== 'mouse') return;
      if (parts.some((part) => part.playState !== 'finished')) return;
      svg.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, easing: 'ease' });
      play();
    });
  }

  const observer = new IntersectionObserver(
    (entries) => {
      for (const { target, intersectionRatio, isIntersecting } of entries) {
        const scene = scenes.get(target);
        if (!isIntersecting) scene?.rewind();
        else if (intersectionRatio >= VISIBLE) scene?.enter();
      }
    },
    { threshold: [0, VISIBLE] },
  );
  for (const svg of scenes.keys()) observer.observe(svg);
}
