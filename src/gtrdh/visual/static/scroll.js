/* What scrolling does, one behaviour for each kind of section. The browser scrolls; nothing here moves the page by itself or catches the wheel. */
import {still, narrow} from './core.js';
const live = new Set();
/* The height of the screen in pixels, measured again only when the width changes: on a phone the address bar must not shake the page. */
let wide = 0;
export function screen() { if (innerWidth === wide) return; wide = innerWidth; document.documentElement.style.setProperty('--screen', innerHeight + 'px'); }
let asked = false;
const run = () => { asked = false; for (const f of live) f(); }, ask = () => { if (!asked) { asked = true; requestAnimationFrame(run); } };
addEventListener('scroll', ask, {passive: true}); addEventListener('resize', () => { const w = wide; screen(); if (w !== wide) ask(); });
/* f runs with the scroll only while the element is near the screen */
export function near(node, f) {
  const o = new IntersectionObserver(([e]) => { if (e.isIntersecting) { live.add(f); f(); } else { f(); live.delete(f); } }, {rootMargin: '60% 0px'}); o.observe(node);
  return () => { o.disconnect(); live.delete(f); };
}
export function always(f) { live.add(f); f(); return () => live.delete(f); }
/* Steps: the last paragraph whose top passed the line. Going back runs the same steps in reverse. */
export function steps(box, items, on) {
  let now = null;
  return near(box, () => { const line = innerHeight * (narrow() ? .86 : .62); let i = 0; items.forEach((p, k) => { if (p.getBoundingClientRect().top < line) i = k; }); if (i !== now) { now = i; on(i); } });
}
/* Travel: 0 when the stage sticks, 1 when it lets go. */
export function travel(box, stage, on) {
  let was = null;
  const at = () => { const r = box.getBoundingClientRect(), top = parseFloat(getComputedStyle(stage).top) || 0, t = Math.min(1, Math.max(0, (top - r.top) / Math.max(1, r.height - stage.offsetHeight))); return still() ? Math.round(t * 10) / 10 : Math.round(t * 400) / 400; };
  const stop = near(box, () => { const t = at(); if (t !== was) { was = t; on(t); } });
  return {stop, go(t) { const r = box.getBoundingClientRect(), top = parseFloat(getComputedStyle(stage).top) || 0; scrollTo({top: scrollY + r.top - top + t * (r.height - stage.offsetHeight), behavior: 'instant'}); }};
}
/* Across: an ordinary box with its own sideways scroll. Finger, trackpad, arrow keys and buttons; the wheel keeps moving the page down. */
export function across(row, on) {
  const panels = [...row.children], at = () => { const x = row.scrollLeft + row.clientWidth * .3; let i = 0; panels.forEach((p, k) => { if (p.offsetLeft - row.offsetLeft <= x) i = k; }); return row.scrollLeft + row.clientWidth > row.scrollWidth - 4 ? panels.length - 1 : i; };
  let now = null; const tell = () => { const i = at(); if (i !== now) { now = i; on(i); } };
  const go = i => { const k = Math.min(panels.length - 1, Math.max(0, i)); row.scrollTo({left: panels[k].offsetLeft - row.offsetLeft - parseFloat(getComputedStyle(row).paddingLeft), behavior: still() ? 'instant' : 'smooth'}); };
  row.addEventListener('scroll', tell, {passive: true});
  row.addEventListener('keydown', e => { const d = {ArrowRight: 1, ArrowLeft: -1}[e.key]; if (d && e.target === row && !narrow()) { e.preventDefault(); go(now + d); } });
  tell(); return {go, at: () => now};
}
/* Where the reader is: number of the section and the part of it already read. */
export function track(sections, on) {
  return always(() => { const line = innerHeight * .5, at = sections.map(s => { const r = s.getBoundingClientRect(); return Math.min(1, Math.max(0, (line - r.top) / Math.max(1, r.height))); }); let i = -1; at.forEach((t, k) => { if (t > 0) i = k; }); on(i, at, sections.map(s => s.offsetHeight)); });
}
