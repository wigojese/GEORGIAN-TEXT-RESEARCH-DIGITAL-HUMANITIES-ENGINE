/* How often words are used, part by part. The parts are the labels the run was given: periods, genres, authors. */
import {d3, sv, el, press, hint, num, mix, mover, width, cut, COLOURS, TIME} from './core.js';
const AGE = ['ძველი', 'კლასიკური', 'საშუალი', 'აღორძინება', 'XIX-XX', 'თანამედროვე'], INK = '#1b1d28', NAMES = {verse: 'ლექსი', prose: 'პროზა', hymn: 'საგალობელი', drama: 'დრამა', yes: 'კი', no: 'არა'}, RINGS = 5, FILL = ['#4b63cf', '#79b58a', '#d8394f', '#f3b63c', '#8f6bd1', '#f08a4b'];
export const groupBy = (d, S) => S.by || (d.texts.some(t => t.labels.period) ? 'period' : Object.keys(d.texts[0].labels)[0]);
/* [{name, texts, words}], old ones first */
export function parts(d, S) {
  const k = groupBy(d, S), all = d3.rollups(d.texts.map((t, i) => i), v => v, i => d.texts[i].labels[k] ?? 'მითითებული არ არის');
  const at = n => { const i = AGE.indexOf(n); return i < 0 ? 99 : i; };
  return all.map(([name, texts]) => ({name: NAMES[name] ?? name, texts, words: d3.sum(texts, i => d.texts[i].words)})).sort((a, b) => at(a.name) - at(b.name) || b.words - a.words);
}
const rate = (d, ws, p) => 1e4 * d3.sum(ws, w => d3.sum(p.texts, i => d.counts[w][i])) / p.words;
const sides = (d, S) => [S.left?.length ? S.left : [0], S.right?.length ? S.right : d.words.length > 1 ? [1] : []];
const name = (d, ws) => ws.map(w => d.words[w].word).join(', ');
const fill = (view, i) => view.colours?.[i] || FILL[i % FILL.length];
const nice = m => { const p = 10 ** Math.floor(Math.log10(m || 1)); return [1, 1.5, 2, 3, 4, 5, 6, 8, 10].map(x => x * p).find(x => x >= m); };

function quote(d, w, texts, colour) {                     // the text of the part that uses the word most, not a chosen example
  const i = d3.greatest(texts.filter(t => d.places[w][t] != null), t => d.counts[w][t]); if (i == null) return null;
  const at = d.places[w][i]; return {place: [d.texts[i].document, at, at + d.words[w].word.length], head: '', colour, marks: [[at, at + d.words[w].word.length, colour]], count: d.counts[w][i]};
}
export function evidence(d, view, S, form) {
  if (form === 'strips') {
    const w = S.word ?? 0, P = parts(d, S), rows = S.text != null ? [[S.text]] : P.map(p => p.texts);
    return rows.map(t => { const k = P.findIndex(p => p.texts.includes(t[0])), q = quote(d, w, t, view.colours?.[k] || deep(k)); return q && {...q, head: P[k].name}; }).filter(Boolean);
  }
  const P = parts(d, S), pick = P.findIndex(p => p.name === S.part);
  return sides(d, S).flatMap((ws, side) => { if (!ws.length) return []; const list = pick >= 0 ? [pick] : side ? [P.length - 1] : [0]; return list.map(k => { const w = d3.greatest(ws, x => d3.sum(P[k].texts, i => d.counts[x][i])), q = quote(d, w, P[k].texts, deep(k)); return q && {...q, head: P[k].name}; }); }).filter(Boolean);
}
const deep = k => d3.lab(FILL[k % FILL.length]).l > 58 ? d3.color(FILL[k % FILL.length]).darker(1.1).formatHex() : FILL[k % FILL.length];

