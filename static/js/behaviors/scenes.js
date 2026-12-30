// @ts-check
// Cenas dos projetos, no índice e no Início: tocam em loop enquanto estão na tela, uma começando depois da
// outra. O quadro final espera para dar tempo de ler. O botão para todas nesse quadro.

const GAP = 900;
const CYCLE = 6500;
const FADE = 240;
const VISIBLE = 0.6;

/** @param {HTMLElement} root */
export function init(root) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const toggle = root.querySelector('.motion-toggle');
  let free = 0;
  let paused = false;

  const scenes = [...root.querySelectorAll('.scene')].map((svg) => {
    // As animações que acabaram somem de getAnimations(): a lista é guardada antes de começar
    const parts = svg.getAnimations({ subtree: true });
    let timer = 0;
    let visible = false;

    const play = () => {
      for (const part of parts) {
        part.currentTime = 0;
        part.play();
      }
      timer = window.setTimeout(leave, CYCLE);
    };
    const leave = () => {
      svg.animate({ opacity: [1, 0] }, { duration: FADE, easing: 'ease', fill: 'forwards' });
      timer = window.setTimeout(() => {
        enter();
        play();
      }, FADE);
    };
    const enter = () => {
      for (const fade of svg.getAnimations()) fade.cancel();
      svg.animate({ opacity: [0, 1] }, { duration: FADE, easing: 'ease' });
    };
    const queue = () => {
      const now = performance.now();
      const wait = Math.max(0, free - now);
      free = now + wait + GAP;
      timer = window.setTimeout(play, wait);
    };
    const stop = () => {
      window.clearTimeout(timer);
      for (const fade of svg.getAnimations()) fade.cancel();
    };
    const rewind = () => {
      for (const part of parts) {
        part.pause();
        part.currentTime = 0;
      }
    };

    return {
      svg,
      show() {
        if (visible) return;
        visible = true;
        if (!paused) queue();
      },
      hide() {
        visible = false;
        if (paused) return;
        stop();
        rewind();
      },
      pause() {
        stop();
        for (const part of parts) part.finish();
      },
      resume() {
        rewind();
        if (visible) queue();
      },
    };
  });

  const observer = new IntersectionObserver(
    (entries) => {
      for (const { target, intersectionRatio, isIntersecting } of entries) {
        const scene = scenes.find(({ svg }) => svg === target);
        if (!isIntersecting) scene?.hide();
        else if (intersectionRatio >= VISIBLE) scene?.show();
      }
    },
    { threshold: [0, VISIBLE] },
  );
  for (const { svg } of scenes) observer.observe(svg);

  if (!(toggle instanceof HTMLButtonElement)) return;
  const { play = '' } = toggle.dataset;
  const pause = toggle.textContent;
  toggle.addEventListener('click', () => {
    paused = !paused;
    free = 0;
    toggle.textContent = paused ? play : pause;
    for (const scene of scenes) {
      if (paused) scene.pause();
      else scene.resume();
    }
  });
}
