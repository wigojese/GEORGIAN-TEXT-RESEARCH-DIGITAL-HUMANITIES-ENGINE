/* Shared by all four pages: drawing, movement, the path of levels, hints, keys. Each page brings its own composition. */
const G = (() => {
  const NS = 'http://www.w3.org/2000/svg';
  const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  function put(e, attrs, kids) {
    for (const k in attrs || {}) {
      const v = attrs[k];
      if (v == null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? '' : v);
    }
    for (const c of kids.flat(Infinity)) if (c != null && c !== false) e.append(c);   // strings stay text, never markup
    return e;
  }
  const el = (tag, attrs, ...kids) => put(document.createElement(tag), attrs, kids);
  const sv = (tag, attrs, ...kids) => put(document.createElementNS(NS, tag), attrs, kids);
  /* a drawn thing that can be pressed: mouse, finger, Enter, Space */
  const press = (attrs, label, go, ...kids) => sv('g', {...attrs, role: 'button', tabindex: 0, 'aria-label': label, onclick: e => { e.stopPropagation(); go(e); }, onkeydown: e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.stopPropagation(); go(e); } }}, ...kids);
  let tip;
  function hint(node, text) {                        // an extra for a mouse; everything said here is also written elsewhere
    const say = typeof text === 'function' ? text : () => text;
    node.addEventListener('pointermove', e => {
      if (e.pointerType !== 'mouse') return;
      tip ||= document.body.appendChild(el('div', {class: 'tip', 'aria-hidden': 'true'}));
      tip.textContent = say(); tip.hidden = false;
      tip.style.left = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8) + 'px';
      tip.style.top = (e.clientY + 20 + tip.offsetHeight > innerHeight ? e.clientY - tip.offsetHeight - 10 : e.clientY + 18) + 'px';
    });
    node.addEventListener('pointerleave', () => { if (tip) tip.hidden = true; });
    return node;
  }
  const hush = () => { if (tip) tip.hidden = true; };
  let run = 0;
  function move(ms, draw, done) {
    const me = ++run;
    if (still() || document.hidden || !ms) { draw(1); done && done(); return; }
    const t0 = performance.now();
    const step = now => {
      if (me !== run) return;
      const t = Math.min(1, Math.max(0, (now - t0) / ms));
      draw(t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
      t < 1 ? requestAnimationFrame(step) : done && done();
    };
    requestAnimationFrame(step);
  }
  const mix = (a, b, t) => a + (b - a) * t;
  function crumbs(box, path) {                       // path: [[name, go]], the last one is where the reader stands
    box.replaceChildren(...path.flatMap(([name, go], i) => [i ? el('i', {'aria-hidden': 'true'}, '/') : null, i < path.length - 1 ? el('button', {type: 'button', onclick: go}, name) : el('b', {'aria-current': 'location'}, name)]).filter(Boolean));
  }
  function choice(box, items, now, go) {
    box.replaceChildren(...items.map(([v, name]) => el('button', {type: 'button', 'aria-pressed': String(v === now), onclick: () => go(v)}, name)));
  }
  const num = (x, d = 0) => x.toFixed(d).replace('.', ',').replace(/\B(?=(\d{3})+(?!\d))/g, (m, _, i, s) => { const c = s.indexOf(','); return c > -1 && i > c ? '' : ' '; });
  const table = (head, rows, numeric = []) => el('table', {}, el('thead', {}, el('tr', {}, head.map((h, i) => el('th', {scope: 'col', class: numeric.includes(i) ? 'n' : null}, h)))), el('tbody', {}, rows.map(r => el('tr', {}, r.map((x, i) => el('td', {class: numeric.includes(i) ? 'n' : null}, x))))));
  const watch = (box, draw) => { let w = 0, h = 0; const ro = new ResizeObserver(() => { const a = box.clientWidth, b = box.clientHeight; if (a !== w || Math.abs(b - h) > 90) { w = a; h = b; draw(); } }); ro.observe(box); };
  const load = async go => { const [d] = await Promise.all([fetch('data.json').then(r => { if (!r.ok) throw Error(r.status); return r.json(); }), document.fonts.load('700 16px "Google Sans"', 'ა')]).catch(e => { document.querySelector('main').prepend(el('p', {role: 'alert'}, 'მონაცემები ვერ ჩაიტვირთა. გადატვირთეთ გვერდი.')); throw e; }); go(d); };
  const width = (() => { const c = document.createElement('canvas').getContext('2d'); return (s, size, weight = 400) => { c.font = `${weight} ${size}px "Google Sans", sans-serif`; return c.measureText(s).width; }; })();
  return {el, sv, press, hint, hush, move, mix, crumbs, choice, num, table, watch, load, width, still, $: s => document.querySelector(s)};
})();
