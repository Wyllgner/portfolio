// @ts-check
// A 404 lê o endereço pedido: escreve-o na frase, sugere a página mais parecida e desenha o
// site como uma faixa de previsão, com o endereço como o único ponto fora dela.

/** @typedef {{ title: string, url: string, words: string, page?: string, in?: string }} Item */

const NS = 'http://www.w3.org/2000/svg';
const STOP = new Set([
  'html', 'htm', 'www', 'index', 'the', 'and', 'for', 'com', 'que', 'por', 'para', 'uma', 'dos', 'das',
]);
const JITTER = [
  0.06, -0.08, 0.03, 0.1, -0.05, 0.07, -0.11, 0.02, -0.03, 0.09,
  -0.07, 0.01, 0.08, -0.09, 0.05, -0.02, 0.04, -0.06, 0.1, -0.04,
];

/** @param {string} text */
const words = (text) =>
  text
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((w) => (w.length >= 3 || w === 'cv') && !STOP.has(w));

/**
 * Palavra igual vale 2; começo igual de 4 letras ou mais, 1. Um número só soma quando uma
 * palavra já achou o item, para um ano sozinho nunca virar sugestão.
 * @param {string[]} want
 * @param {string[]} have
 */
function score(want, have) {
  let points = 0;
  let numbers = 0;
  for (const w of want) {
    if (/^[0-9]+$/.test(w)) {
      if (have.includes(w)) numbers += 1;
    } else if (have.includes(w)) {
      points += 2;
    } else if (w.length >= 4 && have.some((h) => h.length >= 4 && (h.startsWith(w) || w.startsWith(h)))) {
      points += 1;
    }
  }
  return points > 0 ? points + numbers : 0;
}

/**
 * O item mais parecido com o endereço, ou null. O que fica dentro de uma página precisa de
 * uma palavra própria; as palavras da página dele só somam.
 * @param {string} path
 * @param {Item[]} items
 * @returns {Item | null}
 */
export function guess(path, items) {
  const want = words(path);
  const pages = new Map(items.filter((i) => i.page).map((i) => [i.page, i]));
  /** @type {Item | null} */
  let best = null;
  let top = 0;
  for (const item of items) {
    const have = words(`${item.title} ${item.words}`);
    let points;
    if (item.page) {
      points = score(want, have);
    } else {
      const section = words(pages.get(item.in)?.words ?? '');
      const own = want.filter((w) => !section.includes(w));
      points = score(own, have);
      if (points > 0) points += want.length - own.length;
    }
    if (points > top) {
      top = points;
      best = item;
    }
  }
  return top >= 2 ? best : null;
}

/** @param {HTMLElement} root @param {string} name */
function clone(root, name) {
  const template = root.querySelector(`template[data-for="${name}"]`);
  return template instanceof HTMLTemplateElement
    ? /** @type {DocumentFragment} */ (template.content.cloneNode(true))
    : null;
}

/** @param {DocumentFragment} part @param {Item} hit @param {Item | undefined} section */
function fill(part, hit, section) {
  const link = part.querySelector('[data-slot="link"]');
  link?.setAttribute('href', hit.url);
  const title = part.querySelector('[data-slot="title"]') ?? link;
  if (title) title.textContent = hit.title;
  const where = part.querySelector('[data-slot="section"]');
  if (where && section) where.textContent = section.title;
  else where?.remove();
}

/** @param {HTMLElement} root @param {Item} hit @param {Item[]} items */
function suggest(root, hit, items) {
  const section = hit.in ? items.find((i) => i.page === hit.in) : undefined;

  const sentence = clone(root, hit.page ? 'page' : 'item');
  const text = root.querySelector('.nf-guess__text');
  if (sentence && text) {
    fill(sentence, hit, section);
    text.replaceChildren(sentence);
  }
  // Com uma sugestão, ela vem primeiro e voltar ao início cede o lugar
  root.querySelector('.nf__home')?.classList.add('button--soft');

  const row = clone(root, 'row');
  const cell = root.querySelector('.nf-cell');
  if (row && cell) {
    const tile = clone(root, 'tiles')?.querySelector(`[data-key="${hit.page ?? hit.in}"] > *`);
    const slot = row.querySelector('[data-slot="tile"]');
    if (tile) slot?.replaceWith(tile);
    else slot?.remove();
    fill(row, hit, section);
    cell.replaceChildren(row);
    root.querySelector('.nf-phone__label')?.removeAttribute('hidden');
  }
}

/** A figura guarda uma forma curta; o endereço inteiro está na frase. */
function short(/** @type {string} */ path, /** @type {number} */ max) {
  if (path.length <= max) return path;
  const parts = path.split('/').filter(Boolean);
  const last = parts.pop() ?? '';
  const room = max - (parts.length ? 3 : 1);
  return (parts.length ? '/…/' : '/') + (last.length > room ? `${last.slice(0, room - 1)}…` : last);
}

/**
 * @param {string} tag
 * @param {Record<string, string | number>} attrs
 * @param {string} [text]
 */
function svgEl(tag, attrs, text) {
  const node = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
  if (text) node.textContent = text;
  return node;
}

/**
 * Desenha na largura real, para os rótulos manterem o tamanho. Devolve o retângulo do recorte,
 * que a entrada abre da esquerda para a direita.
 * @param {SVGSVGElement} svg
 * @param {number} n quantos itens o site tem
 * @param {string} asked
 * @param {boolean} phone
 */
