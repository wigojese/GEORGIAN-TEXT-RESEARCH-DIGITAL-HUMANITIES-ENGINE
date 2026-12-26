/* The desk where a story is put together: its order on the left, one part of it in the middle, and the picture of that part.
   With a proposal it is also the review: every proposed section waits for a decision, and nothing is saved before that. */
import {el, num} from './core.js';
import {explorer} from './view.js';
import {story} from './story.js';

const KINDS = {text: ['ტექსტი', 'სურათის გარეშე'], steps: ['ნაბიჯები', 'სურათი დგას, აბზაცებთან ერთად იცვლება'], travel: ['გავლა', 'სურათი გადახვევას მიჰყვება, ტექსტის დასაწყისიდან ბოლომდე'], across: ['გვერდზე', 'სამი ან მეტი სურათი გვერდზე იკითხება'], pair: ['შედარება', 'ორი ან სამი სურათი გვერდიგვერდ'], explore: ['თავისუფალი', 'მკითხველი თვითონ მართავს ყველაფერს']};
const OPENS = {poster: 'სათაური და ტექსტი', picture: 'სათაური, მის ქვეშ სურათი', beside: 'სათაური და სურათი გვერდიგვერდ', passage: 'პასაჟი დიდი ასოებით'};
const GROUNDS = [['#ffffff', 'თეთრი'], ['#eef1fb', 'ცისფერი'], ['#e6f4f1', 'ზღვისფერი'], ['#f1f6ee', 'მწვანე'], ['#fbeef2', 'ვარდისფერი'], ['#f3effb', 'იისფერი']];
const DIRECTIONS = {text: 'ტექსტი წინა პლანზე', space: 'სივრცე', time: 'დრო', levels: 'სამი სიშორე', parallel: 'გვერდიგვერდ', experiment: 'ცდა'};
const FRESH = () => ({version: 1, title: '', question: '', introduction: '', direction: '', opening: {kind: 'poster', view: null}, sections: [], limitations: [''], conclusion: '', colour: '#ffffff', display: 'black', proposal: null});
const copy = x => JSON.parse(JSON.stringify(x));

