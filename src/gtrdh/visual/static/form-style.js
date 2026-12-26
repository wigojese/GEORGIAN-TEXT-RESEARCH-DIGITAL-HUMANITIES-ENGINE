/* How texts use frequent words. The distances come from the run; the bodies only show counts of the same words. */
import {d3, sv, el, press, hint, num, mix, mover, width, cut, TIME} from './core.js';
const dist = (d, a) => { const v = d.texts.map(() => 0); d.distances.forEach(([p, q, x]) => { if (p === a) v[q] = x; if (q === a) v[p] = x; }); return v; };
const order = (d, a) => { const v = dist(d, a); return d3.range(d.texts.length).filter(i => i !== a).sort((p, q) => v[p] - v[q]); };
const centre = (d, S) => S.centre ?? 0;

export const bodies = {
  legend: () => [['ramp', 'საშუალოზე იშვიათი', 'ხშირი']],
  say(d, S) {
    if (S.word != null) return `„${d.words[S.word]}“ ყოველ 10 000 სიტყვაზე, ხშირიდან იშვიათისკენ`;
    if (S.text != null) return `${d.texts[S.text].title}: ${num(d.texts[S.text].words)} სიტყვა`;
    const a = centre(d, S), o = order(d, a)[0]; return `${d.texts[a].title}: ყველაზე ახლოს ${d.texts[o].title}, მანძილი ${num(dist(d, a)[o], 2)}`;
  },
  table: (d, S) => { const a = centre(d, S), v = dist(d, a); return [['ტექსტი', 'სიტყვა', `მანძილი: ${d.texts[a].title}`], order(d, a).map(i => [d.texts[i].title, d.texts[i].words, num(v[i], 2)])]; },
  mount(box, ctx) {
    const {d} = ctx, T = d.texts, K = d.words.length, N = T.length, rate = d.counts.map((c, i) => c.map(n => n / T[i].words)), cv = box.appendChild(el('canvas', {'aria-hidden': 'true'})), over = box.appendChild(el('div', {class: 'over'})), c = cv.getContext('2d'), move = mover();
    const st = d.words.map((_, w) => { const v = rate.map(r => r[w]), m = d3.mean(v), sd = d3.deviation(v) || 0; return {m, z: v.map(x => sd ? (x - m) / sd : 0)}; });
    const cap = Math.sqrt(st[0].m) * .62, slot = st.map((q, w) => ({w, r: Math.min(cap, Math.sqrt(q.m)) * 1.12 + .006})), place = a => a.r * (.55 + .45 * ((a.w * 7919) % 97) / 97);
    slot.sort((a, b) => place(b) - place(a)); d3.packSiblings(slot);
    const R0 = d3.max(slot, s => Math.hypot(s.x, s.y) + s.r), P = []; slot.forEach(s => P[s.w] = [s.x / R0, s.y / R0]);
    const hue = d3.scaleLinear([-1.6, -.2, .9, 2.2], ['#52cbe8', '#3f74ee', '#8a4fe0', '#f03a8c']).interpolate(d3.interpolateRgb).clamp(true), rnd = d3.randomLcg(.61), rot = st.map(() => rnd() * 6.28), size = (i, w) => Math.sqrt(rate[i][w]) / R0 * 1.3, sides = w => Math.max(3, Math.min(10, d.words[w].length));
    let W, H, small, now = null, view = [];
    const poly = (x, y, r, n, a) => { c.beginPath(); for (let k = 0; k < n; k++) c[k ? 'lineTo' : 'moveTo'](x + r * Math.cos(a + k / n * 6.2832), y + r * Math.sin(a + k / n * 6.2832)); c.closePath(); };
    const body = (i, [x, y, r], alpha = 1) => { for (let w = 0; w < K; w++) { const s = size(i, w) * r; if (s < .3) continue; c.globalAlpha = alpha * .66; c.fillStyle = hue(st[w].z[i]); poly(x + P[w][0] * r, y + P[w][1] * r, s, sides(w), rot[w]); c.fill(); } c.globalAlpha = 1; };
    function setup() { W = box.clientWidth; H = box.clientHeight; small = W < 700; const q = Math.min(2, devicePixelRatio || 1); cv.width = W * q; cv.height = H * q; c.setTransform(q, 0, 0, q, 0, 0); now = null; }
    const name = (i, x, y, sub, big, room = 170) => el('button', {type: 'button', class: 'nm' + (big ? ' big' : ''), style: `left:${Math.min(W - 58, Math.max(58, x))}px;top:${y}px`, onclick: () => ctx.set({text: i, word: null})}, el('b', {}, big ? T[i].title : cut(T[i].title, small ? W / 3 - 4 : room, small ? 13 : 15, 600)), sub ? el('span', {}, sub) : '');
    function draw(S) {
      over.replaceChildren(); const from = now, a = centre(d, S), v = dist(d, a), ord = order(d, a), clear = () => c.clearRect(0, 0, W, H);
      if (S.word != null) {
        const w = S.word, all = d3.range(N).sort((p, q) => rate[q][w] - rate[p][w]), cols = small ? 3 : Math.ceil(Math.sqrt(N * W / H)), rows = Math.ceil(N / cols), cw = W / cols, ch = H / rows, big = Math.min(cw * .4, ch * .3), most = rate[all[0]][w] || 1; view = [];
        clear(); all.forEach((i, j) => { const x = cw * (j % cols + .5), y = ch * (Math.floor(j / cols) + .5) - 16; c.globalAlpha = .84; c.fillStyle = hue(st[w].z[i]); poly(x, y, Math.max(1.5, big * Math.sqrt(rate[i][w] / most)), sides(w), rot[w]); c.fill(); c.globalAlpha = 1; over.append(name(i, x, y + big + 2, num(1e4 * rate[i][w], 1))); }); now = null; return;
      }
      if (S.text != null) {
        const i = S.text, r = Math.min(W * .47, H * .48), to = [W / 2, H / 2, r], b = from?.[i] || to; view = [{i, at: to}];
        move(from ? TIME.change : 0, t => { clear(); if (t < .6 && from) from.forEach((p, k) => p && k !== i && body(k, p, 1 - t / .6)); body(i, b.map((q, k) => mix(q, to[k], t))); }, () => {
          for (let w = 0; w < K; w++) { const s = size(i, w) * r, tw = width(d.words[w], 14, 500); if (s * 1.75 > tw) over.append(el('button', {type: 'button', class: 'word', tabindex: s > 26 ? 0 : -1, style: `left:${to[0] + P[w][0] * r}px;top:${to[1] + P[w][1] * r}px;font-size:${Math.max(13, Math.min(34, 14 * s * 1.45 / tw))}px`, onclick: () => ctx.set({word: w})}, d.words[w])); } });
        now = []; now[i] = to; return;
      }
      const out = []; let cell = 170, rest = 0;
      if (small) { const big = Math.min(W * .27, H * .16), r = Math.min(W * .13, 44), y0 = big * 2 + 40, rows = Math.max(1, Math.min(Math.ceil((N - 1) / 3), Math.floor((H - y0 - 18) / (r * 2 + 40)))), gap = Math.min(r * 2 + 56, (H - y0 - 18) / rows); out[a] = [W / 2, big + 2, big]; ord.forEach((i, j) => { if (j < rows * 3) out[i] = [W * [1 / 6, .5, 5 / 6][j % 3], y0 + gap * Math.floor(j / 3) + r, r]; else rest++; }); }
      else { const big = Math.min(W * .16, H * .4), rows = N > 16 ? 4 : 3, cols = Math.ceil((N - 1) / rows), X = big * 2 + W * .04, cw = cell = (W - X) / cols, rh = H / rows, r = Math.min(cw * .46, rh * .35); out[a] = [big + 4, H * .45, big]; ord.forEach((i, j) => out[i] = [X + cw * (Math.floor(j / rows) + .5), rh * (j % rows + .5) - 24, r]); }
      view = out.map((at, i) => ({i, at})).filter(Boolean);
      const b = from?.filter(Boolean).length > 1 ? from : out;
      move(from ? TIME.change : 0, t => { clear(); out.forEach((p, i) => body(i, p.map((q, k) => mix((b[i] ?? p)[k], q, t)))); }, () => { out.forEach((p, i) => over.append(name(i, p[0], p[1] + p[2] + 3, i === a ? '' : num(v[i], 2), i === a, cell - 6))); if (rest) over.append(el('p', {class: 'rest'}, `ყველაზე ახლო ${N - 1 - rest}. კიდევ ${rest} ტექსტი ცხრილშია.`)); }); now = out;
    }
    const find = e => { const b = cv.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top, q = view.find(({at}) => Math.hypot(at[0] - x, at[1] - y) < at[2] * 1.02); if (!q) return null; if (view.length > 1) return {t: q.i}; let w = null, m = 8; P.forEach((p, k) => { const s = Math.hypot(q.at[0] + p[0] * q.at[2] - x, q.at[1] + p[1] * q.at[2] - y) - size(q.i, k) * q.at[2]; if (s < m) { m = s; w = k; } }); return w == null ? null : {w, i: q.i}; };
    cv.addEventListener('click', e => { const f = find(e); if (f) ctx.set(f.w === undefined ? {text: f.t, word: null} : {word: f.w}); });
    hint(cv, e => { const f = find(e); cv.style.cursor = f ? 'pointer' : ''; return f ? f.w === undefined ? T[f.t].title : `${d.words[f.w]}: ${num(1e4 * rate[f.i][f.w], 1)} ყოველ 10 000 სიტყვაზე` : ''; });
    return {setup, draw};
  },
};

