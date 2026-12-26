/* A picture of stored results, and the explorer around it. Nothing here counts anew. */
import {el, sv, hush, table as grid, num, marked, numbered, CLASS} from './core.js';
import * as characters from './form-characters.js';
import * as style from './form-style.js';
import * as words from './form-words.js';
import * as echoes from './form-echoes.js';
import {levels} from './form-levels.js';
export const FAMILY = {characters: {...characters, levels}, style, words, echoes};
const drawerOf = (got, form) => FAMILY[got.family][form];

/* The state of a view with everything the catalogue gives by default. */
export const whole = (catalogue, form, state) => Object.fromEntries(catalogue.forms[form].controls.map(c => [c.name, state?.[c.name] ?? (c.default === 'period' ? null : c.default ?? null)]));

function keyOf(items) {
  return items.map(([a, b, c]) => {
    if (a === 'ramp' || a === 'near') return el('span', {}, b, el('i', {'aria-hidden': 'true', style: `width:74px;background:linear-gradient(90deg,${a === 'ramp' ? '#52cbe8,#3f74ee 40%,#8a4fe0 70%,#f03a8c' : '#1f3fae,#e9eefc'})`}), c);
    if (a === 'same' || a === 'like') return el('span', {class: 'twin-key'}, el('mark', {class: a, style: '--c:#1b1d28'}, 'სიტყვა'), b);
    if (a === 'fill' || a === 'line') return el('span', {}, sv('svg', {width: 15, height: 15, 'aria-hidden': 'true'}, sv('rect', {x: 1, y: 1, width: 13, height: 13, fill: a === 'fill' ? '#2f55d4' : '#fff', stroke: '#2f55d4', 'stroke-width': 1.8})), b);
    if (a === 'size') return el('span', {}, sv('svg', {width: 30, height: 18, 'aria-hidden': 'true'}, sv('circle', {cx: 5, cy: 9, r: 3.5, fill: '#5a5f70'}), sv('circle', {cx: 20, cy: 9, r: 8, fill: '#5a5f70'})), b);
    if (a === 'bar') return el('span', {}, sv('svg', {width: 24, height: 6, 'aria-hidden': 'true'}, sv('rect', {width: 24, height: 3, y: 2, fill: '#1b1d28'})), b);
    if (a.startsWith('kind:')) { const k = a.slice(5), dash = {paraphrase: '7 4', shared_expression: '1.5 4'}[k]; return el('span', {}, sv('svg', {width: 30, height: 8, 'aria-hidden': 'true'}, sv('path', {d: 'M1 4H29', stroke: '#1b1d28', 'stroke-width': k === 'exact_quotation' ? 4 : 2, 'stroke-dasharray': dash})), b); }
    return el('span', {}, el('i', {'aria-hidden': 'true', style: `--c:${a}`}), b);
  });
}

/* One picture. press(patch): the reader chose something in it. */
export function picture(box, {got, view, form = view.form, state, passages, catalogue, press}) {
  const F = drawerOf(got, form), tall = F.flows || F.own, d = got.data, ctx = {d, view, passages, now: () => S, set: patch => press?.(patch)};
  const key = el('div', {class: 'key'}), stage = el('div', {class: 'stage', tabindex: F.flows ? null : -1}), line = el('p', {class: 'sentence', 'aria-live': 'polite'}), root = el('div', {class: 'pic' + (F.flows ? ' flow' : '')}, key, stage, F.flows ? '' : line);
  if (F.flows) root.insertBefore(line, stage);
  box.replaceChildren(root);
  let S = whole(catalogue, form, state), size = '', made = F.mount(stage, ctx), dead = false;
  const tell = () => { key.replaceChildren(...keyOf(F.legend?.(d, view, S) ?? [])); line.textContent = F.say(d, S); };
  const draw = fresh => { if (dead || !stage.clientWidth || !tall && stage.clientHeight < 80) return; const now = `${stage.clientWidth}x${tall ? 0 : stage.clientHeight}`; if (now !== size) { size = now; made.setup(); } const had = document.activeElement, label = stage.contains(had) && had.getAttribute('aria-label'); made.draw(S, fresh); if (label && !stage.contains(document.activeElement)) stage.querySelector(`[aria-label="${CSS.escape(label)}"]`)?.focus({preventScroll: true}); };
  tell();
  const watch = new ResizeObserver(() => { const now = `${stage.clientWidth}x${tall ? 0 : stage.clientHeight}`; if (now !== size) draw(); });
  watch.observe(stage); draw(); document.fonts?.ready.then(() => { size = ''; draw(); });
  stage.addEventListener('keydown', e => {
    if (made.key?.(e, S)) { hush(); e.preventDefault(); e.stopPropagation(); return; }
    if (e.key === 'Escape') { hush(); press?.(Object.fromEntries(catalogue.forms[form].controls.filter(c => c.role === 'filter' && c.kind === 'one').map(c => [c.name, null]))); return; }
    const n = F.keys && (d[F.keys]?.length ?? 0), go = {ArrowRight: 1, ArrowLeft: -1}[e.key]; if (!n || !go) return;
    const name = F.keys === 'units' ? 'unit' : 'text', now = S[name]; e.preventDefault(); press?.({[name]: now == null ? (go > 0 ? 0 : n - 1) : (now + go + n) % n});
  });
  return {
    root, stage, get state() { return S; },
    set(state) { const next = whole(catalogue, form, state), same = JSON.stringify(next) === JSON.stringify(S); S = next; if (!same) { tell(); draw(true); } },
    progress: made.progress ? t => { if (stage.clientHeight < 80) return ''; if (!size) draw(); const x = made.progress(t, S); line.textContent = x.say; return x.where; } : null,
    destroy() { dead = true; watch.disconnect(); hush(); },
  };
}