export function editor(box, {app, saved, old, from, passages, link, placed, telling}) {
  const C = app.S.visual, key = `story:${from ? 'p' + from.id : old?.id ?? 'new'}`, data = new Map(), byId = new Map(); let S, D, at = 'open', step = 0, made = null, told = false, look = null, alive = true;
  const start = () => { S = from ? copy(from.sheet) : old ? {...FRESH(), ...copy(old.raw)} : FRESH(); D = from ? from.proposal.sections.map(() => null) : []; };
  start(); try { const kept = JSON.parse(sessionStorage.getItem(key)); if (kept) { S = kept.S; D = kept.D; told = true; } } catch { /* nothing was kept */ }
  const keep = () => { try { sessionStorage.setItem(key, JSON.stringify({S, D})); } catch { /* the window keeps nothing */ } };
  const free = () => { made?.destroy(); made = null; }, left = el('nav', {class: 'plan', 'aria-label': 'ამბის აგებულება'}), form = el('div', {class: 'fields'}), sight = el('div', {class: 'desk-view'}), top = el('header', {class: 'desk-top'}), desk = el('div', {class: 'desk'}, left, form, sight), show = el('div', {hidden: true});
  box.replaceChildren(top, desk, show);

  /* a view is a number (saved) or written out in the story; both open the same way */
  const viewOf = async v => { if (typeof v !== 'number') return v; if (!byId.has(v)) byId.set(v, (await app.get(`visual/views/${v}`)).view); return {...copy(byId.get(v)), beside: null}; };
  const dataOf = async v => { const k = v.runs.join('-'); if (!data.has(k)) data.set(k, app.get(`visual/data?${v.runs.map(r => `run=${r}`).join('&')}`)); return data.get(k); };
  const holder = () => at === 'open' ? S.opening : S.sections[at], stepped = () => at !== 'open' && at !== 'end' && ['steps', 'across', 'pair'].includes(S.sections[at]?.kind);

  function field(label, value, set, {rows, max = 4000, note} = {}) {
    const input = rows ? el('textarea', {rows, maxlength: max}) : el('input', {type: 'text', maxlength: max}); input.value = value ?? '';
    input.addEventListener('input', () => { set(input.value); keep(); }); return el('label', {}, label, note ? el('small', {}, note) : '', input);
  }
  const select = (label, now, options, set, note) => { const s = el('select', {onchange: () => { set(options[s.selectedIndex][0]); keep(); draw(); }}, options.map(([v, t]) => el('option', {selected: v === now}, t))); return el('label', {}, label, note ? el('small', {}, note) : '', s); };
  const grounds = (label, now, set, none) => { const own = el('input', {type: 'color', value: now ?? '#ffffff', 'aria-label': 'სხვა ღია ფერი', onchange: e => { set(e.target.value); keep(); draw(); }}); return el('fieldset', {class: 'grounds'}, el('legend', {}, label), none ? el('button', {type: 'button', 'aria-pressed': String(now == null), onclick: () => { set(null); keep(); draw(); }}, none) : '', GROUNDS.map(([c, n]) => el('button', {type: 'button', style: `--c:${c}`, 'aria-pressed': String(now === c), onclick: () => { set(c); keep(); draw(); }}, el('i', {'aria-hidden': 'true'}), n)), own); };
  const viewField = (label, now, set) => { const own = now && typeof now !== 'number', options = [...(own ? [['own', `ამ ამბის ხედი: ${C.forms[now.form]?.name ?? ''}`]] : [['', 'აირჩიეთ ხედი']]), ...saved.map(v => [v.id, `${v.title}, ${C.forms[v.form].name.toLowerCase()}`])]; return select(label, own ? 'own' : now ?? '', options, v => { if (v !== 'own' && v !== '') set(v); }, saved.length ? '' : 'შენახული ხედი ჯერ არ არის. ჯერ სტუდიაში გახსენით ანალიზი და შეინახეთ.'); };

  const wait = i => from && S.sections[i].origin != null && !D[S.sections[i].origin];
  function move(list, i, by) { const j = i + by; if (j < 0 || j >= list.length) return i; [list[i], list[j]] = [list[j], list[i]]; keep(); return j; }
  function plan() {
    const item = (k, name, note) => el('button', {type: 'button', 'aria-current': at === k ? 'true' : null, onclick: () => { at = k; step = 0; draw(); }}, el('b', {}, name), note ? el('small', {}, note) : '');
    const out = from ? D.map((d, i) => [d, i]).filter(([d, i]) => d === 'rejected') : [];
    left.replaceChildren(item('open', 'დასაწყისი', OPENS[S.opening.kind]), el('ol', {}, S.sections.map((s, i) => el('li', {class: s.hidden ? 'off' : null}, item(i, s.title || 'უსათაურო', [KINDS[s.kind][0], s.hidden && 'დამალულია', from && s.origin != null && (D[s.origin] ? 'მიღებულია' : 'გადასაწყვეტია'), from?.faults.sections[s.origin]?.length && 'ხარვეზი აქვს'].filter(Boolean).join(', ')),
      el('span', {class: 'shift'}, el('button', {type: 'button', 'aria-label': `${s.title}: ზემოთ`, disabled: !i, onclick: () => { const j = move(S.sections, i, -1); if (at === i) at = j; else if (at === j) at = i; draw(); }}, 'ზემოთ'), el('button', {type: 'button', 'aria-label': `${s.title}: ქვემოთ`, disabled: i === S.sections.length - 1, onclick: () => { const j = move(S.sections, i, 1); if (at === i) at = j; else if (at === j) at = i; draw(); }}, 'ქვემოთ'))))),
      el('button', {type: 'button', class: 'add', onclick: () => { S.sections.push({kind: 'explore', title: '', text: '', view: null, steps: [], side: 'left', trust: '', ground: null, origin: null, hidden: false}); at = S.sections.length - 1; keep(); draw(); }}, 'მონაკვეთის დამატება'), item('end', 'დასასრული', 'დასკვნა და შეზღუდვები'),
      out.length ? el('div', {class: 'thrown'}, el('b', {}, 'უარყოფილი'), out.map(([, i]) => el('button', {type: 'button', onclick: () => { D[i] = null; S.sections.push(copy(from.sheet.sections[i])); at = S.sections.length - 1; keep(); draw(); }}, `${from.proposal.sections[i].title}: დაბრუნება`))) : '');
  }

  async function directions() {
    const hold = el('fieldset', {class: 'ways'}, el('legend', {}, 'როგორ მოვყვეთ')), all = [S.opening.view, ...S.sections.map(s => s.view)].filter(Boolean), runs = [...new Set((await Promise.all(all.map(viewOf))).flatMap(v => v.runs))];
    const list = runs.length ? await app.post('visual/directions', {runs}) : Object.entries(DIRECTIONS).map(([direction, name]) => ({direction, name, why: [], when: ''})), most = list[0].points;
    hold.append(el('p', {}, runs.length ? 'რიგი პროგრამის რჩევაა. ის მონაცემების აგებულებას უყურებს და არა ჟანრს. არჩევანი თქვენია და შეგიძლიათ არ დაეთანხმოთ.' : 'რჩევას პროგრამა მაშინ მოგცემთ, როცა ამბავში პირველი ხედი იქნება.'), list.map(x => el('label', {class: 'check'}, el('input', {type: 'radio', name: 'way', checked: S.direction === x.direction, onchange: () => { S.direction = x.direction; keep(); }}), el('span', {}, el('b', {}, x.name, runs.length && x.points && x.points === most ? ' (ურჩევს)' : ''), ' ', x.when ? `${x.when}. ` : '', x.points ? `${x.why.join('. ')}.` : ''))));
    return hold;
  }

  function review(s) {                    // why this section was proposed, on what it stands, and the decision
    if (!from || s.origin == null) return '';
    const i = s.origin, p = from.proposal.sections[i], facts = new Map(from.facts.map(f => [f.id, f])), bad = from.faults.sections[i], say = (n, t) => t ? el('p', {}, el('b', {}, n, ': '), t) : '';
    return el('section', {class: 'ask-you', 'aria-label': 'გადაწყვეტილება'}, bad.length ? el('div', {class: 'note'}, el('b', {}, 'ხარვეზი, რომელიც პროგრამამ იპოვა:'), bad.map(t => el('p', {}, t)), el('p', {}, 'ასეთი მონაკვეთი უცვლელად არ მიიღება: გაასწორეთ ან უარყავით.')) : el('p', {}, 'რიცხვები მითითებულ ფაქტებს ემთხვევა და სურათი იხაზება. განმარტება სწორია თუ არა, ამას პროგრამა ვერ ამოწმებს.'),
      el('details', {open: true}, el('summary', {}, `რას ეყრდნობა: ${p.evidence.length} ფაქტი`), el('ul', {}, p.evidence.map(k => el('li', {}, facts.get(k)?.says ?? `${k}: ასეთი ფაქტი არ არის`)))),
      el('details', {}, el('summary', {}, 'რატომ ასე'), say('მკითხველმა უნდა იცოდეს', p.needs), say('კითხვა', p.raises), say('რატომ ეს სურათი', p.why_form), say('რას აკეთებს მკითხველი', p.interaction), say('რა იცვლება გადახვევისას', p.on_scroll), say('რომელი ადგილები ჩანს', p.visible_text), say('საით მიდის', p.leads_to), say('გაურკვევლობა', p.uncertainty)),
      el('div', {class: 'do'}, el('button', {type: 'button', class: 'solid', 'aria-pressed': String(D[i] === 'accepted'), onclick: () => { D[i] = 'accepted'; const n = S.sections.findIndex((_, k) => wait(k)); if (n >= 0) at = n; step = 0; keep(); draw(); }}, D[i] === 'accepted' ? 'მიღებულია' : 'მიღება'), el('button', {type: 'button', class: 'under', onclick: () => { D[i] = 'rejected'; S.sections.splice(S.sections.indexOf(s), 1); at = Math.min(typeof at === 'number' ? at : 0, S.sections.length - 1); if (at < 0) at = 'end'; step = 0; keep(); draw(); }}, 'უარყოფა')));
  }

  function steps(s) {
    return el('fieldset', {class: 'step-list'}, el('legend', {}, 'ნაბიჯები'), el('p', {}, 'აირჩიეთ ნაბიჯი და სურათში დააჭირეთ იმას, რაც მასზე უნდა ჩანდეს.'), s.steps.map((x, i) => { const t = field(`${i + 1}-ე ნაბიჯი`, x.text, v => { x.text = v; }, {rows: 3}); t.querySelector('textarea').addEventListener('focus', () => { if (step !== i) { step = i; [...t.parentElement.querySelectorAll('.one')].forEach((e, k) => e.classList.toggle('on', k === i)); picture(); } });
      return el('div', {class: 'one' + (i === step ? ' on' : '')}, t, el('div', {class: 'shift'}, el('button', {type: 'button', 'aria-label': `${i + 1}-ე ნაბიჯი ზემოთ`, disabled: !i, onclick: () => { step = move(s.steps, i, -1); draw(); }}, 'ზემოთ'), el('button', {type: 'button', 'aria-label': `${i + 1}-ე ნაბიჯი ქვემოთ`, disabled: i === s.steps.length - 1, onclick: () => { step = move(s.steps, i, 1); draw(); }}, 'ქვემოთ'), el('button', {type: 'button', 'aria-label': `${i + 1}-ე ნაბიჯის წაშლა`, onclick: () => { s.steps.splice(i, 1); step = 0; keep(); draw(); }}, 'წაშლა'))); }),
      el('button', {type: 'button', class: 'add', onclick: () => { s.steps.push({text: '', state: copy(s.steps[step]?.state ?? {})}); step = s.steps.length - 1; keep(); draw(); form.querySelectorAll('.one textarea')[step]?.focus(); }}, 'ნაბიჯის დამატება'));
  }

  function fields() {
    if (at === 'open') {
      const o = S.opening, bad = from?.faults.general ?? [], way = el('div', {}); directions().then(w => alive && way.replaceChildren(w)).catch(e => way.replaceChildren(el('p', {}, e.message)));
      form.replaceChildren(el('h2', {}, 'დასაწყისი'), bad.length ? el('div', {class: 'note'}, bad.map(t => el('p', {}, t))) : '', from ? el('p', {}, el('b', {}, 'რატომ ეს მიმართულება: '), from.proposal.why_direction) : '', field('სათაური', S.title, v => { S.title = v; head(); }, {max: 200}), field('კითხვა', S.question, v => { S.question = v; }, {max: 200}), field('შესავალი', S.introduction, v => { S.introduction = v; }, {rows: 6}),
        select('პირველი ეკრანი', o.kind, Object.entries(OPENS), v => { o.kind = v; if (v === 'poster') o.view = null; }), o.kind !== 'poster' ? viewField('ხედი პირველ ეკრანზე', o.view, v => { o.view = v; }) : '', select('სათაურის ასოები', S.display, [['black', 'შავი, მთავრული'], ['thin', 'წვრილი']], v => { S.display = v; }), grounds('ფონი', S.colour, v => { S.colour = v; }), way);
    } else if (at === 'end') {
      form.replaceChildren(el('h2', {}, 'დასასრული'), field('რა ირკვევა', S.conclusion, v => { S.conclusion = v; }, {rows: 5, note: 'სავალდებულო არ არის'}), field('რას ვერ ამბობს ეს მასალა', S.limitations.join('\n'), v => { S.limitations = v.split('\n').map(x => x.trim()).filter(Boolean); }, {rows: 7, note: 'თითო სტრიქონზე ერთი. ამის გარეშე ამბავი არ ინახება'}));
    } else {
      const s = S.sections[at]; if (!s) { at = 'open'; return fields(); }
      form.replaceChildren(el('h2', {}, `${at + 1}. ${s.title || 'ახალი მონაკვეთი'}`), review(s), field('სათაური', s.title, v => { s.title = v; plan(); }, {max: 200}), field('ტექსტი', s.text, v => { s.text = v; }, {rows: 5}), select('როგორ იკითხება', s.kind, Object.entries(KINDS).filter(([k]) => k !== 'travel' || canTravel(s)).map(([k, [n, t]]) => [k, `${n}: ${t}`]), v => { s.kind = v; if (v === 'text') { s.view = null; s.steps = []; } else if (!['steps', 'across', 'pair'].includes(v)) s.steps = []; else while (s.steps.length < {steps: 1, across: 3, pair: 2}[v]) s.steps.push({text: '', state: {}}); if (v === 'pair') s.steps.length = Math.min(3, s.steps.length); }),
        s.kind !== 'text' ? viewField('ხედი', s.view, v => { s.view = v; s.steps.forEach(x => { x.state = {}; }); }) : '', stepped() ? steps(s) : '', s.kind === 'steps' ? select('სურათი რომელ მხარეს დგას', s.side, [['left', 'მარჯვნივ, ტექსტი მარცხნივ'], ['right', 'მარცხნივ, ტექსტი მარჯვნივ']], v => { s.side = v; }) : '',
        field('რამდენად სანდოა', s.trust, v => { s.trust = v; }, {rows: 3}), grounds('მონაკვეთის ფონი', s.ground ?? null, v => { s.ground = v; }, 'ამბისა'), el('label', {class: 'check'}, el('input', {type: 'checkbox', checked: s.hidden, onchange: e => { s.hidden = e.target.checked; keep(); plan(); }}), ' დამალვა: ფურცელში რჩება, გვერდზე არ ჩანს'), s.origin == null ? el('button', {type: 'button', class: 'under', onclick: () => { S.sections.splice(at, 1); at = S.sections.length ? Math.max(0, at - 1) : 'open'; keep(); draw(); }}, 'მონაკვეთის წაშლა') : '');
    }
  }
  const canTravel = s => { const v = typeof s.view === 'number' ? saved.find(x => x.id === s.view) : s.view; return !v || C.forms[v.form]?.travels; };

  /* the picture of this part: what is chosen here is written into the story */
  async function picture() {
    free(); const h = at === 'end' ? null : holder(), v0 = h?.view; if (v0 == null) { sight.replaceChildren(el('p', {class: 'wait'}, at === 'end' || S.sections[at]?.kind === 'text' || at === 'open' && h.kind === 'poster' ? 'ამ ნაწილს სურათი არ აქვს.' : 'აირჩიეთ ხედი და სურათი აქ გამოჩნდება.')); return; }
    const here = at, mark = sight.dataset.n = String(Math.random()), v = await viewOf(v0), got = await dataOf(v); if (!alive || sight.dataset.n !== mark) return;
    const x = stepped() ? h.steps[Math.min(step, h.steps.length - 1)] : null, hold = el('div'); sight.replaceChildren(el('p', {class: 'which'}, x ? `სურათი ${step + 1}-ე ნაბიჯზე` : 'სურათი'), hold); let first = true;
    made = explorer(hold, {got, view: {...v, state: {...v.state, ...x?.state}}, catalogue: C, passages, link, level: 'h2', changed: ({form: f, state}) => {
      if (first) { first = false; return; } if (here !== at) return; const clean = Object.fromEntries(Object.entries(state).filter(([, z]) => z != null));
      if (f !== v.form) { h.view = {...v, form: f, state: x ? {} : clean}; v.form = f; const can = new Set(C.forms[f].controls.map(c => c.name)); h.steps?.forEach(s => { s.state = Object.fromEntries(Object.entries(s.state).filter(([k]) => can.has(k))); }); if (x) x.state = clean; if (h.kind === 'travel' && !C.forms[f].travels) { h.kind = 'explore'; app.say('ეს სურათი გადახვევას ვერ მიჰყვება, ამიტომ მონაკვეთი თავისუფალი გახდა.'); } keep(); plan(); fields(); return; }
      if (x) x.state = clean; else h.view = {...v, state: clean}; keep();
    }});
  }

  const body = () => { const b = copy(S); b.sections.forEach(s => { if (!s.ground) s.ground = null; }); delete b.id; return b; };
  function head() {
    const n = from ? D.filter(d => !d).length : 0;
    top.replaceChildren(el('div', {}, el('h1', {}, S.title || (from ? 'მონახაზის შემოწმება' : 'ახალი ამბავი')), el('p', {class: 'intro'}, from ? `დაწერა: ${from.maker}. ${n ? `გადასაწყვეტია ${n} მონაკვეთი.` : 'ყველა მონაკვეთზე გადაწყვიტეთ. ახლა შეგიძლიათ შეინახოთ.'}` : old ? `№${old.id} ამბის ახალი ვერსია. ძველი ადგილზე დარჩება.` : 'ამბავი შენახული ხედებისგან იწყობა.')), el('div', {class: 'do'},
      app.act('ნახვა', preview, 'under', 'იხსნება'), Object.assign(app.act('შენახვა', save, 'go', 'მოწმდება'), {disabled: n > 0}), told ? el('button', {type: 'button', class: 'under', onclick: () => { sessionStorage.removeItem(key); told = false; at = 'open'; start(); draw(); }}, 'ცვლილებების გაუქმება') : ''));
  }
  async function preview() {
    const r = await app.post('visual/preview', {story: {...body(), proposal: null}}); free(); desk.hidden = top.hidden = true; show.hidden = false; telling(true);
    const y = scrollY, back = el('button', {type: 'button', onclick: () => { look?.destroy(); look = null; show.hidden = true; show.replaceChildren(); telling(false); desk.hidden = top.hidden = false; draw(); scrollTo(0, y); }}, 'უკან რედაქტორში'); placed(show, () => { look = story(show, {body: r.story, data: r.data, catalogue: C, passages, link, back}); scrollTo(0, 0); });
  }
  async function save() {
    const r = from ? await app.post(`visual/proposals/${from.id}/story`, {story: body(), decisions: D}) : await app.post('visual/stories', {story: body(), replaces: old?.id ?? null});
    sessionStorage.removeItem(key); app.say(`შენახულია ამბავი №${r.story}.`); app.go(`#/stories/${r.story}`);
  }
  function draw() { head(); plan(); fields(); picture().catch(e => sight.replaceChildren(el('p', {class: 'wait'}, e.message))); }
  draw(); if (told) app.say('აღდგა ცვლილებები, რომლებიც არ შეგინახავთ.');
  return {destroy() { alive = false; free(); look?.destroy(); }};
}
