/* The same words in two texts. A shared place proves no borrowing, and the pictures give no direction. */
import {d3, sv, el, press, hint, num, width, cut, COLOURS, CLASS, marked, numbered, still} from './core.js';
const AGE = ['ძველი', 'კლასიკური', 'აღორძინება', 'XIX-XX'], INKS = ['#7a4bd0', '#0b8f6a', '#d9480f', '#0f7fc4'], ORDER = Object.keys(CLASS), DASH = {exact_quotation: null, near_quotation: null, paraphrase: '7 4', shared_expression: '1.5 4'}, WIDE = {exact_quotation: 3.4, near_quotation: 2, paraphrase: 2, shared_expression: 1.6};
const ages = d => [...new Set(d.texts.map(t => t.labels.period).filter(Boolean))].sort((a, b) => AGE.indexOf(a) - AGE.indexOf(b));
const paint = (d, view) => { const a = ages(d); return i => { const k = a.indexOf(d.texts[i].labels.period); return k < 0 ? '#3d4657' : view.colours?.[k] || INKS[Math.max(0, AGE.indexOf(a[k])) % INKS.length]; }; };
const chosen = (d, S) => d.passages.map((p, i) => [p, i]).filter(([p]) => (S.text == null || p.text === S.text) && (!S.kinds?.length || S.kinds.includes(p.class)));
const legend = (d, view) => { const a = ages(d), c = paint(d, view); return [...a.map(p => [c(d.texts.findIndex(t => t.labels.period === p)), p]), ...ORDER.filter(k => d.passages.some(p => p.class === k)).map(k => ['kind:' + k, CLASS[k]])]; };
const say = (d, S) => { const n = chosen(d, S); return S.text == null ? `${num(n.length)} ადგილი ${new Set(n.map(([p]) => p.text)).size} ტექსტთან` : `${d.texts[S.text].title}: ${num(n.length)} საერთო ადგილი`; };
const table = (d, S) => [['ადგილი', 'მეორე ტექსტი', 'სახე', 'საერთო სიტყვა'], chosen(d, S).map(([p]) => [`${num(100 * p.start / d.length, 1)}%`, d.texts[p.text].title, CLASS[p.class], p.shared])];

export function evidence(d, view, S, form, open) {
  const c = paint(d, view), list = open != null ? [[d.passages[open], open]] : S.text != null || S.kinds?.length ? chosen(d, S).sort((a, b) => ORDER.indexOf(a[0].class) - ORDER.indexOf(b[0].class) || b[0].score - a[0].score) : [];
  return list.flatMap(([p]) => [{place: [d.document, ...p.paragraphs[0]], head: d.title, colour: c(p.text), marks: p.marks.map(m => [...m, c(p.text), p.class])}, {place: [d.texts[p.text].document, p.from, p.to], head: `${d.texts[p.text].title}, ${CLASS[p.class].toLowerCase()}`, colour: c(p.text), marks: p.other_marks.map(m => [...m, c(p.text), p.class]), second: true}]);
}

