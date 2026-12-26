/* How texts use frequent words. The distances come from the run; the bodies only show counts of the same words. */
import {d3, sv, el, press, hint, num, mix, mover, width, cut, TIME} from './core.js';
const dist = (d, a) => { const v = d.texts.map(() => 0); d.distances.forEach(([p, q, x]) => { if (p === a) v[q] = x; if (q === a) v[p] = x; }); return v; };
const order = (d, a) => { const v = dist(d, a); return d3.range(d.texts.length).filter(i => i !== a).sort((p, q) => v[p] - v[q]); };
const centre = (d, S) => S.centre ?? 0;

/* A text as a cloud: every word has its own place, corner count and turn, the same in every text. */
function clouds(d, c) {
  const T = d.texts, K = d.words.length, rate = d.counts.map((c, i) => c.map(n => n / T[i].words)), st = d.words.map((_, w) => { const v = rate.map(r => r[w]), m = d3.mean(v), sd = d3.deviation(v) || 0; return {m, z: v.map(x => sd ? (x - m) / sd : 0)}; });
  const cap = Math.sqrt(st[0].m) * .62, slot = st.map((q, w) => ({w, r: Math.min(cap, Math.sqrt(q.m)) * 1.12 + .006})), place = a => a.r * (.55 + .45 * ((a.w * 7919) % 97) / 97);
  slot.sort((a, b) => place(b) - place(a)); d3.packSiblings(slot);
  const R0 = d3.max(slot, s => Math.hypot(s.x, s.y) + s.r), P = []; slot.forEach(s => P[s.w] = [s.x / R0, s.y / R0]);
  const hue = d3.scaleLinear([-1.6, -.2, .9, 2.2], ['#52cbe8', '#3f74ee', '#8a4fe0', '#f03a8c']).interpolate(d3.interpolateRgb).clamp(true), rnd = d3.randomLcg(.61), rot = st.map(() => rnd() * 6.28), size = (i, w) => Math.sqrt(rate[i][w]) / R0 * 1.3, sides = w => Math.max(3, Math.min(10, d.words[w].length));
  const poly = (x, y, r, n, a) => { c.beginPath(); for (let k = 0; k < n; k++) c[k ? 'lineTo' : 'moveTo'](x + r * Math.cos(a + k / n * 6.2832), y + r * Math.sin(a + k / n * 6.2832)); c.closePath(); };
  const body = (i, [x, y, r], alpha = 1) => { for (let w = 0; w < K; w++) { const s = size(i, w) * r; if (s < .3) continue; c.globalAlpha = alpha * .66; c.fillStyle = hue(st[w].z[i]); poly(x + P[w][0] * r, y + P[w][1] * r, s, sides(w), rot[w]); c.fill(); } c.globalAlpha = 1; };
  return {rate, st, P, hue, rot, size, sides, poly, body};
}

