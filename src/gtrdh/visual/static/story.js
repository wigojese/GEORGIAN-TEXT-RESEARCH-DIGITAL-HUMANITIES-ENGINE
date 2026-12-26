/* A story: sections in the order the argument needs, each with its own way of scrolling. */
import {el, capitals, still, setCalm, marked, numbered} from './core.js';
import {picture, explorer, proof, method, whole, control, FAMILY} from './view.js';
import * as scroll from './scroll.js';

export function story(box, {body, data, catalogue, passages, link, back, research, note}) {
  scroll.screen(); const stops = [], kill = [], got = v => data[v.runs.join('-')];
  const root = el('article', {class: 'story ' + body.display, style: `--ground:${body.colour}`}), drawer = el('aside', {class: 'drawer', hidden: true, 'aria-label': 'ადგილები ტექსტში'}); let from = null;
  const close = () => { if (drawer.hidden) return; drawer.hidden = true; from?.focus?.({preventScroll: true}); };
  async function show(view, state) {
    const list = el('div', {class: 'proof'}), shut = el('button', {type: 'button', onclick: close}, 'დახურვა'); if (drawer.hidden) from = document.activeElement;
    drawer.replaceChildren(shut, el('h3', {}, 'ადგილები ტექსტში'), list); drawer.hidden = false; drawer.scrollTop = 0; await proof(list, {got: got(view), view, form: view.form, state: whole(catalogue, view.form, state), passages, link});
  }
  const onKey = e => { if (e.key === 'Escape') { close(); menu(false); } }; addEventListener('keydown', onKey); kill.push(() => removeEventListener('keydown', onKey));

  /* a picture inside the story: what the reader presses there lasts until the next step */
  function pic(hold, view, state) {
    let mine = state; const p = picture(hold, {got: got(view), view, state, passages, catalogue, press: patch => { mine = {...mine, ...patch}; p.set(mine); const F = FAMILY[got(view).family][view.form]; !F.own && Object.values(patch).some(v => v != null) && !(F.keeps?.(mine)) ? show(view, mine) : close(); }});
    kill.push(p.destroy); return {...p, set(s) { mine = s; p.set(s); }, get now() { return mine; }};
  }
  const more = (view, get) => el('div', {class: 'do', style: 'padding:0 var(--gut)'}, el('button', {type: 'button', class: 'under', onclick: () => show(view, get())}, 'ადგილები ტექსტში'), research ? el('a', {class: 'under', href: research(view, view.state), onclick: e => { e.currentTarget.href = research(view, get()); }, style: 'color:inherit;display:flex;align-items:center'}, 'ამ ხედის კვლევა') : '');
  const known = view => el('div', {class: 'v', style: 'padding:0 var(--gut);max-width:calc(var(--read) + 2*var(--gut))'}, method(got(view), view.form, catalogue));

  const KIND = {
    text: () => [],
    steps(s) {
      if (innerWidth <= 860 && FAMILY[got(s.view).family][s.view.form].own) return KIND.pair(s, ' tall');       // two texts do not fit a stage on a phone, so they stand one after another
      const text = el('div', {class: 'say'}, s.steps.map(x => el('p', {}, x.text))), hold = el('div', {class: 'stick ' + s.view.form}), area = el('div', {class: 'steps ' + s.side}, s.side === 'right' ? [hold, text] : [text, hold]); if (innerWidth <= 860) area.prepend(hold);
      let p; const at = i => ({...s.view.state, ...s.steps[i].state});
      kill.push(() => {}); stops.push(() => { p = pic(hold, s.view, at(0)); kill.push(scroll.steps(area, [...text.children], i => { [...text.children].forEach((e, k) => e.classList.toggle('on', k === i)); p.set(at(i)); })); });
      return [area, more(s.view, () => p.now), known(s.view)];
    },
    travel(s) {
      const hold = el('div', {style: 'min-height:0'}), out = el('output', {}), range = el('input', {type: 'range', min: 0, max: 400, value: 0, 'aria-label': 'ადგილი ტექსტში'}), stage = el('div', {class: 'stick'}, el('div', {class: 'where'}, out, range), hold), area = el('div', {class: 'travel', style: 'height:calc(var(--screen)*4)'}, stage); let p;
      stops.push(() => { p = pic(hold, s.view, s.view.state); const t = scroll.travel(area, stage, x => { const w = p.progress(x); if (w) { out.textContent = w; range.setAttribute('aria-valuetext', w); } range.value = Math.round(x * 400); }); range.addEventListener('input', () => t.go(range.value / 400)); kill.push(t.stop); });
      return [area, more(s.view, () => p.now), known(s.view)];
    },
    across(s) {
      const row = el('div', {class: 'row', tabindex: 0, role: 'group', 'aria-label': `${s.title}. ისრებით გადადით შემდეგ სურათზე`}), n = s.steps.length, count = el('b', {}), prev = el('button', {type: 'button'}, 'წინა'), next = el('button', {type: 'button'}, 'შემდეგი'); let a, ps = [];
      row.append(...s.steps.map(x => el('div', {class: 'panel'}, el('div', {style: 'min-height:0;min-width:0'}), el('p', {}, x.text))));
      stops.push(() => { ps = s.steps.map((x, i) => pic(row.children[i].firstChild, s.view, {...s.view.state, ...x.state})); a = scroll.across(row, i => { count.textContent = `${i + 1} / ${n}`; prev.disabled = !i; next.disabled = i === n - 1; }); prev.onclick = () => a.go(a.at() - 1); next.onclick = () => a.go(a.at() + 1); });
      return [el('div', {class: 'across'}, el('div', {class: 'move'}, prev, count, next, el('span', {}, 'ეს მონაკვეთი გვერდზე იკითხება, მერე ტექსტი ისევ ქვემოთ გრძელდება')), row), more(s.view, () => ps[a?.at() ?? 0].now), known(s.view)];
    },
    pair(s, how = '') {
      const box = el('div', {class: 'abreast n' + s.steps.length + how}, s.steps.map(x => el('figure', {}, el('div', {class: 'hold'}), el('figcaption', {}, x.text)))); let ps = [];
      stops.push(() => { ps = s.steps.map((x, i) => pic(box.children[i].firstChild, s.view, {...s.view.state, ...x.state})); });
      return [box, more(s.view, () => ps[0].now), known(s.view)];
    },
    explore(s) { const hold = el('div'); stops.push(() => { const x = explorer(hold, {got: got(s.view), view: s.view, catalogue, passages, link}); kill.push(x.destroy); }); return [hold]; },
  };

  const secs = body.sections.map((s, i) => el('section', {class: 'sec' + (s.ground ? ' field' : ''), style: s.ground ? `--ground:${s.ground}` : null, id: `sec-${i + 1}`, 'aria-labelledby': `sec-h-${i + 1}`}, el('header', {}, el('h2', {id: `sec-h-${i + 1}`, tabindex: -1}, s.title), s.text ? el('p', {}, s.text) : ''), KIND[s.kind](s), s.trust ? el('p', {class: 'trust'}, el('b', {}, 'რამდენად სანდოა: '), s.trust) : ''));
  const here = el('button', {type: 'button', 'aria-expanded': 'false'}, ''), runs = el('span', {class: 'run', 'aria-hidden': 'true'}, secs.map(() => el('i'))), list = el('div', {class: 'story-list', hidden: true}, el('ol', {}, body.sections.map((s, i) => el('li', {}, el('button', {type: 'button', onclick: () => { menu(false); jump(i); }}, s.title)))));
  const menu = on => { list.hidden = !on; here.setAttribute('aria-expanded', String(on)); }, jump = i => { secs[i].scrollIntoView({behavior: 'instant'}); secs[i].querySelector('h2').focus({preventScroll: true}); }; here.onclick = () => menu(list.hidden);
  /* the first screen: words, or the material itself */
  const o = body.opening ?? {kind: 'poster'}, head = el('h1', {'aria-label': body.title}, body.display === 'thin' ? body.title : capitals(body.title)), words = el('div', {class: 'lead-in'}, el('p', {class: 'ask'}, body.question), el('p', {class: 'lead'}, body.introduction)), sight = el('div', {class: 'sight'});
  if (o.kind === 'passage') stops.push(async () => {
    const v = o.view, F = FAMILY[got(v).family];
    if (F.opens) { const S = whole(catalogue, v.form, v.state), D = got(v).data, x = F.opens(D, S, await passages(F.opening(D, S))); if (x) sight.append(el('blockquote', {}, x.body), el('small', {}, x.under)); return; }
    const p = F.evidence(got(v).data, v, whole(catalogue, v.form, v.state), v.form)?.[0], q = p && (await passages([p.place]))(p.place); if (!q?.text) return;
    const [no, skip] = numbered(q.text); sight.append(el('blockquote', {}, marked(q.text.slice(skip), q.from + skip, p.marks)), el('small', {}, [q.title, no && `სტროფი ${no}`].filter(Boolean).join(', ')));
  });
  else if (o.view) stops.push(() => {        // the lists do the same as a press in the picture, where the parts are too thin for a finger
    const v = {...o.view, bare: true}, hold = el('div', {class: 'sight-pic'}), lists = el('div', {class: 'turn'}); sight.append(hold, lists); let mine = v.state;
    const press = patch => { mine = {...mine, ...patch}; p.set(mine); fill(); }, p = picture(hold, {got: got(v), view: v, state: mine, passages, catalogue, press});
    const fill = () => { const i = [...lists.children].findIndex(e => e.contains(document.activeElement)); lists.replaceChildren(...catalogue.forms[v.form].controls.filter(c => c.kind === 'one').map(c => control(c, got(v), whole(catalogue, v.form, mine), press)).filter(Boolean)); if (i >= 0) lists.children[i]?.querySelector('select')?.focus({preventScroll: true}); }; fill(); kill.push(p.destroy);
  });
  const calm = el('button', {type: 'button', class: 'calm', 'aria-pressed': String(still()), onclick: () => { setCalm(!still()); calm.setAttribute('aria-pressed', String(still())); }}, 'მოძრაობის გარეშე'); list.append(calm);
  root.append(el('nav', {class: 'story-bar', 'aria-label': 'მონაკვეთები'}, back ?? '', here, runs, list),
    el('header', {class: 'open ' + o.kind}, head, o.view ? sight : '', words), ...secs,
    el('footer', {class: 'close'}, body.conclusion ? [el('h2', {}, 'რა ირკვევა'), el('p', {class: 'last'}, body.conclusion)] : '', el('h2', {}, 'რას ვერ ამბობს ეს მასალა'), el('ul', {}, body.limitations.map(x => el('li', {}, x))), body.proposal ? el('p', {}, 'ამბის პირველი მონახაზი პროგრამამ ან ენობრივმა მოდელმა შეადგინა. ყოველი მონაკვეთი ადამიანმა ნახა და მიიღო.') : '', note ? el('p', {}, note) : ''), drawer);
  box.replaceChildren(root); let alive = true; kill.push(() => { alive = false; });
  const mount = () => { if (!alive || !stops.length) return; stops.shift()(); setTimeout(mount); }; const first = o.view ? stops.pop() : null; const face = root.querySelector('.open'), started = Promise.resolve(first?.()).catch(() => {}); face.style.visibility = 'hidden'; face.getBoundingClientRect();       // the letters and the passage come first, or the title would jump under the eye
  Promise.race([Promise.all([started, document.fonts.ready]), new Promise(r => setTimeout(r, 900))]).then(() => { face.style.visibility = ''; });
  mount();       // the first screen at once, the rest one after another, so that no long task holds the page
  let last; kill.push(scroll.track(secs, (i, at, h) => { const t = i < 0 ? `${secs.length} მონაკვეთი` : `${i + 1} / ${secs.length}  ${body.sections[i].title}`; if (t !== last) { last = here.textContent = t; if (!drawer.hidden && !drawer.contains(document.activeElement)) close(); } [...runs.children].forEach((e, k) => { e.style.setProperty('--p', at[k] * 100 + '%'); e.style.setProperty('--f', h[k]); }); }));
  return {destroy() { kill.forEach(f => f()); }, jump};
}
