/* The studio, the stories and the saved work inside the research pages. `app` holds what the page already has: names, requests, routes. */
import {el, num} from './core.js';
import {explorer} from './view.js';
import {editor} from './editor.js';
import {save as asFile, csv, vector, raster} from './export.js';
import {story} from './story.js';
let running = null, visit = 0;
/* A picture is measured, so it is drawn once its box stands on the page. */
const placed = (box, f) => { const mine = visit, look = () => { if (mine !== visit) return; box.isConnected ? f() : requestAnimationFrame(look); }; requestAnimationFrame(look); };
export const leave = () => { visit++; running?.destroy(); running = null; document.body.classList.remove('telling'); };

/* Passages come in one request for a group and stay in memory while the page is open. */
const seen = new Map();
const passagesFrom = app => async wanted => {
  const key = p => p.join(':'), ask = wanted.filter(p => !seen.has(key(p))), once = [...new Map(ask.map(p => [key(p), p])).values()];
  for (let i = 0; i < once.length; i += 400) for (const x of await app.post('visual/passages', {places: once.slice(i, i + 400)})) seen.set(`${x.document}:${x.start}:${x.end}`, x);
  return p => seen.get(key(p));
};
const link = ([d, a]) => `#/reader/${d}@${a}`;

/* What is chosen stands in the address, so a link brings back the same picture: #/studio/158/falls/who=3&unit=2 */
const write = (form, state) => `${form}/${Object.entries(state).filter(([, v]) => v != null).map(([k, v]) => `${k}=${encodeURIComponent(JSON.stringify(v))}`).join('&')}`;
const read = text => Object.fromEntries((text || '').split('&').filter(Boolean).map(p => { const i = p.indexOf('='); try { return [p.slice(0, i), JSON.parse(p.slice(i + 1))]; } catch { return [p.slice(0, i), null]; } }));
export const address = (runs, form, state) => `#/studio/${runs.join('-')}/${write(form, state)}`;

const list = (items, none) => items.length ? el('ul', {class: 'runs'}, items) : el('p', {}, none);

/* Four questions, and the finished analyses that can answer each. */
async function choose(app, head, document) {
  const F = app.S.visual.families, forms = Object.values(app.S.visual.forms), all = await Promise.all(Object.values(F).map(f => app.get(`runs?limit=60&method=${f.methods[0]}${document ? `&document=${document}` : ''}`)));
  return [...head, el('div', {class: 'v ask-list'}, Object.entries(F).map(([k, f], n) => {
    const runs = all[n].filter(r => r.status === 'succeeded'), many = f.runs > 1, on = new Set(), names = forms.filter(x => x.family === k).map(x => x.name);
    const say = r => { const s = Object.entries(r.settings).filter(([, v]) => v !== '').map(([a, v]) => many ? v : `${(app.S.settings[a] ?? a).replace(/ \(.*\)$/, '')}: ${app.val(v)}`).join(', '); return many ? s || `№${r.run}` : `№${r.run}${s ? ', ' + s : ''}`; };
    const open = many && el('button', {type: 'button', class: 'solid', onclick: () => { if (!on.size) return app.say('ჯერ აირჩიეთ სიტყვა.', true); app.go(`#/studio/${[...on].join('-')}`); }}, 'არჩეულის გახსნა');
    return el('section', {}, el('h2', {}, f.question), el('p', {}, `${f.name}: ${names.join(', ').toLowerCase()}.`),
      list(runs.slice(0, many ? 60 : 8).map(r => many ? el('li', {}, el('label', {class: 'check'}, el('input', {type: 'checkbox', onchange: e => e.target.checked ? on.add(r.run) : on.delete(r.run)}), ` ${say(r)}`, el('small', {}, ` ${r.texts} ტექსტი, №${r.run}`))) : el('li', {}, el('a', {href: `#/studio/${r.run}`}, r.titles + (r.texts > 3 ? ` და კიდევ ${r.texts - 3}` : '')), el('div', {}, el('small', {}, say(r))))), 'ასეთი ანალიზი ჯერ არ არის.'),
      runs.length ? open || '' : el('p', {}, el('a', {href: '#/' + (app.S.sections.find(s => s.methods.includes(f.methods[0]))?.id ?? 'home')}, 'ანალიზის გაშვება')));
  }))];
}