export const lines = {
  legend, say, table, flows: true,                        // the text itself, so it has its own height
  mount(box, ctx) {
    const {d, view} = ctx, c = paint(d, view), rail = box.appendChild(sv('svg', {class: 'rail', role: 'group', 'aria-label': 'ადგილი ტექსტში'})), list = box.appendChild(el('div', {class: 'echo-list'})); let shown = [], limit = 12, last = null, S0;
    box.classList.add('echo'); let groups;
    const setup = () => {};
    function draw(S) {
      S0 = S; const k = JSON.stringify([S.text, S.kinds]); if (k !== last) { limit = 12; last = k; }
      groups = d3.rollups(chosen(d, S), v => v, ([p]) => p.paragraphs[0][0]); fill(); marks();
    }
    async function fill() {
      const mine = groups.slice(0, limit), tag = last + limit; list.dataset.tag = tag;
      const wanted = mine.flatMap(([, v]) => [[d.document, ...v[0][0].paragraphs[0]], ...v.map(([p]) => [d.texts[p.text].document, p.from, p.to])]), got = await ctx.passages(wanted); if (list.dataset.tag !== tag) return;
      shown = mine.map(([start, v]) => {
        const at = [d.document, ...v[0][0].paragraphs[0]], q = got(at), seen = new Set(), here = v.filter(([, i]) => !seen.has(i) && seen.add(i)).sort((a, b) => ORDER.indexOf(a[0].class) - ORDER.indexOf(b[0].class));
        const [no, skip] = numbered(q?.text), art = el('article', {'data-at': start}), other = el('div', {class: 'other'}), all = here.flatMap(([p, i]) => p.marks.map(m => [...m, c(p.text), p.class, () => { const o = other.querySelector(`[data-i="${i}"]`); o.open = true; o.querySelector('summary').focus({preventScroll: innerWidth > 860}); }]));
        const best = d3.rollups(all, x => x[0], m => m[0]).map(x => x[1]);
        const unit = d.units.findLast?.(u => u[0] <= start);
        other.append(...here.map(([p, i], j) => { const o = got([d.texts[p.text].document, p.from, p.to]); return el('details', {'data-i': i, open: !j, style: `--c:${c(p.text)}`}, el('summary', {}, el('b', {}, d.texts[p.text].title), ' ', el('span', {}, CLASS[p.class].toLowerCase())), el('p', {}, o?.text ? marked(o.text, o.from, p.other_marks.map(m => [...m, c(p.text), p.class])) : 'უფლებების ჩანაწერი ჩვენებას არ უშვებს')); }));
        art.append(el('div', {class: 'main'}, el('small', {}, [no && `სტროფი ${no}`, unit && `თავი ${unit[2]}`].filter(Boolean).join(', ') || `${num(100 * start / d.length, 1)}%`), q?.text ? marked(q.text.slice(skip), q.from + skip, best) : 'უფლებების ჩანაწერი ჩვენებას არ უშვებს'), other); return art;
      });
      const left = groups.length - limit;
      list.replaceChildren(...shown, left > 0 ? el('button', {type: 'button', class: 'more', onclick: () => { limit += 24; fill(); }}, `კიდევ ${Math.min(24, left)} ადგილი, დარჩენილია ${left}`) : shown.length ? '' : el('p', {}, 'ამ არჩევანით საერთო ადგილი არ არის.')); ctx.grown?.();
    }
    function marks() {
      const W = rail.clientWidth || 60, H = rail.clientHeight || 600, y = at => 5 + (H - 10) * at / d.length, kids = [sv('path', {d: `M3 0V${H}`, stroke: '#cfd3de', 'stroke-width': 2})];
      groups.forEach(([start, v], j) => { const g = press({}, `ადგილი ${num(100 * start / d.length, 1)}%, ${v.length} კავშირი`, async () => { if (j >= limit) { limit = j + 6; await fill(); } list.children[j]?.scrollIntoView({behavior: still() ? 'instant' : 'smooth', block: 'start'}); }); g.append(sv('rect', {class: 'hit', x: 0, y: y(start) - 6, width: W, height: 12}), ...v.slice(0, 6).map(([p], k) => sv('rect', {x: 6 + k * 8, y: y(start) - 2, width: 7, height: 4, fill: c(p.text)}))); kids.push(g); });
      rail.replaceChildren(...kids);
    }
    return {setup, draw};
  },
};

