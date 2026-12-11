// Carrega só os comportamentos que a página pede em data-behavior.
for (const el of document.querySelectorAll('[data-behavior]')) {
  for (const name of el.dataset.behavior.split(' ')) {
    import(`./behaviors/${name}.js`)
      .then((m) => m.init(el))
      .catch((err) => console.error(`[${name}]`, err));
  }
}