function paint(svg, n, asked, phone) {
  const w = svg.clientWidth;
  const h = svg.clientHeight;
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  svg.replaceChildren();
  const y = (/** @type {number} */ v) => 30 + (1 - v) * (h - 60);
  const count = Math.max(n + 1, 4);
  const slot = count - (phone ? 2 : 3);
  const xs = Array.from({ length: count }, (_, i) => 6 + ((w - 12) * i) / (count - 1));
  const mid = xs.map((_, i) => 0.27 + 0.06 * Math.sin(i / (count / 6.5)) + (0.05 * i) / count);
  const points = (/** @type {number[]} */ at, /** @type {number[]} */ v) =>
    at.map((x, i) => `${x.toFixed(1)},${y(v[i]).toFixed(1)}`).join(' L');
  const upper = mid.map((m) => m + 0.15);
  const lower = mid.map((m) => m - 0.15);

  const sweep = svgEl('rect', { x: 0, y: 0, width: w, height: h });
  const clip = svgEl('clipPath', { id: 'nf-sweep' });
  clip.append(sweep);
  const site = svgEl('g', { 'clip-path': 'url(#nf-sweep)' });
  const area = `M${points(xs, upper)} L${points([...xs].reverse(), [...lower].reverse())}Z`;
  site.append(svgEl('path', { class: 'nf-band__area', d: area }));
  site.append(svgEl('path', { class: 'nf-band__forecast', d: `M${points(xs, mid)}` }));
  xs.forEach((x, i) => {
    if (i === slot) return;
    const cy = y(mid[i] + JITTER[i % JITTER.length]);
    const point = { class: 'nf-band__point', cx: x.toFixed(1), cy: cy.toFixed(1), r: phone ? 2.4 : 3.2 };
    site.append(svgEl('circle', point));
  });
  const ni = Math.max(1, Math.round(count * 0.08));
  const note = { class: 'nf-band__note', x: xs[ni].toFixed(1), y: (y(lower[ni]) + 20).toFixed(1) };
  site.append(svgEl('text', note, svg.dataset.note));

  const ox = Math.round(xs[slot]);
  const oy = y(0.95).toFixed(1);
  const out = svgEl('g', { class: 'nf-band__out' });
  out.append(svgEl('circle', { class: 'nf-band__pulse', cx: ox, cy: oy, r: 11 }));
  out.append(svgEl('circle', { class: 'nf-band__ring', cx: ox, cy: oy, r: 11 }));
  out.append(svgEl('circle', { class: 'nf-band__hit', cx: ox, cy: oy, r: 5 }));
  const label = { class: 'nf-band__label', x: ox - 20, y: (Number(oy) + 4.5).toFixed(1), 'text-anchor': 'end' };
  out.append(svgEl('text', label, short(asked, phone ? 22 : 40)));
  svg.append(clip, site, out);
  return sweep;
}

/** A única entrada da página: a faixa varre da esquerda e o endereço pousa fora dela. */
function enter(/** @type {SVGSVGElement} */ svg, /** @type {SVGElement} */ sweep) {
  const width = Number(sweep.getAttribute('width'));
  svg.classList.add('is-waiting');
  sweep.setAttribute('width', '0');
  const start = performance.now();
  const step = (/** @type {number} */ now) => {
    const k = Math.min(1, Math.max(0, (now - start) / 900));
    sweep.setAttribute('width', (width * (1 - (1 - k) ** 4)).toFixed(1));
    if (k >= 0.6 && svg.classList.contains('is-waiting')) {
      svg.classList.replace('is-waiting', 'is-landed');
    }
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/** @param {SVGSVGElement} svg @param {number} n @param {string} asked */
function band(svg, n, asked) {
  const phone = matchMedia('(width < 800px)');
  let size = '';
  /** @type {SVGElement | null} */
  let sweep = null;
  const draw = () => {
    const now = `${svg.clientWidth}x${svg.clientHeight}`;
    if (!svg.clientWidth || now === size) return;
    size = now;
    sweep = paint(svg, n, asked, phone.matches);
  };
  draw();
  new ResizeObserver(draw).observe(svg);
  if (sweep && !matchMedia('(prefers-reduced-motion: reduce)').matches) enter(svg, sweep);
}

/** @param {HTMLElement} root */
export function init(root) {
  const base = root.dataset.base ?? '/';
  let asked = location.pathname;
  try {
    asked = decodeURIComponent(asked);
  } catch {
    // fica como veio
  }
  asked = asked.slice(0, 120);
  const path = root.querySelector('.nf__path');
  if (path) {
    path.textContent = asked;
    root.querySelector('.nf__plain')?.setAttribute('hidden', '');
    root.querySelector('.nf__asked')?.removeAttribute('hidden');
  }
  const wanted = asked.startsWith(base) ? asked.slice(base.length) : asked;

  fetch(root.dataset.routes ?? '')
    .then((response) => (response.ok ? response.json() : {}))
    .catch(() => ({}))
    .then((known) => {
      /** @type {Item[]} */
      const items = known[root.dataset.lang ?? 'pt'] ?? [];
      const hit = guess(wanted, items);
      if (hit) suggest(root, hit, items);
      const svg = root.querySelector('.nf-band__svg');
      if (svg instanceof SVGSVGElement) band(svg, items.length, asked);
    });
}
