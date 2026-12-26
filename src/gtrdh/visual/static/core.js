/* Drawing, movement, hints and numbers for every form and story. No form is drawn here. */
import './d3.min.js';
export const d3 = globalThis.d3;
const NS = 'http://www.w3.org/2000/svg';
let calm = false; try { calm = localStorage.getItem('calm') === '1'; } catch { /* no memory in this window */ }
/* Movement is off if the system asks for it or the reader chose so on the page. */
export const still = () => calm || matchMedia('(prefers-reduced-motion: reduce)').matches;
export const setCalm = on => { calm = on; try { localStorage.setItem('calm', on ? '1' : '0'); } catch { /* lasts until the page is closed */ } };
export const narrow = () => innerWidth <= 860;
function put(e, attrs, kids) {
  for (const k in attrs || {}) {
    const v = attrs[k];
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'value' || k === 'checked' || k === 'disabled') e[k] = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const c of kids.flat(Infinity)) if (c != null && c !== false) e.append(c);      // text stays text, never markup
  return e;
}
export const el = (tag, attrs, ...kids) => put(document.createElement(tag), attrs, kids);
export const sv = (tag, attrs, ...kids) => put(document.createElementNS(NS, tag), attrs, kids);
/* A drawn thing that can be pressed: mouse, finger, Enter, Space. */
export const press = (attrs, label, go, ...kids) => sv('g', {...attrs, role: 'button', tabindex: 0, 'aria-label': label, onclick: e => { e.stopPropagation(); go(e); }, onkeydown: e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.stopPropagation(); go(e); } }}, ...kids);
let tipBox;
/* An extra for a mouse. Everything said here is also written in the picture, the passages or the table. */
export function hint(node, text) {
  const say = typeof text === 'function' ? text : () => text;
  node.addEventListener('pointermove', e => {
    const words = e.pointerType === 'mouse' && say(e);
    if (!words) return hush();
    tipBox ||= document.body.appendChild(el('div', {class: 'v-tip', 'aria-hidden': 'true'}));
    tipBox.textContent = words; tipBox.hidden = false;
    tipBox.style.left = Math.min(e.clientX + 14, innerWidth - tipBox.offsetWidth - 8) + 'px';
    tipBox.style.top = (e.clientY + 20 + tipBox.offsetHeight > innerHeight ? e.clientY - tipBox.offsetHeight - 10 : e.clientY + 18) + 'px';
  });
  node.addEventListener('pointerleave', hush);
  return node;
}
export const hush = () => { if (tipBox) tipBox.hidden = true; };
/* Times by the kind of change. A long passage through a text has no time of its own: it follows the scroll. */
export const TIME = {select: 180, focus: 420, change: 700};
/* One mover for each picture, so that two pictures on a page do not stop each other. */
export function mover() {
  let run = 0;
  return (ms, draw, done) => {
    const me = ++run;
    if (still() || document.hidden || !ms) { draw(1); done?.(); return; }
    const t0 = performance.now(), step = now => {
      if (me !== run) return;
      const t = Math.min(1, Math.max(0, (now - t0) / ms));
      draw(t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
      if (t < 1) requestAnimationFrame(step); else done?.();
    };
    requestAnimationFrame(step);
  };
}
export const mix = (a, b, t) => a + (b - a) * t;
export const num = (x, d = 0) => { const [a, b] = x.toFixed(d).split('.'); return a.replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0') + (b ? ',' + b : ''); };
export const capitals = s => s.replace(/[ა-ჺჽ-ჿ]/g, c => String.fromCodePoint(c.codePointAt(0) + 3008));      // Mtavruli
export const table = (head, rows) => {
  const n = rows[0]?.map(x => typeof x === 'number' || /^[\d\u00a0,]+$/.test(x)) ?? [];
  return el('table', {}, el('thead', {}, el('tr', {}, head.map((h, i) => el('th', {scope: 'col', class: n[i] ? 'n' : null}, h)))), el('tbody', {}, rows.map(r => el('tr', {}, r.map((x, i) => el('td', {class: n[i] ? 'n' : null}, typeof x === 'number' ? num(x, Number.isInteger(x) ? 0 : 2) : x))))));
};
export const width = (() => { let c; return (s, size, weight = 400) => { c ||= document.createElement('canvas').getContext('2d'); c.font = `${weight} ${size}px "Google Sans", sans-serif`; return c.measureText(s).width; }; })();
export const cut = (s, room, size, weight) => { if (width(s, size, weight) <= room) return s; let t = s; while (t.length > 2 && width(t + '…', size, weight) > room) t = t.slice(0, -1); return t.trimEnd() + '…'; };
/* A text with coloured places. from: where the text begins in the whole work; marks: [start, end, colour, class, press] */
/* The same colour, dark enough to be read as a letter on white and on the tinted grounds. */
export const inked = c => { let x = d3.lab(c); const l = v => { const {r, g, b} = d3.rgb(v), f = z => (z /= 255) <= .04045 ? z / 12.92 : ((z + .055) / 1.055) ** 2.4; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); }; while (1.05 / (l(x) + .05) < 5.4 && x.l > 5) x = d3.lab(x.l - 1, x.a, x.b); return x.formatHex(); };
export function marked(text, from, marks) {
  const out = []; let p = 0;
  for (const [a, b, colour, cls, go] of [...marks].sort((x, y) => x[0] - y[0])) {
    const i = a - from, j = b - from;
    if (i < p || j > text.length) continue;
    out.push(text.slice(p, i), el(go ? 'button' : 'mark', {type: go ? 'button' : null, class: 'w ' + (cls || ''), style: `--c:${inked(colour)}`, onclick: go}, text.slice(i, j)));
    p = j;
  }
  return [...out, text.slice(p)];
}
/* The number of a stanza often stands alone in the first line of its paragraph. */
export const numbered = text => { const m = /^\s*(\d+)\s*\n/.exec(text ?? ''); return m ? [m[1], m[0].length] : [null, 0]; };
/* Colours of the program. A story may bring its own; these were checked to be at least 3:1 on white. */
export const COLOURS = ['#6a4fe0', '#c1143a', '#00877c', '#d85c00', '#2374cf', '#a2467e', '#3d4657', '#5c7d12', '#b0366b', '#0b7fa0', '#8a5a00', '#4a4fb8'];
export const tint = (c, k = .86) => d3.interpolateRgb(c, '#ffffff')(k);
export const CLASS = {exact_quotation: 'ზუსტი', near_quotation: 'თითქმის ზუსტი', paraphrase: 'სხვა სიტყვებით', shared_expression: 'საერთო გამოთქმა'};
