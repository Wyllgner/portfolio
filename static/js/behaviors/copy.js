// @ts-check
// Copiar com confirmação honesta (DESIGN.md › Copy in place): "Copiado" e o ✓ só quando
// copiou de verdade. Se nada funcionar, o texto fica selecionado e o botão diz isso.

const HOLD = 2000;

/** @type {HTMLElement | undefined} */
let status;

/** @param {string} text */
async function write(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Sem a API ou sem permissão: tenta o caminho antigo.
  }
  const area = document.createElement('textarea');
  area.value = text;
  area.readOnly = true;
  area.className = 'sr-only';
  document.body.append(area);
  area.select();
  let ok = false;
  try {
    ok = document.execCommand('copy');
  } catch {
    ok = false;
  }
  area.remove();
  return ok;
}

/** @param {Element} el */
function select(el) {
  const range = document.createRange();
  range.selectNodeContents(el);
  const selection = getSelection();
  selection?.removeAllRanges();
  selection?.addRange(range);
}

/** @param {HTMLButtonElement} button */
export function init(button) {
  if (!status) {
    status = document.createElement('p');
    status.className = 'sr-only';
    status.setAttribute('role', 'status');
    document.body.append(status);
  }
  button.hidden = false;
  const label = button.querySelector('[data-copy-label]');
  const idle = label ? [...label.childNodes].map((node) => node.cloneNode(true)) : [];
  /** @type {number | undefined} */
  let timer;

  button.addEventListener('click', async () => {
    const ok = await write(button.dataset.copy ?? '');
    button.focus({ preventScroll: true });
    const selector = button.dataset.copySelect;
    const target = selector ? document.querySelector(selector) : null;
    if (!ok && target) select(target);
    const { labelDone, labelFailed, statusDone, statusFailed } = button.dataset;
    button.classList.toggle('is-done', ok);
    if (label) label.textContent = (ok ? labelDone : labelFailed) ?? '';
    if (status) status.textContent = (ok ? statusDone : statusFailed) ?? '';
    clearTimeout(timer);
    timer = window.setTimeout(() => {
      button.classList.remove('is-done');
      label?.replaceChildren(...idle.map((node) => node.cloneNode(true)));
      if (status) status.textContent = '';
    }, HOLD);
  });
}