export async function studio(app, section, arg, head) {
  if (arg?.startsWith('compare/')) return compare(app, arg.slice(8));
  if (!arg || arg.startsWith('doc-')) return choose(app, head, arg?.slice(4));
  const [first, form0, state0] = arg.split('/'), kept = first.startsWith('view-') ? await app.get(`visual/views/${first.slice(5)}`) : null;
  const runs = kept ? kept.view.runs : first.split('-').map(Number), got = kept ? kept.data : await app.get(`visual/data?${runs.map(r => `run=${r}`).join('&')}`), catalogue = app.S.visual, fam = catalogue.families[got.family];
  if (!got.forms.length) throw new Error('ამ ანალიზს ხედი არ აქვს.');
  if (kept?.view.beside && !form0) { const at = v => `${v.runs.join('-')}~${write(v.form, v.state).replace('/', '~')}`; return compare(app, `${at(kept.view)}/${at(kept.view.beside)}`, kept); }
  const form = got.forms.includes(form0) ? form0 : kept?.view.form ?? got.forms[0], view = {...(kept?.view ?? {title: '', question: fam.question, runs, colours: [], groups: [], note: ''}), form, state: form0 ? read(state0) : kept?.view.state ?? {}};
  const hold = el('div'), title = el('input', {type: 'text', value: kept?.view.title ?? '', 'aria-label': 'ხედის სახელი', placeholder: 'ხედის სახელი', maxlength: 200});
  const save = now => async replaces => { const v = {...now(), title: title.value.trim(), colours: now().form === view.form ? view.colours : []}; if (!v.title) throw new Error('ჩაწერეთ ხედის სახელი.'); const r = await app.post('visual/views', {view: v, replaces}); app.say(`შენახულია ხედი №${r.view}.`); app.go(`#/studio/view-${r.view}`); };
  placed(hold, () => { running = explorer(hold, {got, view, catalogue, passages: passagesFrom(app), link, level: 'h2', runLink: runs.map((r, i) => [i ? ', ' : '', el('a', {href: `#/run/${r}`}, `ანალიზი №${r}`)]),
    changed: ({form, state}) => history.replaceState(null, '', `#/studio/${first}/${write(form, state)}`),
    actions: (now, out) => [title, app.act('შენახვა', () => save(now)(null), 'solid'), kept && !kept.newer ? app.act(`№${kept.id} ხედის ახალი ვერსია`, () => save(now)(kept.id), 'under') : '', el('a', {class: 'under', style: 'display:flex;align-items:center', href: '#', onclick: e => { const n = now(); e.currentTarget.href = `#/studio/compare/${runs.join('-')}~${write(n.form, n.state).replace('/', '~')}`; }}, 'სხვასთან შედარება'), exports(app, now, out, () => title.value.trim() || kept?.view.title || catalogue.forms[now().form].name, got, kept), el('p', {style: 'flex-basis:100%'}, 'ხედი მხოლოდ სურათს ინახავს. პარამეტრის შესაცვლელად ', el('a', {href: '#/' + (app.S.sections.find(s => s.methods.includes(fam.methods[0]))?.id ?? 'home')}, 'ახალი ანალიზი'), ' გაუშვით: ძველი შედეგი ადგილზე დარჩება.')]}); });
  return [el('h1', {}, kept?.view.title || fam.question), el('p', {class: 'intro'}, `${got.data.title ?? `${got.about.texts} ტექსტი`}. `, kept?.newer ? el('a', {href: `#/studio/view-${kept.newer}`}, `ამ ხედს ახალი ვერსია აქვს: №${kept.newer}`) : ''), hold];
}

