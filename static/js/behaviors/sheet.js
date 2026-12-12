// @ts-check
// Folha do celular (DESIGN.md › Bottom sheet). O gatilho é um link para a página completa:
// sem JS, ou a partir de 800px, ele só navega. A folha segue o dedo 1:1, resiste quando
// puxada para cima e, ao soltar, fecha se o gesto projetar além de 35% da altura ou passar
// de 0,6 px/ms; senão volta. Toda volta parte de onde a folha está, com a velocidade do dedo,
// e pode ser agarrada no meio.

const phone = matchMedia('(width < 800px)');
const still = matchMedia('(prefers-reduced-motion: reduce)');
const CLOSED = 1.05;
const SLOP = 8;
const FLICK = 0.6;
const RESPONSE = 400;

/**
 * @typedef {{
 *   trigger: HTMLElement | null,
 *   closing: boolean,
 *   scrim: boolean,
 *   frame: number,
 *   drag: { id: number, start: number, from: number, moved: boolean, points: [number, number][] } | null,
 * }} State
 */

/** @type {WeakMap<HTMLDialogElement, State>} */
const states = new WeakMap();

/** @param {HTMLDialogElement} sheet */
const offset = (sheet) => new DOMMatrixReadOnly(getComputedStyle(sheet).transform).m42;

/** @param {HTMLDialogElement} sheet @param {number} y */
const place = (sheet, y) => {
  sheet.style.transform = `translateY(${y}px)`;
};

/** Resistência que cresce com a distância: perto da borda segue, longe quase para. */
const rubberband = (/** @type {number} */ over, /** @type {number} */ size) =>
  (over * size * 0.55) / (size + 0.55 * over);

/** Onde o gesto pararia sozinho, como a rolagem do iOS (v em px/ms). */
const project = (/** @type {number} */ v) => (v * 0.998) / (1 - 0.998);

/**
 * Mola criticamente amortecida, sem quique, de `from` a `to`, saindo com a velocidade `v`.
 * @param {HTMLDialogElement} sheet @param {State} state
 * @param {number} from @param {number} to @param {number} v @param {() => void} done
 */
function spring(sheet, state, from, to, v, done) {
  const omega = (2 * Math.PI) / RESPONSE;
  const x0 = from - to;
  const b = v + omega * x0;
  const start = performance.now();
  const step = (/** @type {number} */ now) => {
    const t = now - start;
    const decay = Math.exp(-omega * t);
    const x = (x0 + b * t) * decay;
    const speed = (v - omega * b * t) * decay;
    place(sheet, to + x);
    if (Math.abs(x) < 0.5 && Math.abs(speed) < 0.02) {
      state.frame = 0;
      done();
      return;
    }
    state.frame = requestAnimationFrame(step);
  };
  state.frame = requestAnimationFrame(step);
}

/** @param {State} state */
function stop(state) {
  cancelAnimationFrame(state.frame);
  state.frame = 0;
  state.closing = false;
}

/** @param {HTMLDialogElement} sheet */
function rest(sheet) {
  sheet.classList.add('is-open');
  sheet.style.transform = '';
  sheet.classList.remove('is-dragging');
}

/** @param {HTMLDialogElement} sheet @param {State} state */
function finish(sheet, state) {
  stop(state);
  sheet.classList.remove('is-open', 'is-dragging');
  sheet.style.transform = '';
  if (sheet.open) sheet.close();
  state.trigger?.setAttribute('aria-expanded', 'false');
  state.trigger?.focus({ preventScroll: true });
}

/** Fecha pelo caminho de entrada: botão, Esc ou toque na cortina. */
function close(/** @type {HTMLDialogElement} */ sheet, /** @type {State} */ state) {
  if (!sheet.open || state.closing) return;
  stop(state);
  state.closing = true;
  const from = offset(sheet);
  sheet.classList.add('is-dragging');
  place(sheet, from);
  sheet.getBoundingClientRect();
  sheet.classList.remove('is-dragging', 'is-open');
  sheet.style.transform = '';
  Promise.allSettled(sheet.getAnimations().map((a) => a.finished)).then(() => {
    if (state.closing) finish(sheet, state);
  });
}

/** @param {HTMLDialogElement} sheet @param {HTMLElement} trigger */
function open(sheet, trigger) {
  const state = /** @type {State} */ (states.get(sheet));
  state.trigger = trigger;
  trigger.setAttribute('aria-controls', sheet.id);
  trigger.setAttribute('aria-expanded', 'true');
  if (!sheet.open) sheet.showModal();
  stop(state);
  const body = sheet.querySelector('.sheet__body');
  body?.classList.toggle('is-scrollable', body.scrollHeight > body.clientHeight);
  sheet.getBoundingClientRect();
  sheet.classList.add('is-open');
}