/* The passages behind what is chosen now. */
export async function proof(box, {got, view, form, state, passages, link}) {
  const F = FAMILY[got.family], list = F.evidence?.(got.data, view, state, form) ?? null, tag = String(Math.random()); box.dataset.tag = tag;
  if (!list) { box.replaceChildren(el('p', {}, 'ეს სურათი მთელ ტექსტებს ადარებს, ამიტომ ცალკე ადგილი არ აქვს. აირჩიეთ სიტყვა ან ტექსტი და ნახავთ მის რიცხვებს.')); return 0; }
  let n = 8;
  const show = async () => {
    const part = list.slice(0, n), got_ = await passages(part.map(p => p.place)); if (box.dataset.tag !== tag) return;
    box.replaceChildren(...part.map(p => { const q = got_(p.place), [no, skip] = numbered(q?.text); return el('article', {class: p.second ? 'second' : null, style: `--c:${p.colour}`}, el('small', {}, [p.head, no && `სტროფი ${no}`].filter(Boolean).join(', '), p.head ? '' : q?.title), el('p', {}, q?.text ? marked(q.text.slice(skip), q.from + skip, p.marks) : 'უფლებების ჩანაწერი ჩვენებას არ უშვებს'), link ? el('a', {href: link(p.place)}, 'ტექსტში ნახვა') : ''); }),
      list.length > n ? el('button', {type: 'button', class: 'more', onclick: () => { n += 16; show(); }}, `კიდევ, დარჩენილია ${list.length - n}`) : list.length ? '' : el('p', {}, got.family === 'echoes' ? 'დააჭირეთ ხაზს ან ტექსტს და აქ ორივე ადგილი გაიხსნება.' : 'ამ არჩევანით ტექსტში ადგილი არ არის.'));
  };
  await show(); return list.length;
}

/* What must be known before the picture is believed. */
export function method(got, form, catalogue, runLink) {
  const a = got.about, f = catalogue.forms[form];
  return el('details', {}, el('summary', {}, 'როგორ დაითვალა და რას ვერ აჩვენებს'), el('p', {}, el('b', {}, 'რა ჩანს: '), f.shows, '. ', el('b', {}, 'რა არ ჩანს: '), f.hides, '.'), el('p', {}, el('b', {}, 'როგორ იკითხება: '), Object.entries(f.encodings).map(([k, v]) => `${k}: ${v}`).join('; '), `. ${f.scale}.`),
    el('p', {}, a.limits), a.warnings.length || a.derived.length ? el('ul', {}, [...a.warnings, ...a.derived].map(w => el('li', {}, w))) : '',
    el('p', {}, `${num(a.texts)} ტექსტი${a.words ? `, ${num(a.words)} სიტყვა` : ''}. ${a.editions_unknown ? `გამოცემა უცნობია ${a.editions_unknown === a.texts ? 'ყველასთვის' : `${a.editions_unknown} ტექსტისთვის`}. ` : ''}მეთოდი: ${a.name}, ${a.method}. ანალიზი ${got.runs.map(r => '№' + r).join(', ')}.`, runLink ? [' ', runLink] : ''));
}

