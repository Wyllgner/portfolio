// @ts-check
// Artigo em páginas: só a primeira carrega com o texto. As outras esperam a pessoa chegar na
// caixa, para o celular não baixar o artigo inteiro de quem só quer ler a página.

/** @param {HTMLElement} box */
export function init(box) {
  const show = () => box.classList.add('is-open');
  for (const event of ['pointerenter', 'focus', 'scroll']) {
    box.addEventListener(event, show, { once: true, passive: true });
  }
}