const SHEET = views => `title: 
question: 
introduction: 
colour: '#ffffff'
# მონაკვეთის სახეები: text, steps (აბზაცებთან ერთად იცვლება), travel (ტექსტს მიჰყვება), across (გვერდზე იკითხება, სამი სურათიდან), explore (მკითხველი მართავს)
sections:
${(views.length ? views : [{id: 0, title: ''}]).map(v => `  - kind: explore
    title: ${JSON.stringify(v.title)}
    text: 
    view: ${v.id}
    trust: `).join('\n')}
# რას ვერ ამბობს ეს მასალა. ამის გარეშე ამბავი არ ინახება
limitations:
  - 
conclusion: ''
`;

/* What can be taken out. A picture is a drawing of the numbers; the table and the description let others check it. */
function exports(app, now, out, name, got, kept) {
  const shut = got.about.closed.length ? `უფლებების ჩანაწერი ამ ტექსტების მონაცემის გატანას არ უშვებს (№${got.about.closed.join(', ')}). ფაილი მხოლოდ თქვენთვის არის.` : null;
  const foot = () => `${name()}. ${got.about.name}, ანალიზი ${got.runs.map(r => '№' + r).join(', ')}, ${got.about.method}${got.about.editions_unknown ? '. გამოცემა უცნობია' : ''}.`;
  return el('details', {class: 'take'}, el('summary', {}, 'გატანა'), shut ? el('p', {}, shut) : '', el('div', {class: 'do'},
    app.act('სურათი, SVG', async () => asFile(`${name()}.svg`, 'image/svg+xml', await vector(out.picture(), name(), foot())), 'under', 'იხატება'),
    app.act('სურათი, PNG', async () => asFile(`${name()}.png`, 'image/png', await raster(out.picture(), name(), foot())), 'under', 'იხატება'),
    app.act('ცხრილი, CSV', async () => { const [h, r] = out.rows(); asFile(`${name()}.csv`, 'text/csv', csv(h, r)); }, 'under'),
    app.act('აღწერა, JSON', async () => asFile(`${name()}.json`, 'application/json', JSON.stringify(await app.post('visual/describe', {view: {...now(), title: name()}}), null, 1)), 'under'),
    kept ? el('a', {class: 'under', href: `/api/visual/export?view=${kept.id}${shut ? '&private=true' : ''}`, download: ''}, 'ვებგვერდი, ZIP') : ''));
}

