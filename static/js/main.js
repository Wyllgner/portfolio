// O 404.html traz o inglês num <template>: se o endereço pedido é em inglês, ele entra no
// lugar do português antes de os comportamentos começarem.
const other = document.querySelector('body > template[data-prefix]');
if (
  other instanceof HTMLTemplateElement &&
  other.dataset.prefix &&
  location.pathname.startsWith(other.dataset.prefix)
) {
  document.body.replaceChildren(other.content.cloneNode(true));
  document.documentElement.lang = other.dataset.lang ?? 'en';
  document.title = other.dataset.title ?? document.title;
}

// Carrega só os comportamentos que a página pede em data-behavior.
for (const el of document.querySelectorAll('[data-behavior]')) {
  for (const name of el.dataset.behavior.split(' ')) {
    import(`./behaviors/${name}.js`)
      .then((m) => m.init(el))
      .catch((err) => console.error(`[${name}]`, err));
  }
}