export const distances = {
  legend: () => [['near', 'ახლოს', 'შორს']],
  say(d, S) { const a = centre(d, S), o = order(d, a); return `${d.texts[a].title}: ახლოს ${d.texts[o[0]].title} (${num(dist(d, a)[o[0]], 2)}), შორს ${d.texts[o.at(-1)].title} (${num(dist(d, a)[o.at(-1)], 2)})`; },
  table: bodies.table,
  mount(box, ctx) {
    const {d} = ctx, svg = box.appendChild(sv('svg', {role: 'group', 'aria-label': 'მანძილები'})), all = d.distances.map(x => x[2]), shade = d3.scaleLinear(d3.extent(all), ['#1f3fae', '#e9eefc']).interpolate(d3.interpolateRgb); let W, H;
    const setup = () => { W = box.clientWidth; H = box.clientHeight; };
    function draw(S) {
      const a = centre(d, S), o = [a, ...order(d, a)], n = o.length, kids = [], va = dist(d, a), pick = i => () => ctx.set({centre: i});
      if (W < 700) {
        const h = Math.min(44, (H - 34) / (n - 1)); kids.push(sv('text', {x: 0, y: 22, 'font-size': 18, 'font-weight': 700, fill: 'var(--ink)'}, d.texts[a].title));
        o.slice(1).forEach((i, j) => { const y = 34 + h * j, g = press({}, `${d.texts[i].title}: ${num(va[i], 2)}`, pick(i)); g.append(sv('rect', {x: 0, y: y + 1, width: 62, height: h - 2, fill: shade(va[i])}), sv('text', {x: 31, y: y + h / 2 + 5, 'text-anchor': 'middle', 'font-size': 14, fill: ink(shade(va[i]))}, num(va[i], 2)), sv('text', {x: 74, y: y + h / 2 + 5, 'font-size': 15, fill: 'var(--ink)'}, cut(d.texts[i].title, W - 78, 15)), sv('rect', {class: 'hit', x: 0, y, width: W, height: h})); kids.push(g); });
      } else {
        const left = Math.min(230, d3.max(d.texts, t => width(t.title, 15, 600)) + 14), s = Math.min((W - left - 10) / n, (H - 8) / n, 74), x0 = Math.max(left, (W - s * n) / 2 + left / 4), w = Math.min((W - x0 - 4) / n, s * 1.6);
        o.forEach((i, r) => { const y = 4 + s * r, v = dist(d, i), g = press({}, `დალაგდეს ამის მიხედვით: ${d.texts[i].title}`, pick(i)); g.append(sv('rect', {class: 'hit', x: x0 - left, y, width: left, height: s}), sv('text', {x: x0 - 9, y: y + s / 2 + 5, 'text-anchor': 'end', 'font-size': Math.min(15, Math.max(13, s * .4)), 'font-weight': i === a ? 700 : 500, fill: 'var(--ink)'}, cut(d.texts[i].title, left - 12, 15, 600))); kids.push(g);
          o.slice(0, r).forEach((j, q) => { const c = shade(v[j]); kids.push(hint(sv('g', {}, sv('rect', {x: x0 + w * q + 1, y: y + 1, width: w - 2, height: s - 2, fill: c}), w > 38 && s > 20 ? sv('text', {x: x0 + w * (q + .5), y: y + s / 2 + 5, 'text-anchor': 'middle', 'font-size': 13, fill: ink(c)}, num(v[j], 2)) : ''), `${d.texts[i].title} და ${d.texts[j].title}: ${num(v[j], 2)}`)); }); });
      }
      svg.replaceChildren(...kids);
    }
    return {setup, draw};
  },
};
const ink = c => d3.lab(c).l > 62 ? '#1b1d28' : '#ffffff';