/** @param {HTMLDialogElement} sheet */
function setup(sheet) {
  /** @type {State} */
  const state = { trigger: null, closing: false, scrim: false, frame: 0, drag: null };
  states.set(sheet, state);
  const body = sheet.querySelector('.sheet__body');

  sheet.querySelector('[data-sheet-close]')?.addEventListener('click', () => close(sheet, state));
  // Um link da folha para dentro da página (data-sheet-go) fecha a folha e então vai.
  sheet.addEventListener('click', (event) => {
    const link = event.target instanceof Element ? event.target.closest('a[data-sheet-go]') : null;
    if (!(link instanceof HTMLAnchorElement)) return;
    event.preventDefault();
    sheet.addEventListener(
      'close',
      () => {
        document.getElementById(decodeURIComponent(link.hash.slice(1)))?.scrollIntoView();
        history.replaceState(history.state, '', link.hash);
      },
      { once: true },
    );
    close(sheet, state);
  });
  sheet.addEventListener('cancel', (event) => {
    event.preventDefault();
    close(sheet, state);
  });
  sheet.addEventListener('close', () => {
    if (sheet.classList.contains('is-open') || state.closing) finish(sheet, state);
  });
  /** A cortina é o que fica acima da folha; o toque precisa começar e terminar nela. */
  const onScrim = (/** @type {MouseEvent} */ event) =>
    event.target === sheet && event.clientY < sheet.getBoundingClientRect().top;
  sheet.addEventListener('click', (event) => {
    if (state.scrim && onScrim(event)) close(sheet, state);
  });
  phone.addEventListener('change', () => {
    if (sheet.open) finish(sheet, state);
  });

  sheet.addEventListener('pointerdown', (event) => {
    const target = /** @type {Element} */ (event.target);
    state.scrim = onScrim(event);
    if (state.scrim || event.button !== 0 || target.closest('a, button, input, select, textarea')) {
      return;
    }
    if (body?.contains(target) && body.scrollTop > 0) return;
    state.drag = {
      id: event.pointerId,
      start: event.clientY,
      from: offset(sheet),
      moved: false,
      points: [[event.clientY, event.timeStamp]],
    };
  });

  sheet.addEventListener('pointermove', (event) => {
    const drag = state.drag;
    if (!drag || event.pointerId !== drag.id) return;
    const dy = event.clientY - drag.start;
    if (!drag.moved) {
      if (Math.abs(dy) < SLOP) return;
      drag.moved = true;
      sheet.setPointerCapture(drag.id);
      stop(state);
      drag.from = offset(sheet);
      sheet.classList.add('is-dragging', 'is-open');
    }
    const y = drag.from + event.clientY - drag.start;
    place(sheet, y < 0 ? -rubberband(-y, sheet.offsetHeight) : y);
    drag.points.push([event.clientY, event.timeStamp]);
    drag.points = drag.points.filter(([, time]) => event.timeStamp - time < 100);
  });

  const release = (/** @type {PointerEvent} */ event) => {
    const drag = state.drag;
    if (!drag || event.pointerId !== drag.id) return;
    state.drag = null;
    if (!drag.moved) return;
    const recent = drag.points.filter(([, time]) => event.timeStamp - time < 100);
    const [y0, t0] = recent[0] ?? [event.clientY, event.timeStamp];
    const v =
      event.type === 'pointercancel' ? 0 : (event.clientY - y0) / Math.max(16, event.timeStamp - t0);
    const y = offset(sheet);
    const height = sheet.offsetHeight;
    const leave = y > 0 && (y + project(v) > height * 0.35 || v > FLICK);
    if (still.matches) {
      if (leave) close(sheet, state);
      else rest(sheet);
    } else if (leave) {
      sheet.classList.remove('is-open');
      state.closing = true;
      spring(sheet, state, y, height * CLOSED, v, () => finish(sheet, state));
    } else {
      spring(sheet, state, y, 0, v, () => rest(sheet));
    }
  };
  sheet.addEventListener('pointerup', release);
  sheet.addEventListener('pointercancel', release);
}

/** Abre a folha a partir de um gatilho, sem depender de data-sheet. */
export function show(/** @type {HTMLDialogElement} */ sheet, /** @type {HTMLElement} */ trigger) {
  if (!states.has(sheet)) setup(sheet);
  open(sheet, trigger);
}

/** @param {HTMLElement} trigger */
export function init(trigger) {
  const sheet = document.getElementById(trigger.dataset.sheet ?? '');
  if (!(sheet instanceof HTMLDialogElement)) return;
  if (!states.has(sheet)) setup(sheet);
  trigger.setAttribute('aria-haspopup', 'dialog');
  trigger.addEventListener('click', (event) => {
    if (!phone.matches) return;
    event.preventDefault();
    open(sheet, trigger);
  });
}
