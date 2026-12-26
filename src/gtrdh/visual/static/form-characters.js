/* Who appears when, and who with whom. */
import {d3, sv, el, press, hint, still, num, width, cut, COLOURS, tint, narrow} from './core.js';

/* What a paragraph is called: a stanza in a numbered poem. */
export const PART = d => d.verse ? 'სტროფი' : 'აბზაცი', PARTS = d => d.verse ? 'სტროფ' : 'აბზაც';
export const groupsOf = (d, view) => {
  const g = view.groups?.length ? view.groups.map((x, i) => ({name: x.name, colour: x.colour || view.colours?.[i] || COLOURS[i % COLOURS.length], who: x.members.map(m => d.names.indexOf(m)).filter(i => i >= 0)})) : [];
  const free = d.names.map((_, i) => i).filter(i => !g.some(x => x.who.includes(i)));
  if (free.length) g.push({name: g.length ? 'ჯგუფის გარეშე' : '', colour: view.colours?.[g.length] || COLOURS[g.length % COLOURS.length], who: free});
  return g;
};
export const chapterOf = (d, at) => Math.max(0, d3.bisectRight(d.units.map(u => u[0]), at) - 1);
export const headOf = (d, at) => d.unit_kind === 'chapters' ? `თავი ${d.units[chapterOf(d, at)][2]}` : `${chapterOf(d, at) + 1}-ე ნაწილი`;

export function evidence(d, view, S) {
  const g = groupsOf(d, view), colour = i => g.find(x => x.who.includes(i)).colour, by = d3.group(d.places, p => p[3]), out = [];
  const pair = S.who != null && S.with != null && S.with !== S.who;
  for (const [k, ps] of by) {
    if (S.stanza != null && k !== S.stanza) continue;
    const who = new Set(ps.map(p => p[0])), at = ps[0][1];
    if (S.unit != null && chapterOf(d, at) !== S.unit) continue;
    if (S.who != null && !who.has(S.who) || pair && !who.has(S.with)) continue;
    if (S.unit == null && S.who == null && S.stanza == null && who.size < 3) continue;
    out.push({place: [d.document, ...d.paragraphs[k]], head: headOf(d, at), colour: colour(S.who ?? ps[0][0]), marks: ps.map(p => [p[1], p[2], colour(p[0])])});
  }
  return out;
}

