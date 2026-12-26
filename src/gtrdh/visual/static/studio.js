/* The studio, the stories and the saved work inside the research pages. `app` holds what the page already has: names, requests, routes. */
import {el, num} from './core.js';
import {explorer, whole} from './view.js';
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
  if (!arg || arg.startsWith('doc-')) return choose(app, head, arg?.slice(4));
  const [first, form0, state0] = arg.split('/'), kept = first.startsWith('view-') ? await app.get(`visual/views/${first.slice(5)}`) : null;
  const runs = kept ? kept.view.runs : first.split('-').map(Number), got = kept ? kept.data : await app.get(`visual/data?${runs.map(r => `run=${r}`).join('&')}`), catalogue = app.S.visual, fam = catalogue.families[got.family];
  if (!got.forms.length) throw new Error('ამ ანალიზს ხედი არ აქვს.');
  const form = got.forms.includes(form0) ? form0 : kept?.view.form ?? got.forms[0], view = {...(kept?.view ?? {title: '', question: fam.question, runs, colours: [], groups: [], note: ''}), form, state: form0 ? read(state0) : kept?.view.state ?? {}};
  const hold = el('div'), title = el('input', {type: 'text', value: kept?.view.title ?? '', 'aria-label': 'ხედის სახელი', placeholder: 'ხედის სახელი', maxlength: 200});
  const save = now => async replaces => { const v = {...now(), title: title.value.trim(), colours: now().form === view.form ? view.colours : []}; if (!v.title) throw new Error('ჩაწერეთ ხედის სახელი.'); const r = await app.post('visual/views', {view: v, replaces}); app.say(`შენახულია ხედი №${r.view}.`); app.go(`#/studio/view-${r.view}`); };
  placed(hold, () => { running = explorer(hold, {got, view, catalogue, passages: passagesFrom(app), link, runLink: runs.map((r, i) => [i ? ', ' : '', el('a', {href: `#/run/${r}`}, `ანალიზი №${r}`)]),
    changed: ({form, state}) => history.replaceState(null, '', `#/studio/${first}/${write(form, state)}`),
    actions: now => [title, app.act('შენახვა', () => save(now)(null), 'solid'), kept && !kept.newer ? app.act(`№${kept.id} ხედის ახალი ვერსია`, () => save(now)(kept.id), 'under') : '', el('p', {style: 'flex-basis:100%'}, 'ხედი მხოლოდ სურათს ინახავს. პარამეტრის შესაცვლელად ', el('a', {href: '#/' + (app.S.sections.find(s => s.methods.includes(fam.methods[0]))?.id ?? 'home')}, 'ახალი ანალიზი'), ' გაუშვით: ძველი შედეგი ადგილზე დარჩება.')]}); });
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
export async function stories(app, section, arg, head) {
  if (arg && !arg.startsWith('new')) {
    const n = arg.split('/')[0], x = await app.get(`visual/stories/${n}`), hold = el('div'); document.body.classList.add('telling');
    placed(hold, () => { running = story(hold, {body: x.story, data: x.data, catalogue: app.S.visual, passages: passagesFrom(app), link, back: el('a', {href: '#/stories'}, 'უკან კვლევაში'), research: (v, s) => address(v.runs, v.form, s)}); });
    return [hold];
  }
  const x = await app.get('visual/saved');
  if (arg) {
    const old = +arg.split('/')[1] || null, on = new Set(), box = el('textarea', {class: 'code', spellcheck: 'false', 'aria-label': 'ამბის ფურცელი'}); box.value = old ? (await app.get(`visual/stories/${old}`)).sheet : SHEET([]);
    return [el('h1', {}, old ? `ამბავი №${old}: ახალი ვერსია` : 'ახალი ამბავი'), el('p', {class: 'intro'}, 'აირჩიეთ შენახული ხედები, მერე შეავსეთ ფურცელი. პროგრამა შენახვამდე ამოწმებს, ყველა ხედს აქვს თუ არა მონაცემები.'),
      old ? '' : el('div', {}, x.views.length ? x.views.map(v => el('label', {class: 'check'}, el('input', {type: 'checkbox', onchange: e => { e.target.checked ? on.add(v.id) : on.delete(v.id); box.value = SHEET(x.views.filter(q => on.has(q.id))); }}), ` ${v.title}, ${app.S.visual.forms[v.form].name.toLowerCase()}`)) : el('p', {}, 'შენახული ხედი ჯერ არ არის. ', el('a', {href: '#/studio'}, 'გახსენით ხედები'), '.')),
      box, el('div', {class: 'bar'}, app.act('შემოწმება და შენახვა', async () => { const r = await app.post('visual/stories', {text: box.value, replaces: old}); app.say(`შენახულია ამბავი №${r.story}.`); app.go(`#/stories/${r.story}`); }, 'go'))];
  }
  return [...head, list(x.stories.map(s => el('li', {}, el('a', {href: `#/stories/${s.id}`}, s.title), el('div', {}, s.question), el('small', {}, `${s.sections} მონაკვეთი, ${app.day(s.at)}, ${s.by}. `, el('a', {href: `#/stories/new/${s.id}`}, 'შეცვლა')))), 'ამბავი ჯერ არ არის. ჯერ შეინახეთ ერთი ხედი მაინც, მერე მისგან ააწყვეთ თხრობა.'), el('div', {class: 'bar'}, el('a', {href: '#/stories/new'}, 'ახალი ამბავი'))];
}

export async function saved(app, section, arg, head) {
  const [x, runs] = await Promise.all([app.get('visual/saved'), app.get('runs?limit=30')]), old = v => v.earlier.length ? [', ადრინდელი ვერსიები: ', v.earlier.map((n, i) => [i ? ', ' : '', el('a', {href: `#/studio/view-${n}`}, `№${n}`)])] : '';
  return [...head, el('div', {class: 'two'}, el('div', {}, el('h2', {}, 'ხედები'), list(x.views.map(v => el('li', {}, el('a', {href: `#/studio/view-${v.id}`}, v.title), el('div', {}, `${app.S.visual.forms[v.form].name}, ანალიზი ${v.runs.map(r => '№' + r).join(', ')}`), el('small', {}, `№${v.id}, ${app.day(v.at)}, ${v.by}`, old(v)))), 'ხედი ჯერ არ შეგინახავთ.'),
    el('h2', {}, 'ამბები'), list(x.stories.map(s => el('li', {}, el('a', {href: `#/stories/${s.id}`}, s.title), el('div', {}, el('small', {}, `№${s.id}, ${app.day(s.at)}, ${s.by}`)))), 'ამბავი ჯერ არ არის.')),
    el('div', {}, el('h2', {}, 'ანალიზები'), list(runs.map(app.runItem), 'ანალიზი ჯერ არ გაშვებულა.')))];
}
