// @ts-check
// Filtro por tipo (DESIGN.md › Type filter): o botão escolhido mostra só as linhas do tipo dele
// (data-kind), esconde as seções que ficam vazias e vai para o endereço (#ensaios, #notas, #atividades).
// O botão branco desliza até a escolha; as linhas que voltam aparecem sem mexer nada.
// data-filter-scope marca onde estão as linhas (o pai do filtro, se faltar); data-status, o
// id de um texto que passa a dizer o data-status do botão escolhido.

const reduce = matchMedia('(prefers-reduced-motion: reduce)');

/** @param {HTMLElement} group */
export function init(group) {
  const scope = group.closest('[data-filter-scope]') ?? group.parentElement;
  const status = document.getElementById(group.dataset.status ?? '');
  if (!scope) return;
  const buttons = /** @type {HTMLButtonElement[]} */ ([...group.querySelectorAll('[data-filter]')]);
  const knob = /** @type {HTMLElement | null} */ (group.querySelector('.filter__knob'));
  const rows = /** @type {HTMLElement[]} */ ([...scope.querySelectorAll('[data-kind]')]);
  const sections = /** @type {HTMLElement[]} */ ([...scope.querySelectorAll('[data-filter-section]')]);

  const place = () => {
    const chosen = buttons.find((b) => b.getAttribute('aria-pressed') === 'true');
    if (!knob || !chosen) return;
    knob.style.width = `${chosen.offsetWidth}px`;
    knob.style.transform = `translateX(${chosen.offsetLeft}px)`;
  };

  /** @param {HTMLButtonElement} button @param {boolean} animate */
  const choose = (button, animate) => {
    const value = button.dataset.filter ?? '';
    buttons.forEach((b) => b.setAttribute('aria-pressed', String(b === button)));
    for (const row of rows) {
      const show = !value || row.dataset.kind === value;
      if (show && row.hidden && animate && !reduce.matches) {
        row.classList.remove('is-back');
        row.getBoundingClientRect();
        row.classList.add('is-back');
      }
      row.hidden = !show;
    }
    for (const section of sections) section.hidden = !section.querySelector('[data-kind]:not([hidden])');
    if (value) scope.dataset.filter = value;
    else delete scope.dataset.filter;
    if (status && button.dataset.status) status.textContent = button.dataset.status;
    group.classList.toggle('is-animated', animate && !reduce.matches);
    place();
    if (animate) button.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  };

  group.addEventListener('click', (event) => {
    const button = event.target instanceof Element ? event.target.closest('[data-filter]') : null;
    if (!(button instanceof HTMLButtonElement)) return;
    choose(button, true);
    const hash = button.dataset.hash ? `#${button.dataset.hash}` : location.pathname + location.search;
    history.replaceState(history.state, '', hash);
  });

  group.addEventListener('keydown', (event) => {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
    const at = buttons.findIndex((b) => b.getAttribute('aria-pressed') === 'true');
    const next = buttons[(at + (event.key === 'ArrowRight' ? 1 : -1) + buttons.length) % buttons.length];
    event.preventDefault();
    next.focus();
    next.click();
  });

  const fromHash = buttons.find((b) => b.dataset.hash && `#${b.dataset.hash}` === location.hash);
  choose(fromHash ?? buttons[0], false);
  new ResizeObserver(() => {
    group.classList.remove('is-animated');
    place();
  }).observe(group);
  requestAnimationFrame(() => group.classList.add('is-ready'));
}
