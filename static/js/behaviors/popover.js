// @ts-check
// Popover do desktop (DESIGN.md › Proof popover). O gatilho é um link para a página
// completa: sem JS, ou abaixo de 800px, ele só navega. Aqui o popover nasce embaixo do
// gatilho (em cima, se faltar espaço), prende o foco, fecha com Esc ou clique fora e
// devolve o foco ao gatilho.

const desktop = matchMedia('(width >= 800px)');
const GAP = 12;
const EDGE = 16;
const FOCUSABLE = 'a[href], button:not([disabled])';

/** @type {{ trigger: HTMLElement, panel: HTMLElement } | null} */
let current = null;

/** @param {boolean} [returnFocus] */
function close(returnFocus = false) {
  if (!current) return;
  const { trigger, panel } = current;
  current = null;
  panel.hidePopover();
  trigger.setAttribute('aria-expanded', 'false');
  if (returnFocus) trigger.focus({ preventScroll: true });
}

/** @param {HTMLElement} trigger @param {HTMLElement} panel */
function open(trigger, panel) {
  close();
  panel.showPopover();
  const anchor = trigger.getBoundingClientRect();
  const width = panel.offsetWidth;
  const height = panel.offsetHeight;
  const below = anchor.bottom + GAP + height <= innerHeight - EDGE || anchor.top < height + GAP;
  const left = Math.min(Math.max(anchor.left + anchor.width / 2 - width / 2, EDGE), innerWidth - width - EDGE);
  const top = below ? anchor.bottom + GAP : anchor.top - GAP - height;
  panel.classList.toggle('is-above', !below);
  panel.style.left = `${left + scrollX}px`;
  panel.style.top = `${top + scrollY}px`;
  panel.style.transformOrigin = `${anchor.left + anchor.width / 2 - left}px ${below ? 0 : height}px`;
  trigger.setAttribute('aria-controls', panel.id);
  trigger.setAttribute('aria-expanded', 'true');
  current = { trigger, panel };
  panel.querySelector(FOCUSABLE)?.focus({ preventScroll: true });
}

/** @param {KeyboardEvent} event */
function onKey(event) {
  if (!current) return;
  if (event.key === 'Escape') {
    close(true);
    return;
  }
  if (event.key !== 'Tab') return;
  const items = /** @type {HTMLElement[]} */ ([...current.panel.querySelectorAll(FOCUSABLE)]);
  const first = items[0];
  const last = items[items.length - 1];
  if (!current.panel.contains(document.activeElement)) {
    event.preventDefault();
    first?.focus();
  } else if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

let listening = false;

function listen() {
  if (listening) return;
  listening = true;
  document.addEventListener('keydown', onKey);
  document.addEventListener('click', (event) => {
    const target = /** @type {Node} */ (event.target);
    if (current && !current.panel.contains(target) && !current.trigger.contains(target)) close();
  });
  addEventListener('resize', () => close());
  desktop.addEventListener('change', () => close());
}

/** Abre um painel a partir de um gatilho; o mesmo gatilho de novo fecha. */
export function show(/** @type {HTMLElement} */ trigger, /** @type {HTMLElement} */ panel) {
  listen();
  if (current?.trigger === trigger) close();
  else open(trigger, panel);
}

export function hide() {
  close();
}

/** @param {HTMLElement} trigger */
export function init(trigger) {
  const panel = document.getElementById(trigger.dataset.popover ?? '');
  if (!panel) return;
  listen();
  trigger.setAttribute('aria-haspopup', 'dialog');
  trigger.addEventListener('click', (event) => {
    if (!desktop.matches) return;
    event.preventDefault();
    if (current?.trigger === trigger) close();
    else open(trigger, panel);
  });
}