/* Two pictures beside each other, with everything that is the same in them and everything that is not. */
async function compare(app, arg, kept) {
  const C = app.S.visual, sides = arg.split('/'), x = await app.get('visual/saved'), pick = el('select', {'aria-label': 'მეორე სურათი'}, el('option', {value: ''}, 'აირჩიეთ'), el('option', {value: 'same'}, 'იგივე სურათი, რომ სხვა არჩევანს შევადაროთ'), x.views.map(v => el('option', {value: v.id}, `${v.title}, ${C.forms[v.form].name.toLowerCase()}`)));
  if (sides.length < 2) {
    pick.addEventListener('change', async () => { if (!pick.value) return; if (pick.value === 'same') return app.go(`#/studio/compare/${arg}/${arg}`); const v = (await app.get(`visual/views/${pick.value}`)).view; app.go(`#/studio/compare/${arg}/${v.runs.join('-')}~${write(v.form, v.state).replace('/', '~')}`); });
    return [el('h1', {}, 'რას შევადაროთ?'), el('p', {class: 'intro'}, 'მეორე სურათი შეიძლება იმავე ანალიზიდან იყოს, სხვა არჩევანით, ან სხვა შენახული ხედი.'), el('label', {style: 'max-width:44rem'}, 'მეორე სურათი', pick)];
  }
  const two = await Promise.all(sides.map(async t => { const [r, form, state] = t.split('~'), runs = r.split('-').map(Number), got = await app.get(`visual/data?${runs.map(n => `run=${n}`).join('&')}`); return {runs, got, view: {title: C.forms[form]?.name ?? '', question: C.families[got.family].question, runs, colours: [], groups: [], note: '', ...(kept ? {groups: (t === sides[0] ? kept.view : kept.view.beside).groups} : {}), form: got.forms.includes(form) ? form : got.forms[0], state: read(state)}, now: null}; }));
  const [A, B] = two, one = A.runs.join() === B.runs.join(), same = (a, b) => JSON.stringify(a) === JSON.stringify(b), holds = [el('div'), el('div')], facts = el('div', {class: 'v-scroll', tabindex: 0, role: 'region', 'aria-label': 'რა არის იგივე'}), verdict = el('p', {class: 'intro'}), title = el('input', {type: 'text', 'aria-label': 'შედარების სახელი', placeholder: 'შედარების სახელი', maxlength: 200, value: kept?.view.title ?? ''}); let tied = false, busy = false, made = [];
  const docs = q => (q.got.data.texts ?? [{document: q.got.data.document}]).map(t => t.document).concat(q.got.data.document ?? []).sort((a, b) => a - b), settings = q => Object.entries(q.got.about.settings).map(([k, v]) => `${k}: ${app.val(v)}`).join('; ') || 'ნაგულისხმევი', method = q => q.got.about.method;
  const chosen = q => { const d = q.got.data; return Object.entries(q.now?.state ?? q.view.state).filter(([, v]) => v != null).map(([k, v]) => { const c = C.forms[q.now?.form ?? q.view.form].controls.find(c => c.name === k); if (!c) return ''; const one = i => { const e = d[c.source]?.[i]; return e == null || c.kind === 'place' ? (c.kind === 'place' ? `№${i + 1}` : i) : typeof e === 'string' ? e : e.title ?? e.word ?? e[2]; }; return `${c.label}: ${[v].flat().map(one).join(', ')}`; }).filter(Boolean).join('; ') || 'ყველაფერი'; };
  function told() {
    const F = q => C.forms[q.now?.form ?? q.view.form], rows = [['კითხვა', q => C.families[q.got.family].question], ['ანალიზი', q => q.runs.map(r => '№' + r).join(', ')], ['მეთოდი', q => `${q.got.about.name}, ${method(q)}`], ['ტექსტები', q => q.got.data.title ?? `${q.got.about.texts} ტექსტი`, docs], ['პარამეტრები', settings], ['ხედი', q => F(q).name], ['მასშტაბი', q => F(q).scale], ['არჩევანი', chosen], ['რა არ ჩანს', q => F(q).hides], ['გაფრთხილებები', q => q.got.about.warnings.join(' ') || 'არ არის']];
    facts.replaceChildren(el('table', {class: 'versus'}, el('thead', {}, el('tr', {}, ['რა', 'პირველი', 'მეორე', 'შედარება'].map(t => el('th', {scope: 'col'}, t)))), el('tbody', {}, rows.map(([n, f, k = f]) => { const eq = same(k(A), k(B)); return el('tr', {class: eq ? 'eq' : null}, el('th', {scope: 'row'}, n), eq ? el('td', {colspan: 2}, f(A)) : [el('td', {}, f(A)), el('td', {}, f(B))], el('td', {}, eq ? 'ერთნაირია' : el('b', {}, 'განსხვავდება'))); }))));
    const sameTexts = same(docs(A), docs(B)), sameWay = method(A) === method(B) && settings(A) === settings(B);
    verdict.textContent = one ? (F(A) === F(B) ? 'ორივე სურათი ერთი და იმავე ანალიზიდანაა და ერთნაირად იხატება. ზომებისა და რიცხვების პირდაპირ შედარება შეიძლება.' : 'ორივე სურათი ერთი და იმავე ანალიზიდანაა, ოღონდ სხვადასხვა ფორმით. რიცხვები ერთია, ზომები და ფერები კი სხვადასხვას ნიშნავს.') : method(A) !== method(B) ? 'ეს სხვადასხვა მეთოდია. რიცხვები ერთმანეთს არ ედრება, შედარება მხოლოდ იმას აჩვენებს, რას პასუხობს თითოეული.' : sameTexts && !sameWay ? 'ტექსტები ერთია, პარამეტრები განსხვავდება. სხვაობა სურათებს შორის პარამეტრმაც შეიძლება გამოიწვიოს.' : !sameTexts ? 'ტექსტები განსხვავდება. რიცხვების შედარებამდე ნახეთ, რამდენით განსხვავდება მათი სიგრძე და პერიოდი.' : 'მეთოდი, ტექსტები და პარამეტრები ერთია.';
  }
  const tie = one ? el('label', {class: 'check'}, el('input', {type: 'checkbox', onchange: e => { tied = e.target.checked; }}), ' არჩევანი ორივე სურათზე ერთად შეიცვალოს') : '';
  placed(holds[0], () => {
    made = two.map((q, i) => explorer(holds[i], {got: q.got, view: q.view, catalogue: C, passages: passagesFrom(app), link, level: 'h2', name: i ? 'მეორე სურათი' : 'პირველი სურათი', changed: s => {
      q.now = {form: s.form, state: s.state}; told(); if (!kept) history.replaceState(null, '', '#/studio/compare/' + two.map(z => `${z.runs.join('-')}~${write(z.now?.form ?? z.view.form, z.now?.state ?? z.view.state).replace('/', '~')}`).join('/'));
      if (tied && !busy && made.length) { busy = true; const other = made[1 - i], can = new Set(C.forms[other.form].controls.map(c => c.name)); other.set(Object.fromEntries(Object.entries(s.state).filter(([k]) => can.has(k)))); busy = false; }
    }})); running = {destroy: () => made.forEach(m => m.destroy())};
  });
  told(); const plain = q => ({...q.view, form: q.now?.form ?? q.view.form, state: Object.fromEntries(Object.entries(q.now?.state ?? q.view.state).filter(([, v]) => v != null))});
  return [el('h1', {}, kept?.view.title || 'ორი სურათი გვერდიგვერდ'), verdict, tie, el('div', {class: 'versus-two v'}, holds), el('h2', {}, 'რა არის იგივე და რა განსხვავდება'), facts,
    el('div', {class: 'v do'}, title, app.act('შედარების შენახვა', async () => { if (!title.value.trim()) throw new Error('ჩაწერეთ შედარების სახელი.'); const r = await app.post('visual/views', {view: {...plain(A), title: title.value.trim(), beside: plain(B)}, replaces: null}); app.say(`შენახულია შედარება №${r.view}.`); app.go(`#/studio/view-${r.view}`); }, 'solid'))];
}