export const falls = {
  keys: 'units',
  legend: (d, view) => { const g = groupsOf(d, view); return g.length > 1 ? g.map(x => [x.colour, x.name]) : []; },
  say(d, S) {
    const n = d.places.filter(p => (S.unit == null || chapterOf(d, p[1]) === S.unit) && (S.who == null || p[0] === S.who)).length;
    return `${S.unit == null ? 'მთელი ტექსტი' : headOf(d, d.units[S.unit][0])}${S.who == null ? '' : ', ' + d.names[S.who]}: ${num(n)} ხსენება`;
  },
  table: d => [['პერსონაჟი', 'ხსენება', PART(d)], d.names.map((n, i) => [n, d.mentions[i], new Set(d.places.filter(p => p[0] === i).map(p => p[3])).size])],
  mount(box, ctx) {
    const {d, view} = ctx, G = groupsOf(d, view), of = d.names.map((_, i) => G.findIndex(g => g.who.includes(i))), col = i => G[of[i]].colour, svg = box.appendChild(sv('svg', {role: 'group', 'aria-label': 'სახაზავი და პერსონაჟები'}));
    const seen = new Set(), lines = d.places.filter(p => { const k = p[0] + ':' + p[3]; return !seen.has(k) && seen.add(k); }).map(p => ({k: p[0], at: p[1], c: chapterOf(d, p[1])}));
    let W, H, pos, rad, top, m, ground, names, small, upto = null;
    const x = at => m + (W - 2 * m) * at / d.length;
    function setup() {
      W = box.clientWidth; H = box.clientHeight; small = W < 700; m = small ? 14 : Math.max(26, W * .03); top = small ? 40 : 48;
      const y0 = top + (small ? 58 : Math.min(84, H * .13)), most = d.mentions[0], unit = Math.min(small ? 27 : 40, Math.sqrt(W * (H - y0) / d.names.length) * .4) / Math.sqrt(most);
      rad = d.mentions.map(n => Math.max(4.5, Math.sqrt(n) * unit));
      // every group gets ground in proportion to its circles and names; the place itself has no meaning
      const need = i => (rad[i] + 15) ** 2 + 500, root = d3.hierarchy({kids: G}, q => q.kids).sum(g => g.who ? d3.sum(g.who, need) : 0).sort((a, b) => b.value - a.value);
      d3.treemap().tile(d3.treemapSquarify.ratio(small ? 1 : 1.35)).size([W, H - y0]).paddingInner(4)(root);
      // the largest circle of the lowest land still leaves room for two names; all circles shrink together, so areas stay comparable
      const fit = Math.min(1, ...root.leaves().map(({data: g, y0: a, y1: b}) => Math.max(.4, (b - a - (g.name && G.length > 1 ? 55 : 31)) / (2 * d3.max(g.who, i => rad[i]))))); rad = rad.map(r => r * fit);
      pos = [];
      root.leaves().forEach(({data: g, x0, x1, y0: a, y1: b}) => {
        const lab = g.name && G.length > 1 ? 24 : 0, nodes = g.who.map((i, j) => ({i, x: mixed(x0, x1, .5 + .33 * Math.cos(j * 2.4) * Math.min(1, j)), y: y0 + mixed(a, b, .42 + .3 * Math.sin(j * 2.4) * Math.min(1, j))}));
        const w = i => Math.max(rad[i], width(d.names[i], small ? 13 : Math.min(17, 14 + rad[i] / 16), 700) / 2) + 4;
        const inside = () => nodes.forEach(n => { n.x = Math.max(Math.min(x0 + w(n.i) + 3, (x0 + x1) / 2), Math.min(Math.max(x1 - w(n.i) - 3, (x0 + x1) / 2), n.x)); n.y = Math.max(y0 + a + rad[n.i] + 8, Math.min(y0 + b - rad[n.i] - 21 - lab, n.y)); });
        for (let t = 0; t < 260; t++) {                       // boxes of circle and name push each other apart
          for (const p of nodes) for (const q of nodes) if (p.i < q.i) {
            const ox = w(p.i) + w(q.i) - Math.abs(p.x - q.x), pt = p.y - rad[p.i], pb = p.y + rad[p.i] + 22, qt = q.y - rad[q.i], qb = q.y + rad[q.i] + 22, oy = Math.min(pb, qb) - Math.max(pt, qt);
            if (ox > 0 && oy > 0) { if (ox < oy) { const s = (p.x < q.x ? -1 : 1) * ox * .3; p.x += s; q.x -= s; } else { const s = (p.y < q.y ? -1 : 1) * oy * .3; p.y += s; q.y -= s; } }
          }
          inside();
        }
        nodes.forEach(n => pos[n.i] = [Math.max(w(n.i), Math.min(W - w(n.i), n.x)), n.y]); g.box = [x0, y0 + a, x1, y0 + b];
      });
      ground = sv('g', {'aria-hidden': 'true'}); names = [];
      if (G.length > 1) G.forEach(g => {
        const [a, b, c, e] = g.box, cells = edge(g.box, G);
        ground.append(sv('path', {d: cells, fill: tint(g.colour)}));
        const f = small ? 13 : 16, t = cut(g.name, c - a - 8, f, 600), half = width(t, f, 600) / 2;       // the name of the land stands where no name of a person is
        const free = x => d3.sum(d.names, (n, i) => { if (!pos[i]) return 0; const [p, q] = pos[i], h = Math.max(rad[i], width(n, small ? 13 : 15, 700) / 2); return Math.max(0, Math.min(x + half, p + h) - Math.max(x - half, p - h)) * Math.max(0, Math.min(e, q + rad[i] + 20) - Math.max(e - 9 - f, q - rad[i])); });
        names.push(sv('text', {x: d3.least([(a + c) / 2, a + half + 6, c - half - 6], free), y: e - 9, 'text-anchor': 'middle', 'font-size': f, 'font-weight': 600, fill: g.colour, stroke: '#fff', 'stroke-width': 3, 'paint-order': 'stroke'}, t));
      });
    }
    const drop = l => { const a = x(l.at), [b, y] = pos[l.k], e = y - rad[l.k] * .4; return `M${a.toFixed(1)} ${top}C${a.toFixed(1)} ${(top + (y - top) * .42).toFixed(1)} ${(b + (a - b) * .16).toFixed(1)} ${(top + (y - top) * .6).toFixed(1)} ${b.toFixed(1)} ${e.toFixed(1)}`; };
    function draw(S, fresh) {
      const one = S.unit != null, limit = upto == null ? Infinity : upto * d.length, here = upto == null ? S.unit : chapterOf(d, limit);
      const on = l => (upto == null ? !one || l.c === S.unit : l.at <= limit) && (S.who == null || l.k === S.who), kids = [ground], live = lines.filter(on);
      const many = (f, w, o) => d.names.forEach((_, k) => { const p = lines.filter(l => l.k === k && f(l)).map(drop).join(''); if (p) kids.push(sv('path', {d: p, fill: 'none', stroke: col(k), 'stroke-width': w, 'stroke-opacity': o})); });
      if (upto != null) { many(l => on(l) && l.c !== here, 1, .3); many(l => on(l) && l.c === here, 2.4, .95); }
      else if (!one) { if (S.who != null) many(l => l.k !== S.who, 1, .06); many(on, S.who == null ? 1.1 : 1.7, S.who == null ? .42 : .8); }
      else { many(l => l.c < S.unit && (S.who == null || l.k === S.who), 1, .1); live.forEach((l, j) => { const p = sv('path', {d: drop(l), fill: 'none', stroke: col(l.k), 'stroke-width': 2.6}); kids.push(p); if (fresh && !still()) { p.setAttribute('pathLength', 1); p.setAttribute('stroke-dasharray', 1); p.animate([{strokeDashoffset: 1}, {strokeDashoffset: 0}], {duration: 420, delay: Math.min(j * 30, 400), fill: 'backwards', easing: 'ease-in-out'}); } }); }
      kids.push(...names, sv('rect', {x: 0, y: 0, width: W, height: top, fill: 'var(--ground, #fff)'}));
      let last = -99;
      d.units.forEach(([a, b, t], i) => {
        const cur = here === i, l = x(a), w = Math.max(1.4, x(b) - l - 1.2);
        kids.push(sv('rect', {x: l + .6, y: top - (cur ? 16 : 10), width: w, height: cur ? 16 : 10, fill: cur ? 'var(--ink)' : '#c5c4d2'}));
        const label = d.unit_kind === 'chapters' ? t : `${i + 1}`, room = width(label, 13) + 12;
        if (l - last > room && Math.abs(l - (here == null ? -999 : x(d.units[here][0]))) > 30 && l + room < W) { kids.push(sv('text', {x: l, y: top - 17, 'font-size': 13, fill: 'var(--mid)'}, label)); last = l + (small ? 40 : 34); }
      });
      if (here != null) { const [a, b, t] = d.units[here]; kids.push(sv('text', {x: Math.max(24, Math.min(W - 26, x((a + b) / 2))), y: top - 21, 'text-anchor': 'middle', 'font-size': 17, 'font-weight': 700, fill: 'var(--ink)'}, t)); }
      d.names.map((_, i) => i).forEach(i => {
        const [a, b] = pos[i], n = live.filter(l => l.k === i).length, off = (one || S.who != null || upto != null) && !n && S.who !== i, f = small ? 13 : Math.min(17, 14 + rad[i] / 16);
        const g = press({}, `${d.names[i]}: ${d.mentions[i]} ხსენება`, () => ctx.set({who: S.who === i ? null : i, with: null}));
        g.append(sv('circle', {class: 'hit', cx: a, cy: b, r: Math.max(20, rad[i] + 5)}), sv('circle', {cx: a, cy: b, r: rad[i], fill: off ? '#fff' : col(i), stroke: col(i), 'stroke-width': S.who === i ? 6 : 1.6, 'stroke-opacity': off ? .6 : 1}),
          sv('text', {x: a, y: b + rad[i] + f + 2, 'text-anchor': 'middle', 'font-size': f, 'font-weight': 700, fill: 'var(--ink)', stroke: '#fff', 'stroke-width': 4, 'paint-order': 'stroke'}, d.names[i]));
        kids.push(hint(g, `${d.names[i]}: ${d.mentions[i]} ხსენება`));
      });
      d.units.forEach(([a, b, t], i) => { const r = sv('rect', {class: 'hit', x: x(a), y: 0, width: Math.max(2, x(b) - x(a)), height: top, style: 'cursor:pointer'}); r.addEventListener('click', () => ctx.set({unit: S.unit === i ? null : i})); kids.push(hint(r, headOf(d, a))); });
      svg.replaceChildren(...kids);
    }
    return {setup, draw, progress(t, S) { upto = t; draw(S); const at = Math.min(d.length - 1, t * d.length); return {where: headOf(d, at), say: `აქამდე ${num(d.places.filter(p => p[1] <= at).length)} ხსენება ${num(d.places.length)}-დან`}; }};
  },
};
const mixed = (a, b, t) => a + (b - a) * t;
/* The border of a group's ground: its rectangle with a slightly uneven edge, the same on both sides of a border. */
function edge([a, b, c, e], all) {
  const bend = (x, y) => [x + 7 * Math.sin(y / 23 + x / 61), y + 6 * Math.sin(x / 29 + y / 53)], p = [], s = 14;
  for (let x = a; x < c; x += s) p.push([x, b]); for (let y = b; y < e; y += s) p.push([c, y]); for (let x = c; x > a; x -= s) p.push([x, e]); for (let y = e; y > b; y -= s) p.push([a, y]);
  return 'M' + p.map(q => bend(...q).map(v => v.toFixed(1)).join(' ')).join('L') + 'Z';
}

