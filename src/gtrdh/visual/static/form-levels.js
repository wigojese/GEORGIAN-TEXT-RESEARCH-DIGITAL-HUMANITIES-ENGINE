/* One text at three distances: every paragraph as a cell, one chapter with names, one paragraph as words. What is shown changes with the distance. */
import {d3, el, hint, inked, num, mix, mover, cut, marked, numbered, tint, TIME} from './core.js';
import {groupsOf, chapterOf, headOf, PART, PARTS} from './form-characters.js';
const EMPTY = '#dfe3ef';
const landsOf = (d, view) => groupsOf(d, view).map(g => ({...g, colour: inked(g.colour)}));       // white names stand on these
const cellsOf = d => { const at = new Map(d.paragraphs.map((p, k) => [p[0], k])), who = d3.rollup(d.places, v => [...new Set(v.map(p => p[0]))], p => p[3]), n = []; return d.everything.map(([a, b]) => { const c = chapterOf(d, a), k = at.get(a) ?? null; n[c] = (n[c] ?? -1) + 1; return {a, b, c, k, j: n[c], who: k == null ? [] : who.get(k) ?? []}; }); };

export const levels = {
  keeps: S => S.unit != null && S.who == null || S.stanza != null,      // moving between distances is not a question about passages
  legend: (d, view) => { const g = landsOf(d, view); return [...(g.length > 1 ? g.map(x => [x.colour, x.name]) : []), [EMPTY, 'სახელი არ წერია']]; },
  say(d, S) {
    if (S.stanza != null) { const [a, b] = d.paragraphs[S.stanza], who = [...new Set(d.places.filter(p => p[3] === S.stanza).map(p => d.names[p[0]]))]; return `${headOf(d, a)}, ${num(100 * a / d.length, 1)}% ტექსტის დასაწყისიდან: ${who.join(', ')}`; }
    const inside = d.everything.filter(p => S.unit == null || chapterOf(d, p[0]) === S.unit).length, with_ = new Set(d.places.filter(p => (S.unit == null || chapterOf(d, p[1]) === S.unit) && (S.who == null || p[0] === S.who)).map(p => p[3])).size;
    return `${S.unit == null ? 'მთელი ტექსტი' : headOf(d, d.units[S.unit][0])}: ${num(inside)} ${PARTS(d)}იდან ${S.who == null ? 'სახელი წერია' : d.names[S.who] + ' ნახსენებია'} ${num(with_)}-ში`;
  },
  table: d => { const cells = cellsOf(d); return [['თავი', PART(d), 'სახელით', 'ყველაზე ხშირად'], d.units.map(([, , t], c) => { const mine = cells.filter(x => x.c === c), n = d3.rollups(mine.flatMap(x => x.who), v => v.length, w => w).sort((p, q) => q[1] - p[1]); return [d.unit_kind === 'chapters' ? t : `${c + 1}`, mine.length, mine.filter(x => x.who.length).length, n.slice(0, 3).map(([w, k]) => `${d.names[w]} ${k}`).join(', ')]; })]; },
  mount(box, ctx) {
    const {d, view} = ctx, G = landsOf(d, view), col = d.names.map((_, i) => G.find(g => g.who.includes(i)).colour), cells = cellsOf(d), by = d3.group(cells, c => c.c), N = d.units.length, move = mover();
    const cv = box.appendChild(el('canvas', {'aria-hidden': 'true'})), over = box.appendChild(el('div', {class: 'over'})), c = cv.getContext('2d'); let W, H, small, now = null, S0 = {}, hot = [];
    const title = u => d.unit_kind === 'chapters' ? d.units[u][2] : `${u + 1}`, crumbTop = 44, strip = 52;
    function setup() { W = box.clientWidth; H = box.clientHeight; small = W < 700; const q = Math.min(2, devicePixelRatio || 1); cv.width = W * q; cv.height = H * q; c.setTransform(q, 0, 0, q, 0, 0); now = null; }
    /* where every cell stands at each distance: [x, y, width, height, alpha] */
    function far() {
      const rows = small ? 3 : 1, per = Math.ceil(N / rows), cw = W / per, rh = H / rows, out = [];
      for (let r = 0; r < rows; r++) { const most = d3.max(d3.range(r * per, Math.min(N, (r + 1) * per)), u => by.get(u)?.length ?? 0), h = Math.min(small ? 5 : 16, (rh - (small ? 24 : 32)) / most); for (let u = r * per; u < Math.min(N, (r + 1) * per); u++) for (const x of by.get(u) ?? []) out[cells.indexOf(x)] = [cw * (u - r * per), rh * r + (small ? 20 : 26) + h * x.j, cw - (small ? 1 : 2), Math.max(1, h - (h > 3 ? 1 : .3)), 1]; }
      return {out, cw, rh, per, rows};
    }
    const band = x => [W * x.a / d.length, strip, Math.max(.6, W * (x.b - x.a) / d.length), 9, 1];
    function grid(n, top) { let best = [1, 1, 1]; const h = H - top - 4; for (let cols = 1; cols <= (small ? 4 : 12); cols++) { const rows = Math.ceil(n / cols), cw = W / cols, rh = h / rows, s = Math.min(cw / 2.1, rh); if (s > best[0]) best = [s, cols, rows]; } const [, cols, rows] = best; return {cols, rows, cw: W / cols, rh: Math.min(h / rows, 96)}; }
    function place(S) {
      if (S.unit == null) return far().out;
      const mine = by.get(S.unit) ?? [], g = grid(mine.length, 84), one = S.stanza != null;
      return cells.map(x => { if (x.c !== S.unit) return band(x); if (!one) return [g.cw * (x.j % g.cols), 84 + g.rh * Math.floor(x.j / g.cols), g.cw - 3, g.rh - 3, 1]; const w = W / mine.length; return [w * x.j, 74, Math.max(1, w - 1), 16, 1]; });
    }
    function paint(at, S) {
      c.clearRect(0, 0, W, H);
      cells.forEach((x, i) => {
        const [l, t, w, h, a] = at[i]; if (!a) return; c.globalAlpha = a; const seen = S.who == null || x.who.includes(S.who), who = S.who != null && seen ? [S.who] : x.who;
        if (!who.length) { c.fillStyle = EMPTY; c.fillRect(l, t, w, h); return; }
        const quiet = S.unit != null && x.c !== S.unit;                                   // on the strip the rest of the text stays pale
        who.forEach((k, j) => { c.fillStyle = seen ? quiet ? tint(col[k], .45) : col[k] : tint(col[k], .78); c.fillRect(l + w * j / who.length, t, w / who.length + .3, h); });
      });
      c.globalAlpha = 1;
      if (S.stanza != null) { const i = cells.findIndex(x => x.k === S.stanza); if (i >= 0) { const [l, t, w, h] = at[i]; c.strokeStyle = '#1b1d28'; c.lineWidth = 3; c.strokeRect(l - 1, t - 2, Math.max(4, w + 2), h + 4); } }
      if (S.unit != null) { const [a, b] = d.units[S.unit]; c.strokeStyle = '#1b1d28'; c.lineWidth = 2; c.strokeRect(W * a / d.length, strip - 3, Math.max(4, W * (b - a) / d.length), 15); }
    }
    const crumbs = S => el('nav', {class: 'crumbs', 'aria-label': 'სიღრმე'}, el('button', {type: 'button', 'aria-current': S.unit == null ? 'true' : null, onclick: () => ctx.set({unit: null, stanza: null})}, 'მთელი ტექსტი'), S.unit != null ? el('button', {type: 'button', 'aria-current': S.stanza == null ? 'true' : null, onclick: () => ctx.set({stanza: null})}, headOf(d, d.units[S.unit][0])) : '', S.stanza != null ? el('b', {class: 'at', 'aria-current': 'true'}, PART(d)) : '',
      S.unit != null ? el('span', {class: 'go'}, el('button', {type: 'button', 'aria-label': 'წინა', onclick: () => next(-1)}, 'წინა'), el('button', {type: 'button', 'aria-label': 'შემდეგი', onclick: () => next(1)}, 'შემდეგი')) : '');
    const next = s => { const S = S0; if (S.stanza != null) { const list = cells.filter(x => x.k != null && (S.who == null || x.who.includes(S.who))), i = list.findIndex(x => x.k === S.stanza), x = list[(i + s + list.length) % list.length]; ctx.set({unit: x.c, stanza: x.k}); } else ctx.set({unit: ((S.unit ?? (s > 0 ? -1 : 0)) + s + N) % N, stanza: null}); };
    async function words(S) {
      const x = cells.find(q => q.k === S.stanza), hold = el('div', {class: 'close-up'}); over.append(hold); const got = (await ctx.passages([[d.document, x.a, x.b]]))([d.document, x.a, x.b]); if (!hold.isConnected) return;
      const [no, skip] = numbered(got?.text), marks = d.places.filter(p => p[3] === S.stanza).map(p => [p[1], p[2], col[p[0]]]);
      hold.append(el('small', {}, [headOf(d, x.a), no && `სტროფი ${no}`].filter(Boolean).join(', ')), el('p', {class: 'big-text'}, got?.text ? marked(got.text.slice(skip), got.from + skip, marks) : 'უფლებების ჩანაწერი ჩვენებას არ უშვებს'),
        el('div', {class: 'whose'}, x.who.map(k => el('button', {type: 'button', style: `--c:${col[k]}`, 'aria-pressed': String(S.who === k), onclick: () => ctx.set({who: S.who === k ? null : k})}, el('i'), d.names[k], el('span', {}, ` ${d.mentions[k]}`)))));
      // a stanza that almost fits is set a little smaller, so that a finger moves the page and not a box inside it
      const p = hold.querySelector('.big-text'); for (let f = parseFloat(getComputedStyle(p).fontSize); f > 16 && hold.scrollHeight > hold.clientHeight; f--) p.style.fontSize = f - 1 + 'px';
      if (hold.scrollHeight > hold.clientHeight) { hold.tabIndex = 0; hold.setAttribute('role', 'group'); hold.setAttribute('aria-label', 'სტროფის ტექსტი'); }
    }
    function draw(S) {
      if (S.stanza != null) S = {...S, unit: chapterOf(d, d.paragraphs[S.stanza][0])};
      S0 = S; const to = place(S), from = now ?? to; over.replaceChildren(); if (!view.bare && S.unit != null) over.append(crumbs(S)); hot = [];
      move(now ? TIME.change : 0, t => { now = to.map((q, i) => q.map((v, k) => mix(from[i][k], v, t))); paint(now, S); }, () => { now = to; paint(to, S); });
      if (S.unit == null) {
        const {cw, rh, per, rows} = far(); let last = -99;
        d.units.forEach((u, i) => { const l = cw * (i % per), y = rh * Math.floor(i / per), show = l - last > (small ? 34 : 38) || l < last; if (show) last = l; const b = el('button', {type: 'button', class: 'col', style: `left:${l}px;top:${y}px;width:${cw}px;height:${rh - 4}px`, 'aria-label': headOf(d, u[0]), onclick: () => ctx.set({unit: i, stanza: null})}, show ? el('span', {}, title(i)) : ''); hint(b, headOf(d, u[0])); over.append(b); });
      } else if (S.stanza == null) {
        const mine = by.get(S.unit) ?? [];
        mine.forEach(x => { const [l, y, w, h] = to[cells.indexOf(x)]; if (x.k == null) return; const names = x.who.map(k => d.names[k]).join(', '), room = h > 26 && w > 64; const b = el('button', {type: 'button', class: 'cell', style: `left:${l}px;top:${y}px;width:${w}px;height:${h}px`, 'aria-label': `${names}, ${PART(d)} ${x.j + 1}`, onclick: () => ctx.set({stanza: x.k})}, room ? cut(names, w - 14, small ? 13 : 15, 600) : ''); hint(b, names); over.append(b); });
      } else words(S);
    }
    return {setup, draw, key(e, S) {
      const s = {ArrowRight: 1, ArrowLeft: -1}[e.key]; if (s) { next(s); return true; }
      if (e.key === 'Escape' && (S.unit != null || S.stanza != null)) { ctx.set(S.stanza != null ? {stanza: null} : {unit: null}); return true; }
    }};
  },
};