/* Runs to tell about, a first storyboard from the program or from a model, and the way back into the review. */
async function propose(app) {
  const F = app.S.visual.families, all = await Promise.all(Object.values(F).map(f => app.get(`runs?limit=60&method=${f.methods[0]}`))), on = new Set(), out = el('div'), runs = () => { if (!on.size) throw new Error('ჯერ აირჩიეთ ერთი ანალიზი მაინც.'); return [...on]; };
  const label = r => { const s = Object.entries(r.settings).filter(([, v]) => v !== '').map(([k, v]) => `${(app.S.settings[k] ?? k).replace(/ \(.*\)$/, '')} ${app.val(v)}`).join(', '); return `${r.titles}${r.texts > 3 ? ` და კიდევ ${r.texts - 3}` : ''}${s ? `: ${s}` : ''}, №${r.run}`; };
  const answer = el('textarea', {class: 'code', spellcheck: 'false', 'aria-label': 'მოდელის პასუხი'}), maker = el('input', {type: 'text', 'aria-label': 'რომელმა მოდელმა დაწერა', placeholder: 'მოდელის სახელი და ვერსია', maxlength: 200}), text = el('textarea', {class: 'code', readonly: true, 'aria-label': 'დავალება მოდელისთვის'});
  return [el('h1', {}, 'ამბის მონახაზი'), el('p', {class: 'intro'}, 'მონახაზი ამბავი ჯერ არ არის. ყოველ მონაკვეთს თქვენ მიიღებთ, შეცვლით ან უარყოფთ.'), el('h2', {}, '1. რომელ ანალიზებზე უნდა იყოს ამბავი'),
    Object.values(F).map((f, i) => { const list = all[i].filter(r => r.status === 'succeeded'); return list.length ? el('details', {open: i === 0}, el('summary', {}, `${f.name}, ${list.length} ანალიზი`), list.map(r => el('label', {class: 'check'}, el('input', {type: 'checkbox', onchange: e => e.target.checked ? on.add(r.run) : on.delete(r.run)}), ' ', label(r)))) : ''; }),
    el('h2', {}, '2. ვინ დაწეროს მონახაზი'), el('div', {class: 'two even'},
      el('section', {}, el('h3', {}, 'პროგრამა'), el('p', {}, 'წესებით ალაგებს ფაქტებს და სურათებს. არაფერს განმარტავს, ამიტომ მშრალი გამოდის და თქვენი ტექსტი სჭირდება.'), app.act('მონახაზის შედგენა', async () => { const r = await app.post('visual/draft', {runs: runs()}); app.go(`#/stories/proposal/${r.proposal}`); }, 'go', 'დგება')),
      el('section', {}, el('h3', {}, 'ენობრივი მოდელი'), el('p', {}, 'პროგრამა ამზადებს დავალებას: ფაქტებს, სურათების სიას და წესებს. ტექსტის ადგილები შიგ არ არის, რადგან უფლებების ჩანაწერი მათ გაგზავნას არ უშვებს. დავალებას თქვენ აკოპირებთ, პროგრამა თვითონ არსად არაფერს აგზავნის.'),
        app.act('დავალების მომზადება', async () => { text.value = (await app.post('visual/brief', {runs: runs()})).brief; out.hidden = false; text.focus(); text.select(); }, 'go', 'მზადდება'))),
    Object.assign(out, {hidden: true}) && (out.append(el('h3', {}, 'დავალება'), text, el('div', {class: 'bar'}, app.act('კოპირება', async () => { try { await navigator.clipboard.writeText(text.value); app.say('დავალება კოპირებულია.'); } catch { text.focus(); text.select(); throw new Error('ბრაუზერმა კოპირება არ დაუშვა. ტექსტი მონიშნულია, დააკოპირეთ კლავიატურით.'); } })), el('h3', {}, 'მოდელის პასუხი'), answer, maker, el('div', {class: 'bar'}, app.act('შემოწმება', async () => { const r = await app.post('visual/proposals', {runs: runs(), text: answer.value, maker: maker.value}); app.go(`#/stories/proposal/${r.proposal}`); }, 'go', 'მოწმდება'))), out)];
}