export const matrix = {
  legend: () => [['fill', 'შემთხვევითზე მეტია'], ['line', 'შემთხვევითისგან არ განსხვავდება']],
  say(d, S) {
    if (S.who == null) return `${d.pairs.length} წყვილი დგას ერთ ${PARTS(d)}ში მაინც`;
    if (S.with == null) return `${d.names[S.who]} ${d.pairs.filter(p => p.slice(0, 2).includes(S.who)).length} პერსონაჟთან ერთად დგას`;
    const p = d.pairs.find(q => q.includes(S.who, 0) && [q[0], q[1]].includes(S.who) && [q[0], q[1]].includes(S.with));
    return p ? `${d.names[S.who]} და ${d.names[S.with]}: ${p[2]} ${PART(d)}, შემთხვევით მოსალოდნელი ${num(p[3], 1)}` : `${d.names[S.who]} და ${d.names[S.with]} ერთ ${PARTS(d)}ში არ დგას`;
  },
  table: d => [['ერთი', 'მეორე', 'ერთად', 'მოსალოდნელი', 'p'], d.pairs.map(p => [d.names[p[0]], d.names[p[1]], p[2], num(p[3], 1), num(p[4], 3)])],
  mount(box, ctx) {
    const {d, view} = ctx, svg = box.appendChild(sv('svg', {role: 'group', 'aria-label': 'ვინ ვისთან ერთად'})); let W, H;
    const setup = () => { W = box.clientWidth; H = box.clientHeight; };
    const mark = (x, y, s, sure, on) => sv('rect', {x: x - s / 2, y: y - s / 2, width: s, height: s, fill: sure ? on ? '#c1143a' : '#2f55d4' : '#fff', stroke: on ? '#c1143a' : '#2f55d4', 'stroke-width': 1.6});
    function draw(S) {
      const kids = [], most = d3.max(d.pairs, p => p[2]), least = S.least || 1, pairs = d.pairs.filter(p => p[2] >= least), n = d.names.length;
      if (W < 700) {                                      // one character at a time
        const who = S.who ?? 0, mine = pairs.filter(p => p[0] === who || p[1] === who).sort((a, b) => b[2] - a[2]), h = Math.min(46, (H - 60) / Math.max(1, mine.length)), big = Math.min(h * .9, 40);
        kids.push(sv('text', {x: 0, y: 24, 'font-size': 20, 'font-weight': 700, fill: 'var(--ink)'}, d.names[who]), sv('text', {x: 0, y: 44, 'font-size': 14, fill: 'var(--mid)'}, `ერთ ${PARTS(d)}ში დგას მათთან:`));
        mine.forEach((p, j) => { const o = p[0] === who ? p[1] : p[0], y = 60 + h * (j + .5), g = press({}, `${d.names[o]}: ${p[2]} ${PART(d)}`, () => ctx.set({who, with: S.with === o ? null : o})); g.append(sv('rect', {class: 'hit', x: 0, y: y - h / 2, width: W, height: h}), mark(24, y, Math.max(3, big * Math.sqrt(p[2] / most)), p[4] < .05, S.with === o), sv('text', {x: 56, y: y + 5, 'font-size': 15, 'font-weight': S.with === o ? 700 : 400, fill: 'var(--ink)'}, d.names[o]), sv('text', {x: W - 2, y: y + 5, 'text-anchor': 'end', 'font-size': 15, fill: 'var(--ink)'}, p[2])); kids.push(g); });
      } else {
        const left = d3.max(d.names, q => width(q, 15, 600)) + 14, s = Math.min((W - left - 60) / n, (H - 14) / n), x0 = Math.max(left, (W - s * n) / 2), f = Math.min(15, Math.max(13, s * .5));
        d.names.forEach((q, i) => {
          const on = S.who === i || S.with === i, y = 8 + s * (i + .5), g = press({}, `${q}: მხოლოდ მისი წყვილები`, () => ctx.set({who: S.who === i && S.with == null ? null : i, with: null}));
          g.append(sv('rect', {class: 'hit', x: x0 - left, y: y - s / 2, width: left, height: s}), sv('text', {x: x0 - 10, y: y + 5, 'text-anchor': 'end', 'font-size': f, 'font-weight': on ? 700 : 500, fill: on ? '#c1143a' : 'var(--ink)'}, q)); kids.push(g);
          kids.push(sv('text', {x: x0 + s * (i + .5) + 3, y: y + 5, 'font-size': 13, fill: 'var(--mid)'}, i < n - 1 ? cut(q, W - x0 - s * (i + .5) - 4, 13) : ''));
        });
        d.names.forEach((_, i) => { for (let j = 0; j < i; j++) kids.push(sv('rect', {x: x0 + s * j + 1, y: 8 + s * i + 1, width: s - 2, height: s - 2, fill: S.who === i || S.who === j ? '#fdeaee' : '#f0f3fa'})); });
        pairs.forEach(p => {
          const i = Math.max(p[0], p[1]), j = Math.min(p[0], p[1]), x = x0 + s * (j + .5), y = 8 + s * (i + .5), on = S.who != null && S.with != null && [i, j].includes(S.who) && [i, j].includes(S.with), t = `${d.names[j]} და ${d.names[i]}: ${p[2]} ${PART(d)}, მოსალოდნელი ${num(p[3], 1)}`;
          const g = press({}, t, () => ctx.set(on ? {who: null, with: null} : {who: j, with: i})), size = Math.max(3, (s - 4) * Math.sqrt(p[2] / most));
          g.append(sv('rect', {class: 'hit', x: x - s / 2, y: y - s / 2, width: s, height: s}), mark(x, y, size, p[4] < .05, on), size > 24 ? sv('text', {x, y: y + 5, 'text-anchor': 'middle', 'font-size': 13, 'font-weight': 600, fill: p[4] < .05 ? '#fff' : 'var(--ink)'}, p[2]) : ''); kids.push(hint(g, t));
        });
      }
      svg.replaceChildren(...kids);
    }
    return {setup, draw};
  },
};
