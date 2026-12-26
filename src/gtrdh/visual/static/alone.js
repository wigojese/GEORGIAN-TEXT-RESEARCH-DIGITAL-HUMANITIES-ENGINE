/* The copy that opens without the program: a story, or one view after another. Everything it reads is in data.json. */
import {el} from './core.js';
import {explorer} from './view.js';
import {story} from './story.js';
import {screen} from './scroll.js';
const main = document.getElementById('main');
try {
  const x = await (await fetch('data.json')).json(), passages = async () => ([d, a, b]) => { const p = x.passages[`${d}:${a}:${b}`]; return p && {title: p[0], from: p[1], text: p[2]}; };
  screen(); const note = x.private ? 'ეს ასლი ავტორისთვის არის: ტექსტები მოჭრილი არ არის, ამიტომ სხვას ნუ გადასცემთ.' : '';
  if (x.story) window.STORY = story(main, {body: x.story, data: x.data, catalogue: x.catalogue, passages, note});
  else { main.replaceChildren(); window.VIEWS = x.views.map(v => { const hold = el('div'), box = el('section', {class: 'v'}, el('h2', {}, v.title), v.question ? el('p', {}, v.question) : '', hold); main.append(box); return explorer(hold, {got: x.data[v.runs.join('-')], view: v, catalogue: x.catalogue, passages}); }); }
} catch (e) { console.error(e); main.replaceChildren(el('p', {}, 'მონაცემები ვერ ჩაიტვირთა. გახსენით საქაღალდე სერვერიდან და არა ფაილად, მაგალითად: python3 -m http.server')); }