export async function stories(app, section, arg, head) {
  const [what, no] = (arg || '').split('/');
  if (/^\d+$/.test(what)) {
    const x = await app.get(`visual/stories/${what}`), hold = el('div'); document.body.classList.add('telling');
    placed(hold, () => { running = story(hold, {body: x.story, data: x.data, catalogue: app.S.visual, passages: passagesFrom(app), link, back: el('a', {href: '#/stories'}, 'უკან კვლევაში'), research: (v, s) => address(v.runs, v.form, s)}); });
    return [hold];
  }
  if (what === 'propose') return propose(app);
  const x = await app.get('visual/saved');
  if (what === 'new' || what === 'proposal') {
    const old = what === 'new' && no ? await app.get(`visual/stories/${no}`) : null, from = what === 'proposal' ? await app.get(`visual/proposals/${no}`) : null, hold = el('div');
    placed(hold, () => { running = editor(hold, {app, saved: x.views, old, from, passages: passagesFrom(app), link, placed, telling: on => document.body.classList.toggle('telling', on)}); });
    return [hold];
  }
  if (what === 'sheet') {
    const old = +no || null, on = new Set(), box = el('textarea', {class: 'code', spellcheck: 'false', 'aria-label': 'ამბის ფურცელი'}); box.value = old ? (await app.get(`visual/stories/${old}`)).sheet : SHEET([]);
    return [el('h1', {}, old ? `ამბავი №${old} ფურცლად` : 'ახალი ამბავი ფურცლად'), el('p', {class: 'intro'}, 'იგივე ამბავი YAML ტექსტად. პროგრამა შენახვამდე ამოწმებს, ყველა ხედს აქვს თუ არა მონაცემები.'),
      old ? '' : el('div', {}, x.views.map(v => el('label', {class: 'check'}, el('input', {type: 'checkbox', onchange: e => { e.target.checked ? on.add(v.id) : on.delete(v.id); box.value = SHEET(x.views.filter(q => on.has(q.id))); }}), ` ${v.title}, ${app.S.visual.forms[v.form].name.toLowerCase()}`))),
      box, el('div', {class: 'bar'}, app.act('შემოწმება და შენახვა', async () => { const r = await app.post('visual/stories', {text: box.value, replaces: old}); app.say(`შენახულია ამბავი №${r.story}.`); app.go(`#/stories/${r.story}`); }, 'go'))];
  }
  return [...head, el('div', {class: 'bar'}, el('a', {class: 'go', href: '#/stories/new'}, 'ახალი ამბავი'), el('a', {href: '#/stories/propose'}, 'მონახაზით დაწყება'), el('a', {href: '#/stories/sheet'}, 'ფურცლად')),
    list(x.stories.map(s => el('li', {}, el('a', {href: `#/stories/${s.id}`}, s.title), el('div', {}, s.question), el('small', {}, `${s.sections} მონაკვეთი, ${app.day(s.at)}, ${s.by}. `, el('a', {href: `#/stories/new/${s.id}`}, 'შეცვლა'), ', ', el('a', {href: `#/stories/sheet/${s.id}`}, 'ფურცლად'), ', ', el('a', {href: `/api/visual/export?story=${s.id}`, download: ''}, 'ვებგვერდი, ZIP')))), 'ამბავი ჯერ არ არის.'),
    x.proposals.length ? [el('h2', {}, 'მონახაზები'), list(x.proposals.map(p => el('li', {}, el('a', {href: `#/stories/proposal/${p.id}`}, p.title), el('div', {}, el('small', {}, `№${p.id}, ${p.maker}, ${p.sections} მონაკვეთი, ${app.day(p.at)}. `, p.stories.length ? ['მისგან შენახულია ამბავი ', p.stories.map((s, i) => [i ? ', ' : '', el('a', {href: `#/stories/${s}`}, `№${s}`)])] : 'გადაწყვეტილება ჯერ არ არის.')))))] : ''];
}

