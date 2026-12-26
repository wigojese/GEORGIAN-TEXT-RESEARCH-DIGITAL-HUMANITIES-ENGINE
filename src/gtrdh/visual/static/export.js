/* A picture as one file that opens anywhere: the same drawing with its letters and styles inside. */
import {el, sv} from './core.js';
export function save(name, type, body) {
  name = name.normalize(); const url = URL.createObjectURL(body instanceof Blob ? body : new Blob([body], {type})), a = el('a', {href: url, download: name.replace(/[\\/:*?"<>|]+/g, ' ')});
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 5000);
}
const cell = v => { if (typeof v === 'string' && /^\d[\d\u00a0]*(,\d+)?$/.test(v)) v = Number(v.replaceAll('\u00a0', '').replace(',', '.')); let s = typeof v === 'number' ? String(v) : String(v ?? ''); if (typeof v !== 'number' && /^[=+\-@\t\r]/.test(s) && !/^-?[\d\u00a0,.]+%?$/.test(s)) s = `'${s}`; return /[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s; };
export const csv = (head, rows) => '\ufeff' + [head, ...rows].map(r => r.map(cell).join(',')).join('\r\n');

const as64 = async url => { const b = await (await fetch(url)).blob(); return new Promise(ok => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(b); }); };
let sheet;
async function styles() {
  if (sheet) return sheet;
  const home = new URL('visual.css', import.meta.url); let css = await (await fetch(home)).text();
  for (const [whole, name] of css.matchAll(/url\(["']?([^"')]+\.woff2)["']?\)/g)) css = css.replace(whole, `url(${await as64(new URL(name, home))})`);
  return sheet = css;
}
export async function vector(pic, title, foot) {
  const w = Math.ceil(pic.clientWidth), h = Math.ceil(pic.scrollHeight), copy = pic.cloneNode(true), drawn = [...pic.querySelectorAll('canvas')], css = await styles(), top = 56, end = 44;
  copy.querySelectorAll('canvas').forEach((c, i) => c.replaceWith(el('img', {alt: '', src: drawn[i].toDataURL(), style: 'position:absolute;inset:0;width:100%;height:100%'})));
  copy.querySelectorAll('.go,.hit').forEach(e => e.remove()); copy.style.cssText = `width:${w}px;height:${h}px`;
  const root = el('div', {class: 'v', style: `background:#fff;padding:0 24px;font-family:var(--sans);color:var(--ink);width:${w + 48}px;height:${h + top + end}px`}, el('div', {style: `height:${top}px;font:700 22px/${top}px var(--sans);white-space:nowrap;overflow:hidden`}, title), copy, el('div', {style: `font-size:13px;line-height:${end}px;color:var(--mid);white-space:nowrap;overflow:hidden`}, foot));
  const out = sv('svg', {width: w + 48, height: h + top + end, viewBox: `0 0 ${w + 48} ${h + top + end}`}, sv('title', {}, title), sv('style', {}, css), sv('foreignObject', {width: '100%', height: '100%'}, root));
  return new XMLSerializer().serializeToString(out);
}
export async function raster(pic, title, foot, scale = 2) {
  const text = await vector(pic, title, foot), img = new Image(); await new Promise((ok, no) => { img.onload = ok; img.onerror = () => no(new Error('ბრაუზერმა სურათი ვერ დახატა. სცადეთ SVG.')); img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(text)}`; });
  await new Promise(ok => setTimeout(ok, 120));                       // the letters inside the picture are read after the picture itself
  const c = el('canvas', {width: img.width * scale, height: img.height * scale}); c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
  return new Promise((ok, no) => c.toBlob(b => b ? ok(b) : no(new Error('ბრაუზერმა სურათი ვერ დახატა. სცადეთ SVG.')), 'image/png'));
}