export const dial = {
  legend: (d, view, S) => parts(d, S).slice(0, RINGS).map((p, i) => [fill(view, i), p.name]),
  say: d => `რამდენჯერ გვხვდება ყოველ 10 000 სიტყვაზე, ${d.texts.length} ტექსტში`,
  table: (d, S) => { const P = parts(d, S); return [['სიტყვა', ...P.map(p => p.name)], d.words.map((w, i) => [w.word, ...P.map(p => num(rate(d, [i], p), 1))])]; },
  mount(box, ctx) {
    const {d, view} = ctx, svg = box.appendChild(sv('svg', {role: 'group', 'aria-label': 'ორმხრივი რკალი'})), foot = box.appendChild(el('div', {class: 'dial-sides'})), move = mover(); let W, H, cur = null, was = 1;
    const setup = () => { W = box.clientWidth; H = box.clientHeight; foot.classList.toggle('under', W < 700); };
    function paint(v, max, n, P, S) {
      const side = W < 700 ? 0 : 200, room = foot.offsetHeight && W < 700 ? H - foot.offsetHeight : H, R = Math.max(40, Math.min(W / 2 - side - 34, room / 2 - 22)), cx = W / 2, cy = room / 2 + 5, hole = R * .3, gap = R * .022, th = (R - hole) / n - gap, kids = [], ring = k => R - k * (th + gap);
      const arc = (k, t, dir) => { const o = ring(k), q = o - th, a = Math.max(1e-4, Math.min(1, t)) * Math.PI * .985, s = dir * Math.sin(a), c = Math.cos(a), f = dir > 0 ? 1 : 0; return `M${cx} ${cy - o}A${o} ${o} 0 0 ${f} ${cx + o * s} ${cy - o * c}L${cx + q * s} ${cy - q * c}A${q} ${q} 0 0 ${1 - f} ${cx} ${cy - q}Z`; };
      for (let k = 0; k < n; k++) { const i = n - 1 - k, g = press({}, `${P[i].name}: მაგალითები`, () => ctx.set({part: S.part === P[i].name ? null : P[i].name})); g.append(sv('circle', {cx, cy, r: ring(k) - th / 2, fill: 'none', stroke: 'var(--track, #eceef5)', 'stroke-width': th})); [-1, 1].forEach((s, q) => { if (v[q][i] / max > .001) g.append(sv('path', {d: arc(k, v[q][i] / max, s), fill: fill(view, i), stroke: INK, 'stroke-width': S.part === P[i].name ? 3.4 : 1.5, 'stroke-linejoin': 'round'})); }); kids.push(hint(g, P[i].name)); }
      for (const f of [.25, .5, .75]) for (const s of [-1, 1]) { const a = f * Math.PI * .985, x = s * Math.sin(a), y = Math.cos(a), at = max * f; kids.push(sv('path', {d: `M${cx + (R + 3) * x} ${cy - (R + 3) * y}L${cx + (R + 10) * x} ${cy - (R + 10) * y}`, stroke: INK, 'stroke-width': 1.4}), sv('text', {x: cx + (R + 14) * x, y: cy - (R + 14) * y + 5, 'font-size': 13, 'text-anchor': s > 0 ? 'start' : 'end', fill: INK}, num(at, at < 3 ? 1 : 0))); }
      kids.push(sv('path', {d: `M${cx} ${cy - R - 13}V${cy - hole + 6}`, stroke: INK, 'stroke-width': 2.4}), hole < 42 ? '' : sv('text', {x: cx, y: cy + 5, 'text-anchor': 'middle', 'font-size': Math.max(13, Math.min(17, R * .06)), fill: INK}, '10 000-ზე'));
      svg.replaceChildren(...kids);
    }
    function draw(S) {
      const P = parts(d, S).slice(0, RINGS), n = P.length, both = sides(d, S), to = both.map(ws => ws.length ? P.map(p => rate(d, ws, p)) : P.map(() => 0)), max = nice(d3.max(to.flat())), from = cur?.[0].length === n ? cur : to.map(v => v.map(() => 0)), fm = was; was = max;
      foot.replaceChildren(...both.map((ws, q) => el('div', {class: q ? 'r' : 'l'}, el('b', {class: 'name'}, ws.length ? name(d, ws) : ''), ws.length ? P.map((p, i) => el('button', {type: 'button', 'aria-pressed': String(S.part === p.name), onclick: () => ctx.set({part: S.part === p.name ? null : p.name})}, el('i', {style: `background:${fill(view, i)}`}), el('span', {}, el('b', {}, num(to[q][i], 1)), ' ', p.name))) : '')));
      move(TIME.change, t => { cur = to.map((l, q) => l.map((x, k) => mix(from[q][k] / fm * max, x, t))); paint(cur, max, n, P, S); }, () => { cur = to; });
    }
    return {setup, draw};
  },
};