export async function saved(app, section, arg, head) {
  const [x, runs] = await Promise.all([app.get('visual/saved'), app.get('runs?limit=30')]), old = v => v.earlier.length ? [', ადრინდელი ვერსიები: ', v.earlier.map((n, i) => [i ? ', ' : '', el('a', {href: `#/studio/view-${n}`}, `№${n}`)])] : '';
  return [...head, el('div', {class: 'two'}, el('div', {}, el('h2', {}, 'ხედები'), list(x.views.map(v => el('li', {}, el('a', {href: `#/studio/view-${v.id}`}, v.title), el('div', {}, `${app.S.visual.forms[v.form].name}, ანალიზი ${v.runs.map(r => '№' + r).join(', ')}`), el('small', {}, `№${v.id}, ${app.day(v.at)}, ${v.by}`, old(v)))), 'ხედი ჯერ არ შეგინახავთ.'),
    el('h2', {}, 'ამბები'), list(x.stories.map(s => el('li', {}, el('a', {href: `#/stories/${s.id}`}, s.title), el('div', {}, el('small', {}, `№${s.id}, ${app.day(s.at)}, ${s.by}`)))), 'ამბავი ჯერ არ არის.')),
    el('div', {}, el('h2', {}, 'ანალიზები'), list(runs.map(app.runItem), 'ანალიზი ჯერ არ გაშვებულა.')))];
}