export const bridges = {
  legend, say, table, keys: 'texts',
  mount(box, ctx) {
    const {d, view} = ctx, c = paint(d, view), svg = box.appendChild(sv('svg', {role: 'group', 'aria-label': 'ხაზები მთავარი ტექსტიდან სხვა ტექსტებამდე'})); let W, H, upto = null;
    const setup = () => { W = box.clientWidth; H = box.clientHeight; };
    function draw(S) {
      const small = W < 700, x0 = small ? 8 : 40, f = small ? 13 : 15, right = small ? 128 : Math.min(300, W * .26), x1 = W - right, kids = [], a = ages(d), order = d3.range(d.texts.length).sort((p, q) => a.indexOf(d.texts[p].labels.period) - a.indexOf(d.texts[q].labels.period) || q - p), gap = 3, need = d3.sum(d.texts, t => Math.sqrt(t.length)), least = small ? 17 : 19;
      const room = H - 34 - gap * order.length, free = Math.max(0, room - least * order.length), h = i => least + free * Math.sqrt(d.texts[i].length) / need, top = []; let at = 26; order.forEach(i => { top[i] = at; at += h(i) + gap; });
      const y = p => 26 + (H - 34) * p / d.length, show = chosen(d, S), on = new Set(show.map(q => q[1]));
      kids.push(sv('text', {x: x0, y: 16, 'font-size': f, 'font-weight': 700, fill: 'var(--ink)'}, cut(d.title, x1 - x0, f, 700)), sv('rect', {x: x0, y: 26, width: 12, height: H - 34, fill: 'var(--ink)'}));
      if (d.units.length && !small) { let last = -20; d.units.forEach(([s, , t], i) => { if (y(s) - last > 26) { kids.push(sv('text', {x: x0 - 6, y: y(s) + 5, 'text-anchor': 'end', 'font-size': 13, fill: 'var(--mid)'}, i + 1)); last = y(s); } }); }
      const draws = d.passages.map((p, i) => ({p, i, live: on.has(i) && (upto == null || p.start <= upto * d.length)})).sort((q, r) => q.live - r.live);
      for (const {p, i, live} of draws) {
        const ya = y(p.start), yb = top[p.text] + h(p.text) * p.from / d.texts[p.text].length, m = (x0 + x1) / 2, path = `M${x0 + 12} ${ya}C${m} ${ya} ${m} ${yb} ${x1} ${yb}`, sel = ctx.open === i;
        if (!live) { if (upto == null) kids.push(sv('path', {d: path, fill: 'none', stroke: '#8b909c', 'stroke-opacity': .16, 'stroke-width': 1})); continue; }
        const t = `${d.texts[p.text].title}: ${CLASS[p.class].toLowerCase()}, ${p.shared} საერთო სიტყვა`, g = press({}, t, () => ctx.openPassage(i));
        g.append(sv('path', {d: path, fill: 'none', stroke: '#fff', 'stroke-opacity': 0, 'stroke-width': 11}), sv('path', {d: path, fill: 'none', stroke: c(p.text), 'stroke-opacity': sel ? 1 : show.length > 150 ? .5 : .74, 'stroke-width': WIDE[p.class] + (sel ? 3 : 0), 'stroke-dasharray': DASH[p.class], 'stroke-linecap': p.class === 'shared_expression' ? 'round' : null})); kids.push(hint(g, t));
      }
      order.forEach(i => { const n = show.filter(([p]) => p.text === i).length, sel = S.text === i, g = press({}, `${d.texts[i].title}: ${n} ადგილი`, () => ctx.set({text: sel ? null : i})), off = !n; g.append(sv('rect', {class: 'hit', x: x1, y: top[i] - 1, width: right, height: h(i) + 2}), sv('rect', {x: x1, y: top[i], width: sel ? 14 : 8, height: h(i), fill: c(i), 'fill-opacity': off ? .3 : 1}), sv('text', {x: x1 + 19, y: top[i] + h(i) / 2 + 5, 'font-size': f, 'font-weight': sel ? 700 : 400, fill: off ? 'var(--mid)' : 'var(--ink)'}, cut(`${d.texts[i].title}${n ? ' ' + n : ''}`, right - 22, f, sel ? 700 : 400))); kids.push(hint(g, `${d.texts[i].title}: ${n} ადგილი`)); });
      svg.replaceChildren(...kids);
    }
    return {setup, draw, progress(t, S) { upto = t; draw(S); const u = d.units.findLast?.(q => q[0] <= t * d.length); return {where: u ? `თავი ${u[2]}` : `${num(100 * t)}%`, say: `აქამდე ${num(d.passages.filter(p => p.start <= t * d.length).length)} საერთო ადგილი ${num(d.passages.length)}-დან`}; }};
  },
};