export const strips = {
  legend: () => [['size', 'წრის ფართობი: ტექსტის სიგრძე'], ['bar', 'პერიოდის საერთო სიხშირე']],
  say(d, S) { const w = S.word ?? 0; if (S.text != null) { const t = d.texts[S.text]; return `${t.title}: „${d.words[w].word}“ ${num(d.counts[w][S.text])}-ჯერ, ${num(1e4 * d.counts[w][S.text] / t.words, 1)} ყოველ 10 000 სიტყვაზე`; } return `„${d.words[w].word}“: ${parts(d, S).map(p => `${p.name} ${num(rate(d, [w], p), 1)}`).join(', ')}`; },
  table: (d, S) => { const w = S.word ?? 0, k = groupBy(d, S); return [['ტექსტი', 'ჯგუფი', 'რამდენჯერ', 'სიტყვა სულ', '10 000-ზე'], d3.range(d.texts.length).sort((a, b) => d.counts[w][b] / d.texts[b].words - d.counts[w][a] / d.texts[a].words).map(i => [d.texts[i].title, d.texts[i].labels[k] ?? '', d.counts[w][i], d.texts[i].words, num(1e4 * d.counts[w][i] / d.texts[i].words, 1)])]; },
  mount(box, ctx) {
    const {d, view} = ctx, svg = box.appendChild(sv('svg', {role: 'group', 'aria-label': 'ტექსტები ცალ-ცალკე'})); let W, H;
    const setup = () => { W = box.clientWidth; H = box.clientHeight; };
    function draw(S) {
      const w = S.word ?? 0, P = parts(d, S), v = i => 1e4 * d.counts[w][i] / d.texts[i].words, max = nice(d3.max(d.texts, (_, i) => v(i)) || 1), kids = [], flat = W < 700, r = i => Math.max(3.5, Math.sqrt(d.texts[i].words) * (flat ? .026 : .036));
      const long = d3.max(d.texts, (_, i) => r(i)), a0 = flat ? 16 : H - 50 - long, a1 = flat ? W - 26 : 26, val = d3.scaleLinear([0, max], [a0, a1]), n = P.length, lane = (flat ? H - 30 : W - 56) / n, at = k => (flat ? 22 : 56) + lane * k;
      for (const t of d3.ticks(0, max, flat ? 3 : 5)) kids.push(flat ? sv('text', {x: val(t), y: 13, 'text-anchor': 'middle', 'font-size': 13, fill: 'var(--mid)'}, num(t)) : sv('text', {x: 42, y: val(t) + 5, 'text-anchor': 'end', 'font-size': 13, fill: 'var(--mid)'}, num(t)));
      P.forEach((p, k) => {
        const c = view.colours?.[k] || deep(k), mean = rate(d, [w], p), put = [], o = at(k), mid = flat ? o + lane * .62 : o + lane / 2, half = (flat ? lane * .3 : lane * .42) - 2;
        kids.push(flat ? sv('text', {x: 0, y: o + 17, 'font-size': 15, 'font-weight': 700, fill: 'var(--ink)'}, `${p.name}, ${num(mean, 1)}`) : [sv('text', {x: mid, y: H - 20, 'text-anchor': 'middle', 'font-size': 16, 'font-weight': 700, fill: 'var(--ink)'}, cut(p.name, lane - 8, 16, 700)), sv('text', {x: mid, y: H - 3, 'text-anchor': 'middle', 'font-size': 13, fill: 'var(--mid)'}, `${p.texts.length} ტექსტი`)]);
        kids.push(flat ? sv('path', {d: `M${val(mean)} ${mid - half - 4}V${mid + half + 4}`, stroke: INK, 'stroke-width': 3}) : sv('path', {d: `M${mid - half} ${val(mean)}H${mid + half}`, stroke: INK, 'stroke-width': 3}));
        for (const i of [...p.texts].sort((a, b) => d.texts[b].words - d.texts[a].words)) {        // the place across the lane has no meaning, it only keeps circles apart
          const y = val(v(i)), q = r(i); let x = 0;
          for (let s = 0; s < 160; s++) { x = (s % 2 ? 1 : -1) * Math.ceil(s / 2) * Math.max(2, long / 8); if (Math.abs(x) + q > half) continue; if (put.every(b => Math.hypot(b[0] - x, b[1] - y) > (b[2] + q) * .86)) break; }
          x = Math.max(-half + q, Math.min(half - q, x)); put.push([x, y, q]);
          const [cx, cy] = flat ? [y, mid + x] : [mid + x, y], t = `${d.texts[i].title}: ${num(v(i), 1)}`, g = press({}, t, () => ctx.set({text: S.text === i ? null : i})), on = S.text === i;
          g.append(sv('circle', {class: 'hit', cx, cy, r: Math.max(q, 11)}), sv('circle', {cx, cy, r: q, fill: c, 'fill-opacity': S.text == null || on ? .82 : .25, stroke: on ? INK : '#fff', 'stroke-width': on ? 3 : 1.2})); kids.push(hint(g, t));
          put.at(-1).push(i, cx, cy);
        }
        const names = S.text != null && p.texts.includes(S.text) ? [S.text] : S.text == null ? d3.greatest(p.texts, i => v(i)) != null ? [d3.greatest(p.texts, i => v(i))] : [] : [];
        for (const i of names) if (v(i) > 0) { const [, , q, , cx, cy] = put.find(b => b[3] === i), s = cut(d.texts[i].title, flat ? 170 : lane - 6, 14, 600), half_ = width(s, 14, 600) / 2; kids.push(sv('text', {x: Math.max(half_ + 2, Math.min(W - half_ - 2, cx)), y: flat ? Math.max(o + 30, cy - q - 4) : cy - q - 6, 'text-anchor': 'middle', 'font-size': 14, 'font-weight': 600, fill: 'var(--ink)', stroke: 'var(--ground, #fff)', 'stroke-width': 4, 'paint-order': 'stroke'}, s)); }
      });
      svg.replaceChildren(...kids.flat());
    }
    return {setup, draw};
  },
};