const NAMED = {names: (d, v) => d.names[v], units: (d, v) => d.unit_kind === 'parts' ? `${v + 1}-ე მეათედი` : d.units[v][2], texts: (d, v) => d.texts[v].title, words: (d, v) => d.words[v].word ?? d.words[v]};
const LABEL = {period: 'პერიოდი', stage: 'ენის პერიოდი', author: 'ავტორი', genre: 'ჟანრი', work: 'ნაწარმოები'};
export function control(c, got, state, change) {
  const d = got.data, options = c.values?.length ? c.values : c.source === 'labels' ? [...new Set(d.texts.flatMap(t => Object.keys(t.labels)))].map(k => [k, LABEL[k] ?? k]) : c.source === 'parts' ? words.parts(d, state).map(p => [p.name, p.name]) : NAMED[c.source] ? (d[c.source] ?? []).map((_, i) => [i, NAMED[c.source](d, i)]) : [], v = state[c.name];
  if (c.kind === 'place') return null;
  if (c.kind === 'number') return el('label', {}, c.label, el('input', {type: 'number', min: c.low, max: c.high, value: v ?? c.default, onchange: e => { const x = Math.round(+e.target.value); change({[c.name]: Math.min(c.high, Math.max(c.low, x || c.low))}); }}));
  if (!options.length) return null;
  if (c.kind === 'many') { const on = new Set(v ?? []); return el('div', {class: 'lab', role: 'group', 'aria-label': c.label}, el('span', {}, c.label), el('span', {class: 'set'}, options.map(([k, t]) => el('button', {type: 'button', 'aria-pressed': String(on.has(k)), onclick: () => { on.has(k) ? on.delete(k) : on.add(k); change({[c.name]: on.size ? [...on] : null}); }}, t)))); }
  const long = c.source === 'texts' || c.source === 'words' || c.source === 'names' ? [...options].sort((a, b) => a[1].localeCompare(b[1], 'ka')) : options, std = c.source === 'labels' ? words.groupBy(d, state) : c.default ?? null, now = v ?? std, blank = std == null;
  const s = el('select', {onchange: e => { const i = e.target.selectedIndex - blank; change({[c.name]: i < 0 ? null : long[i][0], ...(c.name === 'unit' && state.stanza != null ? {stanza: null} : {})}); }}, blank       /* another chapter leaves the stanza */ ? el('option', {}, 'ყველა') : '', long.map(([, t]) => el('option', {}, t))); s.selectedIndex = long.findIndex(([k]) => k === now) + blank;
  return el('label', {}, c.label, s);
}

/* The picture, its controls, the passages, the method and the table. */
export function explorer(box, {got, view, catalogue, passages, link, runLink, changed, actions, level = 'h3', name = ''}) {
  let form = view.form, S = whole(catalogue, form, view.state), pic;
  const root = el('div', {class: 'v'}); box.replaceChildren(root);
  const tabs = el('div', {class: 'tabs-v', role: 'group', 'aria-label': 'ხედი'}), turn = el('div', {class: 'turn'}), hold = el('div', {class: 'hold'}), list = el('div', {class: 'proof'}), side = el('aside', {class: 'side', tabindex: 0, 'aria-label': `ადგილები ტექსტში${name && ', ' + name}`}, el(level, {}, 'ადგილები ტექსტში'), list), area = el('div', {class: 'explore'}, hold, side), below = el('div', {class: 'below'});
  root.append(tabs, turn, area, below);
  const press = patch => { S = {...S, ...patch}; update(); };
  function controls() {
    const had = turn.contains(document.activeElement) && document.activeElement.closest('label,.lab')?.firstChild.textContent;
    turn.replaceChildren(...[['filter', 'რა ჩანს'], ['look', 'როგორ ჩანს']].map(([role, name]) => { const list = catalogue.forms[form].controls.filter(c => c.role === role).map(c => control(c, got, S, press)).filter(Boolean); return list.length ? el('fieldset', {'aria-label': name}, list) : ''; }), anything() ? el('button', {type: 'button', class: 'under', onclick: () => press(Object.fromEntries(Object.keys(S).map(k => [k, null])))}, 'არჩევანის მოხსნა') : '');
    if (had) [...turn.querySelectorAll('label,.lab')].find(l => l.firstChild.textContent === had)?.querySelector('select,input,button')?.focus({preventScroll: true});
  }
  const anything = () => catalogue.forms[form].controls.some(c => S[c.name] != null && S[c.name] !== c.default);
  const rows = () => { const [h, r] = FAMILY[got.family][form].table(got.data, S); return el('details', {}, el('summary', {}, 'რიცხვები ცხრილად'), el('div', {class: 'v-scroll', tabindex: 0, role: 'region', 'aria-label': 'ცხრილი'}, grid(h, r))); };
  function update(first) {
    controls(); if (!first) pic.set(S); proof(list, {got, view, form, state: S, passages, link});
    const openNow = below.children[1]?.open; below.replaceChildren(method(got, form, catalogue, runLink), rows()); below.children[1].open = !!openNow; changed?.({form, state: S});
  }
  function mount() {
    pic?.destroy(); const flows = FAMILY[got.family][form].flows, own = flows || FAMILY[got.family][form].own; area.classList.toggle('wide', !!own); area.classList.toggle('grows', !!flows); area.classList.toggle('own', !!own); side.hidden = !!own;
    tabs.replaceChildren(...got.forms.map(f => el('button', {type: 'button', 'aria-pressed': String(f === form), onclick: () => { if (f === form) return; form = f; const keep = S; S = whole(catalogue, form, keep); mount(); tabs.querySelector('[aria-pressed=true]').focus(); }}, catalogue.forms[f].name)));
    pic = picture(hold, {got, view, form, state: S, passages, catalogue, press}); update(true);
  }
  mount(); if (actions) root.append(el('div', {class: 'do'}, actions(() => ({...view, form, state: Object.fromEntries(Object.entries(S).filter(([, v]) => v != null))}), {picture: () => pic.root, rows: () => FAMILY[got.family][form].table(got.data, S)})));
  return {get form() { return form; }, get state() { return S; }, set: press, destroy: () => pic.destroy()};
}