export const bodies = {
  legend: () => [['ramp', 'საშუალოზე იშვიათი', 'ხშირი']],
  say(d, S) {
    if (S.word != null) return `„${d.words[S.word]}“ ყოველ 10 000 სიტყვაზე, ხშირიდან იშვიათისკენ`;
    if (S.text != null) return `${d.texts[S.text].title}: ${num(d.texts[S.text].words)} სიტყვა`;
    const a = centre(d, S), o = order(d, a)[0]; return `${d.texts[a].title}: ყველაზე ახლოს ${d.texts[o].title}, მანძილი ${num(dist(d, a)[o], 2)}`;
  },
  table: (d, S) => { const a = centre(d, S), v = dist(d, a); return [['ტექსტი', 'სიტყვა', `მანძილი: ${d.texts[a].title}`], order(d, a).map(i => [d.texts[i].title, d.texts[i].words, num(v[i], 2)])]; },
  mount(box, ctx) {
    const {d} = ctx, T = d.texts, K = d.words.length, N = T.length, cv = box.appendChild(el('canvas', {'aria-hidden': 'true'})), over = box.appendChild(el('div', {class: 'over'})), c = cv.getContext('2d'), move = mover();
    const {rate, st, P, hue, rot, size, sides, poly, body} = clouds(d, c);
    let W, H, small, now = null, view = [];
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
/* All texts on two axes, or one text in the middle and the others at their exact distance from it. */
export const map = {
  legend: () => [['ramp', 'სიტყვა საშუალოზე იშვიათია', 'ხშირი']],
  say(d, S) {
    if (S.centre == null) return `რუკაზე ტექსტებს შორის სხვაობის მხოლოდ ${num(100 * d.share)}% ეტევა. ტექსტის არჩევისას ჩანს ზუსტი მანძილი`;
    const v = dist(d, S.centre), o = order(d, S.centre); return `${d.texts[S.centre].title}: უახლოესია ${d.texts[o[0]].title} (${num(v[o[0]], 2)}), უშორესი ${d.texts[o.at(-1)].title} (${num(v[o.at(-1)], 2)})`;
  },
  table: (d, S) => S.centre == null ? [['ერთი', 'მეორე', 'მანძილი'], [...d.distances].sort((a, b) => a[2] - b[2]).map(([a, b, x]) => [d.texts[a].title, d.texts[b].title, num(x, 2)])] : bodies.table(d, S),
  mount(box, ctx) {
    const {d} = ctx, T = d.texts, cv = box.appendChild(el('canvas', {'aria-hidden': 'true'})), svg = box.appendChild(sv('svg', {'aria-hidden': 'true'})), over = box.appendChild(el('div', {class: 'over'})), c = cv.getContext('2d'), {body} = clouds(d, c), move = mover(), top = d3.max(d.distances, x => x[2]); let W, H, small, now = null;
    let P, fx, fy;
    function setup() { W = box.clientWidth; H = box.clientHeight; small = W < 700; const q = Math.min(2, devicePixelRatio || 1); cv.width = W * q; cv.height = H * q; c.setTransform(q, 0, 0, q, 0, 0); now = null;
      const a = d3.extent(T, t => t.x), b = d3.extent(T, t => t.y), turn = (a[1] - a[0] > b[1] - b[0]) !== W > H; P = T.map(t => turn ? {x: t.y, y: t.x} : t); fx = d3.extent(P, t => t.x); fy = d3.extent(P, t => t.y); }      // the axes have no meaning, so the longer one follows the longer side
    const radius = S => small ? 13 : Math.max(20, Math.min(40, Math.min(W, H) * (S.centre == null ? .04 : .05)));
    function spots(S) {
      const r = radius(S), mx = small ? 46 : 80, k = Math.min((W - 2 * mx) / (fx[1] - fx[0]), (H - 2 * r - 40) / (fy[1] - fy[0])), cx = (fx[0] + fx[1]) / 2, cy = (fy[0] + fy[1]) / 2;         // one scale for both axes, or the map lies
      if (S.centre == null) return P.map(t => [W / 2 + (t.x - cx) * k, H / 2 - 10 - (t.y - cy) * k, r]);
      const a = S.centre, v = dist(d, a), o = order(d, a);
      if (small) { const h = (H - 34) / T.length, x0 = 22, w = W - 60; return T.map((_, i) => i === a ? [x0, h / 2 + 24, Math.min(20, h * .6)] : [x0 + w * v[i] / top, 24 + h * (o.indexOf(i) + 1.5), Math.min(15, h * .52)]); }      // on a phone the rings become one line of distance for each text
      const R = Math.min(W / 2 - mx + 14, H / 2 - r - 24), step = R / top, ang = [], half = i => width(T[i].title + ' 0,00', 15, 600) / 2 + 6;
      o.forEach(i => { const lie = Math.atan2(-(P[i].y - P[a].y), P[i].x - P[a].x); let best = Infinity;
        for (let s = 0; s < 126; s++) { const t = lie + (s % 2 ? 1 : -1) * Math.ceil(s / 2) * .05, x = v[i] * step * Math.cos(t), y = v[i] * step * Math.sin(t); let bad = s * .4;      // the angle has no exact meaning: near to the map, but no text over another
          for (const j of [a, ...o]) { if (j !== a && ang[j] == null) continue; const X = j === a ? 0 : v[j] * step * Math.cos(ang[j]), Y = j === a ? 0 : v[j] * step * Math.sin(ang[j]), dx = Math.abs(X - x), dy = Math.abs(Y - y), need = Math.max(half(i) + half(j), r * 2); if (dx < need && dy < r * 2 + 20) bad += Math.min(need - dx, r * 2 + 20 - dy) * 3; }
          if (Math.abs(x) + half(i) > W / 2) bad += 200; if (bad < best) { best = bad; ang[i] = t; } } });
      return T.map((_, i) => i === a ? [W / 2, H / 2 - 6, r * 1.35] : [W / 2 + v[i] * step * Math.cos(ang[i]), H / 2 - 6 + v[i] * step * Math.sin(ang[i]), r]);
    }
    function draw(S) {
      const to = spots(S), from = now ?? to, a = S.centre, R = a == null ? 0 : Math.min(W / 2 - 66, H / 2 - radius(S) - 24); over.replaceChildren(); svg.replaceChildren(); svg.style.zIndex = -1;
      if (a != null && small) for (const t of d3.range(0, top + .01, .5)) { const x = 22 + (W - 60) * t / top; svg.append(sv('path', {d: `M${x} 22V${H - 6}`, stroke: '#c3c9da', 'stroke-width': 1}), sv('text', {x, y: 15, 'text-anchor': 'middle', 'font-size': 13, fill: 'var(--mid)'}, num(t, 1))); }
      else if (a != null) { const o = order(d, a)[0]; for (const t of d3.range(.25, top + .01, .25)) svg.append(sv('circle', {cx: W / 2, cy: H / 2 - 6, r: R * t / top, fill: 'none', stroke: '#b9bfd2', 'stroke-width': t % .5 ? .8 : 1.6}), t % .5 ? '' : sv('text', {x: W / 2 + 5, y: H / 2 - 9 - R * t / top, 'font-size': 13, fill: 'var(--mid)'}, num(t, 1))); svg.append(sv('path', {d: `M${to[a][0]} ${to[a][1]}L${to[o][0]} ${to[o][1]}`, stroke: '#1b1d28', 'stroke-width': 2.5})); }
      move(now ? TIME.change : 0, t => { now = to.map((p, i) => p.map((q, k) => mix(from[i][k], q, t))); c.clearRect(0, 0, W, H); now.forEach((p, i) => body(i, p)); }, () => { now = to; names(S, to); });
    }
    /* A name stands by its text where it covers least: under, over, right or left. A line leads to it if it had to move away. */
    function names(S, to) {
      const a = S.centre, v = a == null ? null : dist(d, a), put = [], hits = (p, q) => Math.max(0, Math.min(p[0] + p[2], q[0] + q[2]) - Math.max(p[0], q[0])) * Math.max(0, Math.min(p[1] + p[3], q[1] + q[3]) - Math.max(p[1], q[1]));
      const label = (i, l, t, w) => over.append(el('button', {type: 'button', class: 'nm dot' + (i === a ? ' big' : ''), 'aria-pressed': String(i === a), 'aria-label': `${T[i].title}${v && i !== a ? `, მანძილი ${num(v[i], 2)}` : ''}`, style: `left:${l}px;top:${t}px;width:${w}px`, onclick: () => ctx.set({centre: i === a ? null : i})}, el('b', {}, T[i].title), v && i !== a ? el('span', {}, num(v[i], 2)) : ''));
      const f = small ? 13 : 15, F = i => i === a ? f + 3 : f;
      if (v && small) { T.forEach((t, i) => { const [x, y, r] = to[i], w = width(t.title, F(i), 700) + (i === a ? 4 : 40), left = x + r + 6 + w > W; label(i, left ? x - r - 6 - w : x + r + 6, y - 12, w); }); return; }
      T.map((_, i) => i).sort((p, q) => (q === a) - (p === a) || to[p][1] - to[q][1]).forEach(i => {
        const [x, y, r] = to[i], w = width(T[i].title, F(i), 700) + (v && i !== a ? 38 : 4), h = 24; let best = Infinity, at;
        for (let away = 0; away < (small ? 7 : 4); away++) for (const [l, t] of [[x - w / 2, y + r + 1 + away * 13], [x - w / 2, y - r - h - 1 - away * 13], [x + r + 5 + away * 16, y - h / 2], [x - r - 5 - w - away * 16, y - h / 2], [x + r * .7 + away * 14, y + r * .7 + away * 12], [x - r * .7 - w - away * 14, y + r * .7 + away * 12], [x + r * .7 + away * 14, y - r * .7 - h - away * 12], [x - r * .7 - w - away * 14, y - r * .7 - h - away * 12]]) {
          const b = [l, t, w, h]; let bad = away * 60 + (l < 0 || l + w > W || t < 0 || t + h > H ? 5000 : 0); for (const p of put) bad += hits(b, p) * 8; to.forEach(([X, Y, q], j) => { if (j !== i) bad += hits(b, [X - q * .85, Y - q * .85, q * 1.7, q * 1.7]) * 1.5; });
          if (bad < best) { best = bad; at = [l, t, away]; }
        }
        const [l, t, away] = at; put.push([l, t, w, h]); if (away) svg.append(sv('path', {d: `M${x} ${y}L${Math.max(l, Math.min(l + w, x))} ${t + h / 2}`, stroke: '#1b1d28', 'stroke-width': 1})); label(i, l, t, w);
      });
    }
    cv.addEventListener('click', e => { const b = cv.getBoundingClientRect(), i = now?.findIndex(([x, y, r]) => Math.hypot(x - e.clientX + b.left, y - e.clientY + b.top) < r); if (i >= 0) ctx.set({centre: ctx.now().centre === i ? null : i}); });
    return {setup, draw};
  },
};
const ink = c => d3.lab(c).l > 62 ? '#1b1d28' : '#ffffff';
