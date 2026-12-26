"use strict";
/* The page of the research interface. All text from the server is set as text, never as markup;
   the only markup taken over are the pictures and the preview of a report, which the server escapes. */

let S;                                             // names, sections and methods, loaded once
const main = document.getElementById("main"), nav = document.getElementById("nav"), tip = document.getElementById("tip"), sayBox = document.getElementById("say");

// ---------- small helpers ----------
function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (k === "value" || k === "checked" || k === "disabled") e[k] = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(9)) if (kid !== null && kid !== undefined && kid !== false) e.append(kid);
  return e;
}
const params = o => { const p = new URLSearchParams(); for (const [k, v] of Object.entries(o)) for (const x of [v].flat()) if (x !== null && x !== undefined && x !== "") p.append(k, x); return p.toString(); };
async function api(path, options) {
  let r;
  try { r = await fetch("/api/" + path, options); } catch { throw new Error("პროგრამა აღარ პასუხობს. შეამოწმეთ, ისევ გაშვებულია თუ არა."); }
  if (!r.ok) {
    let m = `შეცდომა ${r.status}`;
    try { const j = await r.json(); m = j.message || (j.detail ? "მოთხოვნა არასწორად არის შევსებული." : m); } catch { /* no message came */ }
    throw new Error(m);
  }
  return r;
}
const get = async path => (await api(path)).json();
const post = async (path, body) => (await api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}) })).json();
let sayTimer;
function say(text, bad) {
  sayBox.textContent = text; sayBox.className = bad ? "bad" : ""; sayBox.hidden = false;
  clearTimeout(sayTimer); sayTimer = setTimeout(() => { sayBox.hidden = true; }, bad ? 9000 : 4500);
}
/* A button that cannot be pressed twice while its work runs. */
function act(label, fn, cls, busy) {
  const b = h("button", { type: "button", class: cls }, label);
  b.addEventListener("click", async () => {
    b.disabled = true; if (busy) b.textContent = busy;
    try { await fn(b); } catch (e) { say(e.message, true); } finally { b.disabled = false; b.textContent = label; }
  });
  return b;
}
const num = x => {
  if (x === null || x === undefined) return "-";
  if (Number.isInteger(x)) return String(x).replace(/\B(?=(\d{3})+$)/g, "\u00a0");
  const a = Math.abs(x);
  if (a < 1e-9) return "0";
  const s = a >= 100 ? x.toFixed(0) : a >= 10 ? x.toFixed(1) : a >= 0.1 ? x.toFixed(2) : x.toPrecision(2);
  return (s.includes("e") ? s : s.replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "")).replace(".", ",");
};
const val = v => S.values[v] ?? (typeof v === "string" && /^[\w:-]+(, ?[\w:-]+)+$/.test(v) ? v.split(/, ?/).map(x => S.values[x] ?? x).join(", ") : v);
const MONTHS = "იან თებ მარ აპრ მაი ივნ ივლ აგვ სექ ოქტ ნოე დეკ".split(" ");           // not every browser knows Georgian dates
const day = t => { if (!t) return ""; const d = new Date(t), two = n => String(n).padStart(2, "0"); return `${d.getDate()} ${MONTHS[d.getMonth()]}. ${d.getFullYear()}, ${two(d.getHours())}:${two(d.getMinutes())}`; };
const go = hash => { location.hash = hash; };
const field = (label, input) => h("label", null, h("span", null, label), input);
const check = (label, on, change) => h("label", { class: "check" }, h("input", { type: "checkbox", checked: on, onchange: e => change(e.target.checked) }), label);
const select = (options, value, change) => { const s = h("select", { onchange: e => change && change(e.target.value) }, options.map(([v, t]) => h("option", { value: v }, t))); s.value = value ?? options[0]?.[0] ?? ""; return s; };
const link = (text, hash) => h("a", { href: hash }, text);
const toText = (doc, at) => `#/reader/${doc}${at === undefined || at === null ? "" : "@" + at}`;

// ---------- pictures ----------
function picture(svg) {
  const box = h("div");
  box.innerHTML = svg;
  for (const m of box.querySelectorAll(".m")) {
    m.querySelector("title")?.remove();
    if (m.dataset.doc) { m.setAttribute("tabindex", "0"); m.setAttribute("role", "link"); m.setAttribute("aria-label", m.dataset.tip); }
  }
  return box;
}
document.addEventListener("pointermove", e => {
  const m = e.target.closest?.("[data-tip]");
  if (!m) { tip.hidden = true; return; }
  tip.textContent = m.dataset.tip; tip.hidden = false;
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.min(e.clientX + 14, innerWidth - r.width - 8) + "px";
  tip.style.top = (e.clientY + 18 + r.height > innerHeight ? e.clientY - r.height - 10 : e.clientY + 18) + "px";
});
document.addEventListener("focusin", e => {
  const m = e.target.closest?.(".m[data-tip]");
  if (!m) return;
  const r = m.getBoundingClientRect();
  tip.textContent = m.dataset.tip; tip.hidden = false; tip.style.left = Math.max(8, r.left) + "px"; tip.style.top = r.bottom + 6 + "px";
});
document.addEventListener("focusout", () => { tip.hidden = true; });
const follow = e => { const m = e.target.closest?.(".m[data-doc]"); if (m) go(toText(m.dataset.doc, m.dataset.at)); };
main.addEventListener("click", follow);
main.addEventListener("keydown", e => { if (e.key === "Enter") follow(e); });

// ---------- tables ----------
const PLACE = { start: "document", first: "document", last: "document", other_start: "other_document" };
function cell(row, key, only) {
  const v = row[key], doc = row[PLACE[key]] ?? (PLACE[key] === "document" ? only : null);
  if (PLACE[key] && doc && typeof v === "number") return link(num(v), toText(doc, v));
  if (Array.isArray(v) && PLACE[key] && v.length === 2) return link(num(v[1]), toText(v[0], v[1]));
  if (key === "document" || key === "other_document") return link("№" + v, toText(v));
  if (v === null || v === undefined) return "-";
  if (typeof v === "boolean") return v ? "კი" : "არა";
  if (typeof v === "number") return num(v);
  if (Array.isArray(v)) return v.slice(0, 12).map(x => typeof x === "object" && x ? flat(x) : typeof x === "number" ? num(x) : val(x)).join(", ") + (v.length > 12 ? " …" : "");
  if (typeof v === "object") return flat(v);
  return val(v);
}
const flat = o => Object.entries(o).slice(0, 8).map(([k, v]) => `${S.columns[k] ?? val(k)} ${typeof v === "number" ? num(v) : Array.isArray(v) ? v.map(x => typeof x === "object" && x ? flat(x) : x).join(" ") : typeof v === "object" && v ? flat(v) : val(v)}`).join("; ") + (Object.keys(o).length > 8 ? " …" : "");
const NOT_SHOWN = new Set(["places", "letters", "clause", "signals", "what", "closed"]);
function grid(t, only) {
  let rows = t.rows, shown = 25, key = null, down = true;
  const cols = t.columns.filter(c => !NOT_SHOWN.has(c)), body = h("tbody"), more = h("div", { class: "bar" });
  const draw = () => {
    body.replaceChildren(...rows.slice(0, shown).map(r => h("tr", null, cols.map(c => { const v = cell(r, c, only); return h("td", { class: typeof r[c] === "number" ? "n" : String(v).length > 40 ? "long" : null }, v); }))));
    more.replaceChildren(...(shown < rows.length ? [act(`კიდევ ${Math.min(100, rows.length - shown)}`, () => { shown += 100; draw(); })] : []), h("small", { class: "wait" }, t.total > rows.length ? `ჩატვირთულია პირველი ${num(rows.length)} სტრიქონი ${num(t.total)}-დან. სრული ცხრილი ექსპორტშია.` : ""));
  };
  const sort = c => {
    down = key === c ? !down : true; key = c;
    const s = down ? -1 : 1;
    rows = [...t.rows].sort((a, b) => { const x = a[c], y = b[c]; return x === null || x === undefined ? 1 : y === null || y === undefined ? -1 : typeof x === "number" && typeof y === "number" ? s * (x - y) : -s * String(x).localeCompare(String(y), "ka"); });
    draw();
  };
  draw();
  return h("div", null, h("div", { class: "scroll", tabindex: "0", role: "region", "aria-label": t.title }, h("table", null, h("caption", null, `${t.title}, ${num(t.total)} სტრიქონი`), h("thead", null, h("tr", null, cols.map(c => h("th", { scope: "col" }, h("button", { type: "button", onclick: () => sort(c) }, S.columns[c] ?? c))))), body)), more);
}

// ---------- choosing texts ----------
let docs;
const allDocs = async fresh => (docs = !docs || fresh ? await get("documents") : docs);
function picker(list, { many = true, chosen = [], change } = {}) {
  const on = new Set(chosen), ul = h("ul"), count = h("span"), name = "p" + Math.random().toString(36).slice(2);
  const find = h("input", { type: "search", placeholder: "სათაური ან ავტორი", "aria-label": "ტექსტის ძებნა", oninput: () => draw() });
  const hits = () => { const q = find.value.trim().toLowerCase(); return list.filter(d => !q || `${d.id} ${d.title} ${d.author ?? ""} ${val(d.period) ?? ""}`.toLowerCase().includes(q)); };
  const tell = () => { count.textContent = on.size ? `არჩეულია ${on.size}` : "არცერთი"; change?.([...on]); };
  const draw = () => {
    const now = hits();
    ul.replaceChildren(...[...now].sort((a, b) => on.has(b.id) - on.has(a.id)).slice(0, 200).map(d => h("li", null, h("label", null,
      h("input", { type: many ? "checkbox" : "radio", name, checked: on.has(d.id), onchange: e => { if (!many) on.clear(); e.target.checked ? on.add(d.id) : on.delete(d.id); tell(); } }),
      h("span", null, d.title, " ", h("small", null, [d.author, d.words ? num(d.words) + " სიტყვა" : null].filter(Boolean).join(", ")))))));
  };
  draw(); tell();
  return Object.assign(h("div", { class: "picker" }, find, ul, h("div", { class: "foot" }, count, many && h("button", { type: "button", class: "plain", onclick: () => { hits().forEach(d => on.add(d.id)); draw(); tell(); } }, "ყველა"), h("button", { type: "button", class: "plain", onclick: () => { on.clear(); draw(); tell(); } }, "გასუფთავება"))), { chosen: () => [...on] });
}

// ---------- pages ----------
const head = s => [h("h1", null, s.title), h("p", { class: "intro" }, s.intro)];
const runItem = r => h("li", null, link(`${r.name} №${r.run}`, `#/run/${r.run}`), r.status !== "succeeded" ? h("div", null, `${val(r.status)}. ${r.error ?? ""}`) : null,
  h("div", null, r.titles, r.texts > 3 ? ` და კიდევ ${r.texts - Math.min(3, r.texts)}` : ""), h("small", null, [day(r.at), r.by, Object.entries(r.settings).filter(([, v]) => v !== "").map(([k, v]) => `${(S.settings[k] ?? k).replace(/ \(.*\)$/, "")}: ${val(v)}`).join("; ")].filter(Boolean).join(", ")));

/* Views and stories live in modules that load when they are first needed. */
let visual;
const visualPage = name => async (s, arg) => { visual ??= await import("/static/studio.js"); return visual[name]({ S, get, post, act, say, go, val, day, runItem }, s, arg, head(s)); };
const viewsOf = r => { const f = Object.values(S.visual.families).find(x => x.methods.includes(r.method)); return r.status === "succeeded" && f ? h("p", { class: "bar" }, h("a", { class: "go", href: `#/studio/${r.run}` }, "ხედის გახსნა")) : null; };

const pages = {
  studio: visualPage("studio"), stories: visualPage("stories"), saved: visualPage("saved"),
  async home(s) {
    const x = await get("home"), w = x.waiting;
    const open = [[w.claims, "მტკიცება ელოდება დადასტურებას", "#/reports"], [w.links, "კავშირი ტექსტებს შორის ელოდება გადაწყვეტილებას", "#/intertextuality"], [w.relations, "ურთიერთობა პერსონაჟებს შორის ელოდება შემოწმებას", "#/characters"], [w.editions, "ტექსტის გამოცემა უცნობია", "#/metadata"]].filter(q => q[0]);
    return [...head(s), h("p", null, `ბაზაშია ${num(x.documents)} ტექსტი, ${num(x.words)} სიტყვა და ${num(x.runs)} შენახული ანალიზი.`),
      h("div", { class: "two" },
        h("div", null, h("h2", null, "რა ელოდება თქვენს გადაწყვეტილებას"), open.length ? h("ul", { class: "runs" }, open.map(([n, t, to]) => h("li", null, link(`${num(n)} ${t}`, to)))) : h("p", null, "ახლა არაფერი."),
          x.problems.length ? [h("h2", null, "ფაილების ხარვეზები"), h("ul", { class: "runs" }, x.problems.map(p => h("li", null, link(`№${p.document} ${p.title}`, `#/metadata/${p.document}`), h("div", null, problem(p)))))] : null),
        h("div", null, h("h2", null, "ბოლო ანალიზები"), x.recent.length ? h("ul", { class: "runs" }, x.recent.map(runItem)) : h("p", null, "ანალიზი ჯერ არ გაშვებულა. ", link("დაიწყეთ ლექსიკით", "#/lexical"), ".")))];
  },
  async library(s) {
    const list = await allDocs(true), body = h("tbody"), count = h("span", { class: "wait" });
    const q = h("input", { type: "search", placeholder: "სათაური ან ავტორი", "aria-label": "ძებნა", oninput: () => draw() });
    const names = k => [["", k === "period" ? "ყველა პერიოდი" : "ყველა ჟანრი"], ...[...new Set(list.map(d => d[k]).filter(Boolean))].map(v => [v, val(v)])];
    const period = select(names("period"), "", () => draw()), genre = select(names("genre"), "", () => draw());
    period.setAttribute("aria-label", "პერიოდი"); genre.setAttribute("aria-label", "ჟანრი");
    const draw = () => {
      const f = list.filter(d => (!q.value || `${d.title} ${d.author}`.toLowerCase().includes(q.value.toLowerCase())) && (!period.value || d.period === period.value) && (!genre.value || d.genre === genre.value));
      count.textContent = `${num(f.length)} ტექსტი, ${num(f.reduce((a, d) => a + (d.words ?? 0), 0))} სიტყვა`;
      body.replaceChildren(...f.map(d => h("tr", { class: "pick" }, h("td", { class: "n" }, d.id), h("td", null, link(d.title, toText(d.id))), h("td", null, d.author ?? "უცნობი"), h("td", null, val(d.period) ?? "-"), h("td", null, val(d.genre) ?? "-"), h("td", { class: "n" }, num(d.words)), h("td", null, d.full || S.own_copies ? "სრულად" : "მხოლოდ ნაწყვეტი"), h("td", null, link("აღწერა", `#/metadata/${d.id}`)))));
    };
    draw();
    return [...head(s), h("div", { class: "bar" }, q, period, genre, count), h("div", { class: "scroll" }, h("table", null, h("thead", null, h("tr", null, ["№", "სათაური", "ავტორი", "პერიოდი", "ჟანრი", "სიტყვები", "კითხვა", ""].map(t => h("th", { scope: "col" }, t)))), body))];
  },
  async import(s) {
    const out = h("div"), file = h("input", { type: "file", accept: ".txt,.md,.html,.htm,.xml,.tei,.conllu,.docx,.doc,.pdf,.epub,.csv,.tsv,.json,.jsonl" });
    const form = extra => { const f = new FormData(); f.append("file", file.files[0]); for (const [k, v] of Object.entries(extra)) if (v) f.append(k, v); return f; };
    const looked = act("ფაილის შემოწმება", async () => {
      if (!file.files.length) throw new Error("ჯერ აირჩიეთ ფაილი.");
      if (file.files[0].size > S.max_upload) throw new Error("ფაილი დასაშვებზე დიდია.");
      const x = await (await api("inspect", { method: "POST", body: form({}) })).json();
      const t = {}, set = (k, tag = "input", p = {}) => (t[k] = h(tag, p));
      const rights = { may_show_full: false, may_export_derived: false, may_export_text: false };
      out.replaceChildren(h("h2", null, "რა წერია ფაილში"), h("p", null, `${num(x.characters)} ასო-ნიშანი${x.headings.length ? `, ${x.headings.length} სათაური` : ""}.`), x.problems.map(p => h("div", { class: "note" }, h("p", null, problem(p)))), h("div", { class: "text" }, h("p", null, x.text + (x.characters > x.text.length ? " …" : ""))),
        h("h2", null, "აღწერა და უფლებები"), h("p", null, "რაც არ იცით, ცარიელი დატოვეთ: ჩაიწერება, რომ არ შემოწმებულა. ყოველ შევსებულ ველს წყარო სჭირდება."),
        h("div", { style: "max-width:34rem" }, field("სათაური", set("title", "input", { value: x.hints.title ?? "" })), field("ავტორი", set("author")), field("გამოცემა, საიდანაც ტექსტი მოდის", set("edition")), field("სად წაიკითხეთ ეს ცნობები (წყარო)", set("source")),
          field("ენის პერიოდი", t.period = select([["", "აირჩიეთ"], ...S.periods.map(p => [p, val(p)])], "")), x.headings.length > 1 ? field("მხოლოდ ერთი ნაწარმოები კრებულიდან", t.section = select([["", "მთელი ფაილი"], ...x.headings.map((q, i) => [`#${i + 1}`, q])], "")) : null,
          field("რის საფუძველზე ინახავთ ამ ტექსტს (მაგალითად: საზოგადო საკუთრება, საკუთარი ასლი)", set("basis")), check("სრული ტექსტის ჩვენება ნებადართულია", false, v => { rights.may_show_full = v; }), check("დათვლილი შედეგების გაცემა ნებადართულია", false, v => { rights.may_export_derived = v; }), check("თვითონ ტექსტის გაცემა ნებადართულია", false, v => { rights.may_export_text = v; }),
          act("ბაზაში შეტანა", async () => {
            if (!t.title.value.trim() || !t.source.value.trim() || !t.basis.value.trim() || !t.period.value) throw new Error("შეავსეთ სათაური, წყარო, პერიოდი და შენახვის საფუძველი.");
            const m = {}, src = t.source.value.trim();
            for (const k of ["title", "author", "edition"]) if (t[k].value.trim()) m[k] = { status: "known", value: t[k].value.trim(), source: src };
            m.historical_period = { status: "uncertain", value: t.period.value, source: "მკვლევარმა მიუთითა იმპორტისას" };
            const now = new Date(), today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
            const r = await (await api("import", { method: "POST", body: form({ record: JSON.stringify({ metadata: m, rights: { basis: t.basis.value.trim(), checked_on: today, may_store: true, snippet_chars: 300, ...rights } }), period: t.period.value, section: t.section?.value }) })).json();
            docs = null; say(`შენახულია: №${r.document}, ${num(r.words)} სიტყვა.`); go(`#/metadata/${r.document}`);
          }, "go", "ინახება")));
    }, "go", "იკითხება");
    return [...head(s), h("div", { style: "max-width:34rem" }, field(`ფაილი (Word, PDF, EPUB, TEI, HTML, Markdown, ტექსტი), ${Math.floor(S.max_upload / 1e6)} მბ-მდე`, file), looked), out];
  },
  async metadata(s, id) {
    const list = await allDocs();
    const pick = field("ტექსტი", select([["", "აირჩიეთ"], ...list.map(d => [d.id, `${d.title}${d.author ? ", " + d.author : ""}`])], id ?? "", v => v && go(`#/metadata/${v}`)));
    pick.style.maxWidth = "34rem";
    if (!id) return [...head(s), pick];
    const d = await get(`documents/${id}`), seen = {};
    for (const m of d.metadata) (seen[m.field] ??= []).push(m);
    const what = select(Object.entries(S.fields), "edition"), value = h("input"), source = h("input"), status = select([["known", "ცნობილი"], ["uncertain", "სავარაუდო"], ["unknown", "ვეძებე და უცნობია"]], "known"), from = h("input", { type: "number" }), to = h("input", { type: "number" });
    const says = m => [m.value === null ? val(m.status) : String(val(m.value)), m.from !== null || m.to !== null ? ` (${m.from ?? ""}–${m.to ?? ""})` : "", m.status === "uncertain" ? `, ${val(m.certainty)}` : ""].join("");
    return [...head(s), pick, h("p", null, link("კითხვა", toText(id)), "  ", d.rights.may_export_text ? h("a", { href: `/api/documents/${id}/tei` }, "TEI ფაილი") : ""),
      d.problems.filter(p => p.severity !== "info").map(p => h("div", { class: "note" }, h("p", null, problem(p), p.start !== null ? [" ", link("ნახვა", toText(id, p.start))] : ""))),
      h("div", { class: "scroll" }, h("table", null, h("thead", null, h("tr", null, ["ველი", "ცნობა", "წყარო", "ჩაწერილია"].map(t => h("th", { scope: "col" }, t)))), h("tbody", null, Object.entries(S.fields).map(([f, name]) => h("tr", null, h("td", null, name), seen[f] ? [h("td", { class: "long" }, says(seen[f][0]), seen[f].length > 1 ? h("details", null, h("summary", null, `ადრე ეწერა (${seen[f].length - 1})`), seen[f].slice(1).map(m => h("div", null, says(m)))) : null), h("td", { class: "long" }, seen[f][0].source ?? "-"), h("td", null, day(seen[f][0].at))] : [h("td", { class: "wait" }, "არ შემოწმებულა"), h("td"), h("td")]))))),
      h("h2", null, "ახალი ცნობა"), h("div", { style: "max-width:34rem" }, field("ველი", what), field("რა ვიცით", status), field("ცნობა", value), field("წყარო: სად წაიკითხეთ", source), h("div", { class: "bar" }, field("წლიდან", from), field("წლამდე", to)),
        act("ცნობის შენახვა", async () => {
          const m = { status: status.value };
          if (m.status !== "unknown") Object.assign(m, { value: value.value.trim(), source: source.value.trim() || null, from: from.value ? +from.value : null, to: to.value ? +to.value : null });
          await post(`documents/${id}/metadata`, { [what.value]: m }); docs = null; say("ცნობა შენახულია. ძველი ჩანაწერი დარჩა."); route();
        }, "go")),
      h("h2", null, "უფლებები"), h("dl", { class: "facts" }, [["საფუძველი", d.rights.basis], ["ლიცენზია", d.rights.licence ?? "არ შემოწმებულა"], ["სრული ტექსტის ჩვენება", d.rights.may_show_full], ["უგრძესი ნაწყვეტი", `${d.rights.snippet_chars} ასო`], ["ტექსტის გაცემა", d.rights.may_export_text], ["შედეგების გაცემა", d.rights.may_export_derived], ["გარე სერვისისთვის გაგზავნა", d.rights.may_send_external]].map(([k, v]) => [h("dt", null, k), h("dd", null, v === true ? "კი" : v === false ? "არა" : v)])),
      h("h2", null, "ფენები"), h("div", { class: "scroll" }, h("table", null, h("tbody", null, d.layers.map(l => h("tr", null, h("td", null, `ვერსია ${l.version}`), h("td", null, `${val(l.layer)}, ${l.variant}`), h("td", { class: "n" }, `${num(l.characters)} ნიშანი`), h("td", null, l.file), h("td", null, h("small", null, `SHA-256 ${l.sha256.slice(0, 16)}…`)))))))];
  },
  async corpora(s, name) {
    if (name) {
      const x = await get(`corpora/${encodeURIComponent(name)}`), list = await allDocs();
      const p = picker(list), author = h("input"), genre = h("input"), work = h("input");
      return [h("h1", null, x.name), h("p", { class: "intro" }, `ვერსია ${x.version}, ${x.frozen ? "გაყინულია " + day(x.frozen) : "ღიაა, შეიძლება ტექსტების დამატება"}. ${x.texts.length} ტექსტი.`),
        !x.frozen && h("div", { class: "two" }, h("div", null, h("h2", null, "ტექსტების დამატება"), p, field("ავტორი (ამ ტექსტებისთვის)", author), field("ნაწარმოები", work), field("ჟანრი", genre), h("div", { class: "bar" }, act("დამატება", async () => {
          const labels = Object.fromEntries([["author", author.value], ["work", work.value], ["genre", genre.value]].filter(q => q[1].trim()));
          if (!p.chosen().length) throw new Error("აირჩიეთ ტექსტები.");
          await post(`corpora/${encodeURIComponent(name)}/texts`, { documents: p.chosen(), labels }); route();
        }, "go"), act("კორპუსის გაყინვა", async () => { await post(`corpora/${encodeURIComponent(name)}/freeze`); say("კორპუსი გაყინულია. ახლა მასზე ანალიზი შეიძლება."); route(); })))),
        x.texts.length ? grid({ title: "ტექსტები", total: x.texts.length, columns: ["document", "title", "words", "labels", "layer"], rows: x.texts }) : h("p", null, "კორპუსი ცარიელია.")];
    }
    const all = await get("corpora"), n = h("input"), why = h("textarea"), frame = h("textarea");
    return [...head(s), h("div", { class: "two" }, h("div", null, h("h2", null, "ახალი კორპუსი"), field("სახელი", n), field("რისთვის აგროვებთ", why), field("საიდან და როგორ არჩევთ ტექსტებს", frame), act("შექმნა", async () => { const r = await post("corpora", { name: n.value, purpose: why.value, frame: frame.value }); go(`#/corpora/${encodeURIComponent(r.name)}`); }, "go")),
      h("div", null, h("h2", null, "შენახული კორპუსები"), all.length ? h("ul", { class: "runs" }, all.map(c => h("li", null, link(c.name, `#/corpora/${encodeURIComponent(c.name)}`), h("div", null, `${c.texts} ტექსტი, ვერსია ${c.version}, ${c.frozen ? "გაყინულია" : "ღიაა"}`), h("small", null, c.purpose)))) : h("p", null, "კორპუსი ჯერ არ არის.")))];
  },
  analysis: async (s, id) => analysis(s, id),
  reader: async (s, arg) => readerPage(s, arg),
  async reports(s) {
    const [list, runs, said, form] = [await allDocs(), await get("runs?limit=80"), await get("claims"), await get("sheets/claim")];
    const f = {}, box = (k, tag = "textarea") => (f[k] = h(tag)), pr = new Set(), pc = new Set(), view = h("div", { class: "report" }), p = picker(list, {}), priv = h("input", { type: "checkbox" });
    const kind = select([["detailed", "სრული"], ["short", "მოკლე"]], "detailed"), form2 = select([["docx", "Word"], ["pdf", "PDF"], ["html", "HTML"], ["tei", "TEI"], ["json", "JSON"]], "docx"), lines = t => t.split("\n").map(x => x.trim()).filter(Boolean);
    const sheet = () => ({ title: f.title.value, question: f.question.value, author: f.author.value, length: kind.value, documents: p.chosen(), runs: [...pr], claims: [...pc], context: f.context.value, interpretation: f.interpretation.value, limitations: lines(f.limitations.value), alternatives: lines(f.alternatives.value), bibliography: lines(f.bibliography.value) });
    const box1 = h("textarea", { class: "code", "aria-label": "მტკიცების ფორმა" }); box1.value = form.template;
    return [...head(s), h("div", { class: "two" },
      h("div", null, h("h2", null, "ახალი ანგარიში"), field("სათაური", box("title", "input")), field("საკვლევი კითხვა", box("question")), field("ავტორი", box("author", "input")), h("h3", null, "ტექსტები"), p,
        h("details", { open: true }, h("summary", null, "შედეგები"), h("div", { style: "max-height:15rem;overflow:auto" }, runs.filter(r => r.status === "succeeded").map(r => check(`№${r.run} ${r.name}: ${r.titles}${r.texts > 3 ? " …" : ""}`, false, v => v ? pr.add(r.run) : pr.delete(r.run))))),
        said.length ? h("details", { open: true }, h("summary", null, "მტკიცებები"), said.map(c => check(`№${c.id} ${c.statement}`, false, v => v ? pc.add(c.id) : pc.delete(c.id)))) : null,
        field("ისტორიული კონტექსტი", box("context")), field("თქვენი ინტერპრეტაცია", box("interpretation")), field("შეზღუდვები, თითო სტრიქონზე", box("limitations")), field("სხვა შესაძლო ახსნა, თითო სტრიქონზე", box("alternatives")), field("წყაროების გასაღებები ბიბლიოგრაფიიდან, თითო სტრიქონზე", box("bibliography")),
        field("მოცულობა", kind), h("label", { class: "check" }, priv, "პირადი ეგზემპლარი: ტექსტების უფლებები გაცემას არ უშვებს, ანგარიში მხოლოდ თქვენთვისაა"),
        h("div", { class: "bar" }, act("ნახვა", async () => { const r = await post("report", { sheet: sheet(), format: "view", private: priv.checked }); view.innerHTML = r.html; view.scrollIntoView({ block: "start" }); }, "go", "იწერება"), form2, act("ფაილის შენახვა", async () => {
          const r = await api("report", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sheet: sheet(), format: form2.value, private: priv.checked }) });
          const name = decodeURIComponent((r.headers.get("content-disposition") || "").split("''")[1] || "report"), a = h("a", { href: URL.createObjectURL(await r.blob()), download: name }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
        }, null, "იწერება"))),
      h("div", null, view, h("h2", null, "მტკიცებები"), h("p", null, "მტკიცებას საბუთი, შეზღუდვა და სხვა ახსნა სჭირდება. დადასტურება მხოლოდ ადამიანს შეუძლია."), said.length ? said.map(claim) : h("p", null, "მტკიცება ჯერ არ არის."), h("details", null, h("summary", null, "მტკიცების დამატება"), box1, act("მტკიცების შენახვა", async () => { const r = await post("sheets/claim", { text: box1.value }); say(`შენახულია მტკიცება №${r.number}.`); route(); }, "go"))))];
  },
  async bibliography(s) {
    const all = await get("bibliography"), body = h("tbody"), names = { full: "წაკითხულია", part: "ნაწილობრივ", abstract: "მხოლოდ რეზიუმე", metadata_only: "არ არის წაკითხული" }, count = h("span", { class: "wait" });
    const q = h("input", { type: "search", placeholder: "ავტორი, სათაური, გასაღები", "aria-label": "ძებნა", oninput: () => draw() }), st = select([["", "ყველა"], ...Object.entries(names)], "", () => draw());
    st.setAttribute("aria-label", "რამდენად არის წაკითხული");
    const draw = () => { const f = all.filter(b => (!st.value || b.status === st.value) && (!q.value || `${b.key} ${b.author} ${b.title} ${b.field}`.toLowerCase().includes(q.value.toLowerCase()))); count.textContent = `${f.length} წყარო`; body.replaceChildren(...f.map(b => h("tr", null, h("td", null, h("small", null, b.key)), h("td", { class: "long" }, b.author), h("td", null, b.year), h("td", { class: "long" }, b.url ? h("a", { href: b.url, target: "_blank", rel: "noreferrer noopener" }, b.title) : b.title, h("div", { class: "wait" }, b.where)), h("td", { title: b.note }, names[b.status])))); };
    draw();
    return [...head(s), h("div", { class: "bar" }, q, st, count), h("div", { class: "scroll" }, h("table", null, h("thead", null, h("tr", null, ["გასაღები", "ავტორი", "წელი", "სათაური", "წაკითხულია?"].map(t => h("th", { scope: "col" }, t)))), body))];
  },
  async methods(s) {
    return [...head(s), h("div", { class: "scroll" }, h("table", null, h("thead", null, h("tr", null, ["მეთოდი", "კითხვა", "მდგომარეობა", "რა არ შეუძლია"].map(t => h("th", { scope: "col" }, t)))), h("tbody", null, Object.entries(S.methods).map(([c, m]) => h("tr", null, h("td", null, link(m.name, "#/" + S.sections.find(x => x.methods.includes(c)).id + "/" + c), h("div", null, h("small", { class: "wait" }, `${c}, ვერსია ${m.version}`))), h("td", { class: "long" }, m.question), h("td", null, val(m.maturity)), h("td", { class: "long" }, m.limits)))))),
      h("h2", null, "ენობრივი მოდელები"), h("p", null, "პროგრამა თვითონ არც ერთ ენობრივ მოდელს არ იძახებს და ტექსტს გარეთ არ აგზავნის. თუ მოდელის შეთავაზება შეგაქვთ, ის ცალკე ინიშნება და ადამიანის დადასტურებას ელოდება."),
      h("p", null, "„შემოწმებული“ ნიშნავს, რომ მეთოდი ხელით აწყობილ მაგალითებზე ან სხვა პროგრამასთან შედარდა. „საცდელი“ ნიშნავს, რომ შედეგი მხოლოდ საკითხავი მინიშნებაა.")];
  },
  async settings(s) {
    const x = await get("settings");
    return [...head(s), h("dl", { class: "facts" }, [["მუშაობს", x.by], ["ბაზა", `${x.database}, ${x.size}`], ["ფაილების საცავი", x.store], ["პროგრამის ვერსია", x.version], ["საკუთარი ასლების სრულად კითხვა", x.own_copies ? "ჩართულია" : "გამორთულია"]].map(([k, v]) => [h("dt", null, k), h("dd", null, v)])),
      h("h2", null, "სარეზერვო ასლი"), h("p", null, "ასლს ორი ნაწილი აქვს: ბაზა და ფაილების საცავი. ორივე ერთ დროს გადაიღეთ და სხვა დისკზე შეინახეთ."), h("p", null, h("code", null, `pg_dump -Fc ${x.database} > gtrdh.dump`)), h("p", null, "საცავის საქაღალდე უბრალოდ დააკოპირეთ. აღდგენის შემდეგ ბრძანება ", h("code", null, "gtrdh verify"), " ამოწმებს, რომ არაფერი შეცვლილა."),
      h("h2", null, "მართლწერის პროფილები"), h("ul", null, x.profiles.map(p => h("li", null, `${p.name}: ${p.purpose} (${p.rules} წესი)`)))];
  },
};
const problem = p => `${S.problems[p.code] ?? p.message}${p.count > 1 ? ` (${num(p.count)} ადგილი)` : ""}`;

function decide(path, extra) {
  const note = h("input", { placeholder: "შენიშვნა", "aria-label": "შენიშვნა" });
  const send = d => async () => { await post(path, { decision: d, note: note.value || null, ...(extra?.() ?? {}) }); say(d === "confirmed" ? "დადასტურებულია." : "უარყოფილია."); route(); };
  return h("div", { class: "bar" }, note, act("დადასტურება", send("confirmed")), act("უარყოფა", send("rejected")));
}
const claim = c => h("section", null, h("h3", null, `№${c.id} ${c.statement}`), h("small", { class: "wait" }, [val(c.status), c.ai_assisted ? "ენობრივი მოდელის შეთავაზება" : null].filter(Boolean).join(", ")),
  h("ul", null, c.evidence.map(e => h("li", null, val(e.stance) + ": ", e.document ? [link(`ტექსტი №${e.document}`, toText(e.document, e.place[0])), e.quote ? ` „${e.quote}“` : ""] : e.run ? link(`შედეგი №${e.run}`, `#/run/${e.run}`) : `${e.publication}, ${e.locator}`))), c.limitations && h("p", null, `შეზღუდვა: ${c.limitations}`), c.alternatives && h("p", null, `სხვა ახსნა: ${c.alternatives}`),
  c.reviews.map(r => h("p", null, `${r.by}: ${val(r.decision)}${r.note ? ", " + r.note : ""}`)), c.status === "proposed" ? decide(`claims/${c.id}`) : null);

// ---------- analysis ----------
async function analysis(s, want) {
  const code = s.methods.includes(want) ? want : s.methods[0], m = S.methods[code];
  const [list, corpora, runs] = await Promise.all([allDocs(), get("corpora"), get("runs?" + params({ method: s.methods, limit: 40 }))]);
  const tabs = s.methods.length > 1 && h("div", { class: "tabs", role: "tablist" }, s.methods.map(c => h("button", { type: "button", role: "tab", "aria-selected": String(c === code), onclick: () => go(`#/${s.id}/${c}`) }, S.methods[c].name)));
  const corpusOnly = m.disputed && code !== "names", frozen = corpora.filter(c => c.frozen).map(c => [c.name, `${c.name} (${c.texts} ტექსტი)`]);
  let source = corpusOnly ? "corpus" : "documents";
  const pick = picker(list, { many: !m.one }), corpus = select(frozen, frozen.find(c => c[0] === "all")?.[0]), disputed = picker(list, { many: false }), inputs = {};
  const where = h("div"), radio = (v, t) => h("label", { class: "check" }, h("input", { type: "radio", name: "src", checked: source === v, onchange: () => { source = v; draw(); } }), t);
  const draw = () => where.replaceChildren(...(source === "documents" ? [pick] : [frozen.length ? field("კორპუსი", corpus) : h("p", null, "გაყინული კორპუსი ჯერ არ არის. ", link("შექმენით კორპუსი", "#/corpora"), "."), m.disputed && h("div", null, h("h3", null, code === "names" ? "რომელ ტექსტში ვეძებოთ სახელები" : "შესამოწმებელი ტექსტი"), disputed)].filter(Boolean)));
  draw();
  const lead = ["word"], option = k => { const d = m.defaults[k]; inputs[k] = typeof d === "boolean" ? h("input", { type: "checkbox", checked: d }) : h("input", { type: typeof d === "number" ? "number" : "text", step: "any", value: d }); return typeof d === "boolean" ? h("label", { class: "check" }, inputs[k], S.settings[k]) : field(S.settings[k], inputs[k]); };
  const run = act("ანალიზის გაშვება", async () => {
    const p = {};
    for (const [k, i] of Object.entries(inputs)) { const v = i.type === "checkbox" ? i.checked : i.value; if (String(v) !== String(m.defaults[k])) p[k] = v; }
    const body = { method: code, params: p };
    if (source === "documents") { body.documents = pick.chosen(); if (!body.documents.length) throw new Error("აირჩიეთ ტექსტი."); }
    else { body.corpus = corpus.value; if (m.disputed && disputed.chosen().length) body.disputed = disputed.chosen()[0]; }
    go(`#/run/${(await post("analyse", body)).run}`);
  }, "go", "ითვლება. გრძელ ტექსტებზე წუთი შეიძლება დასჭირდეს");
  const rest = Object.keys(m.defaults).filter(k => !lead.includes(k));
  return [...head(s), s.missing && h("div", { class: "note" }, h("p", null, s.missing)), tabs, h("div", { class: "two" },
    h("div", null, h("p", null, m.question), lead.filter(k => k in m.defaults).map(option), h("h3", null, "ტექსტები"), !m.one && !corpusOnly || code === "names" ? h("div", { class: "bar" }, radio("documents", "ტექსტები"), radio("corpus", "კორპუსი")) : null, where,
      rest.length ? h("details", null, h("summary", null, "პარამეტრები"), rest.map(option)) : null, h("div", { class: "bar" }, run), h("p", { class: "wait" }, m.limits)),
    h("div", null, await extras(s, code), h("h2", { style: "margin-top:0" }, "შენახული შედეგები"), runs.length ? h("ul", { class: "runs" }, runs.map(runItem)) : h("p", null, "შედეგი ჯერ არ არის. აირჩიეთ ტექსტი და გაუშვით ანალიზი.")))];
}
/* Sheets that a person fills in before some analyses, and decisions that wait. */
async function extras(s, code) {
  const out = [];
  const sheet = async (kind, title, note, document) => {
    const x = await get(`sheets/${kind}` + (document ? `?document=${document}` : "")), t = h("textarea", { class: "code", "aria-label": title });
    t.value = x.template;
    return h("details", null, h("summary", null, title), h("p", null, note), x.stored.length ? h("p", { class: "wait" }, "შენახულია: " + x.stored.map(l => l.name ? `${l.name} (№${l.list})` : l.title).join(", ")) : null, t, act("შენახვა", async () => { const r = await post(`sheets/${kind}`, { text: t.value, document: document ?? null }); say(`შენახულია, №${r.number}.`); route(); }, "go"));
  };
  if (["themes"].includes(code)) out.push(await sheet("themes", "სიტყვების სიის შედგენა", "ჩაწერეთ თემები და მათი სიტყვები. სიკვდილ* ნიშნავს ყველა სიტყვას, რომელიც ასე იწყება. შენახული სია აღარ იცვლება, ახალი სია ახალ ნომერს იღებს."));
  if (code === "collation") out.push(await sheet("witnesses", "მოწმეების რეგისტრაცია", "მიუთითეთ, რომელი ტექსტებია ერთი ნაწარმოების ხელნაწერები ან გამოცემები."));
  if (["names", "characters", "network", "kinship", "narrative"].includes(code)) {
    const list = await allDocs(), box = h("div"), kind = code === "narrative" ? "units" : "cast", title = kind === "cast" ? "პერსონაჟთა სიის შედგენა" : "მკითხველის ნიშნების შეტანა";
    out.push(h("details", null, h("summary", null, title), field("ტექსტი", select([["", "აირჩიეთ"], ...list.map(d => [d.id, d.title])], "", async v => { if (!v) return; try { const x = await sheet(kind, "ფორმა", kind === "cast" ? "სიას წინასწარ ავსებს სახელების კანდიდატები, თუ ის ანალიზი გაშვებულია. წაშალეთ ზედმეტი, შეამოწმეთ ფორმები." : "ადგილი ციტატით მიეთითება.", +v); x.open = true; box.replaceChildren(x); } catch (e) { say(e.message, true); } })), box));
  }
  if (s.id === "intertextuality") {
    const kept = (await get("links")).filter(l => l.status === "proposed");
    if (kept.length) out.push(h("details", { open: true }, h("summary", null, `${kept.length} კავშირი ელოდება გადაწყვეტილებას`), kept.slice(0, 20).map(l => h("div", null, h("p", null, link(l.a.title, toText(l.a.document, l.a.place[0])), " და ", link(l.b.title, toText(l.b.document, l.b.place[0])), `: ${val(l.class)}`), decide(`links/${l.id}`)))));
  }
  return out;
}

async function runPage(id) {
  const r = await get(`runs/${id}`), only = r.texts.length === 1 ? r.texts[0].document : null;
  const s = S.sections.find(x => x.methods.includes(r.method)), used = new Set();
  const figs = r.figures.map(f => { const t = r.tables.find(q => q.name === f.table); if (t) used.add(t.name); return h("figure", null, h("h2", null, f.title), picture(f.svg), h("figcaption", null, f.note), t ? h("details", null, h("summary", null, "რიცხვები ცხრილად"), grid(t, only)) : null); });
  const files = [["csv", "CSV"], ["json", "JSON"], ...(["network", "reuse", "likeness"].includes(r.method) ? [["graphml", "GraphML"]] : []), ...(r.method === "themes" ? [["geojson", "GeoJSON"]] : []), ...r.figures.map(f => [`svg?picture=${f.id}`, `SVG: ${f.title}`])];
  document.title = `${r.name} №${id}`;
  return Object.assign([h("p", null, link(s.title, "#/" + s.id)), h("h1", null, r.name), h("p", { class: "intro" }, r.corpus ? `კორპუსი ${r.corpus.name}, ვერსია ${r.corpus.version}, ${r.texts.length} ტექსტი` : [r.texts.slice(0, 6).map((t, i) => [i ? ", " : "", link(t.title, toText(t.document))]), r.texts.length > 6 ? ` და კიდევ ${r.texts.length - 6}` : ""]),
    r.status !== "succeeded" ? h("div", { class: "note" }, h("p", null, `${val(r.status)}. ${r.error ?? ""}`)) : null, viewsOf(r),
    h("div", { class: "result" }, h("div", null, r.facts.length ? h("dl", { class: "facts" }, r.facts.map(([k, v]) => [h("dt", null, k), h("dd", null, typeof v === "number" ? num(v) : v)])) : null, figs,
      r.method === "reuse" ? await passagesOf(id) : r.method === "collation" ? await variantsOf(id) : null, r.tables.filter(t => !used.has(t.name)).map((t, i) => h("details", { open: !figs.length && i === 0 }, h("summary", null, t.title), grid(t, only)))),
      h("aside", { class: "how", "aria-label": "როგორ დაითვალა" }, h("h2", null, "როგორ დაითვალა"), h("p", null, r.question), h("p", null, r.limits), r.warnings.length ? [h("h3", null, "გაითვალისწინეთ"), h("ul", null, r.warnings.map(w => h("li", null, w)))] : null,
        h("dl", null, [["სახე", r.origin], ["მეთოდი", `${val(r.maturity)}, ვერსია ${r.version}`], ...Object.entries(r.settings).filter(([, v]) => v !== "").map(([k, v]) => [k, typeof v === "boolean" ? v ? "კი" : "არა" : typeof v === "number" ? num(v) : val(v)]), ["შემთხვევითობის რიცხვი", String(r.seed)], ["შეასრულა", `${r.by}, ${day(r.started)}`], ["პროგრამა", r.environment.gtrdh]].map(([k, v]) => [h("dt", null, k), h("dd", null, v)])),
        r.status === "succeeded" && h("div", { class: "bar" }, act("გამეორება", async () => { const x = await post(`runs/${id}/repeat`); say(x.same ? `გამეორდა (№${x.run}): რიცხვები ზუსტად ემთხვევა.` : `გამეორდა (№${x.run}): რიცხვები განსხვავდება.`, !x.same); }, null, "ითვლება")),
        h("h3", null, "ფაილები"), r.may_export ? h("ul", null, files.map(([k, t]) => h("li", null, h("a", { href: `/api/runs/${id}/file/${k}` }, t)))) : h("p", null, "ამ ტექსტების უფლებების ჩანაწერი შედეგების გაცემას არ უშვებს.")))], { section: s.id });
}
function paged(load, first) {                      // a list that grows
  const box = h("div"), foot = h("div", { class: "bar" });
  let n = 0;
  const more = async () => { const x = await load(n); n += x.length; box.append(...x); foot.replaceChildren(...(x.length >= first ? [act("კიდევ", more, null, "იტვირთება")] : [])); };
  return more().then(() => h("div", null, box, foot));
}
async function passagesOf(id) {
  return h("section", null, h("h2", null, "საერთო ადგილები"), await paged(async n => (await get(`runs/${id}/passages?offset=${n}&limit=10`)).map(x => h("div", { class: "pair" },
    h("div", null, link(x.title, toText(x.document, x.start)), h("p", null, x.quote ?? "უფლებები ჩვენებას არ უშვებს")), h("div", null, link(x.other_title, toText(x.other_document, x.other_start)), h("p", null, x.other_quote ?? "უფლებები ჩვენებას არ უშვებს")),
    h("div", { class: "bar" }, h("small", { class: "wait" }, `${val(x.class)}, ${x.shared_words} საერთო სიტყვა, ქულა ${num(x.score)}, გვხვდება ${x.texts_with_it} ტექსტში`), act("კავშირად შენახვა", async b => { const r = await post(`runs/${id}/passages/${x.row}/keep`); say(`შენახულია კავშირი №${r.link}, ელოდება თქვენს გადაწყვეტილებას.`); b.remove(); })))), 10));
}
async function variantsOf(id) {
  return h("section", null, h("h2", null, "ადგილები, სადაც ტექსტები განსხვავდება"), await paged(async n => (await get(`runs/${id}/variants?offset=${n}&limit=15&kind=lexical&kind=morphological&kind=absent_here&kind=order`)).entries.map(e => h("div", { class: "pair" },
    h("div", null, link("ტექსტში ნახვა", toText(e.witness_document ?? "", e.place[0])), h("p", null, e.before, " ", h("b", null, "[ ]"), " ", e.after)),
    h("div", null, h("table", null, h("tbody", null, e.readings.map(r => h("tr", null, h("td", null, r.witnesses.join(" ")), h("td", null, r.text || "(არ არის)"), h("td", { class: "wait" }, val(r.class)))))), e.judgements.map(j => h("p", null, `${j.by}: ${j.reading}, ${j.reason}`))))), 15));
}

// ---------- reader ----------
const show = { character: true, theme: false, passage: false, variant: true };
async function readerPage(s, arg) {
  const [id, at] = String(arg ?? "").split("@");
  if (!id) {
    const list = await allDocs();
    return [...head(s), h("div", { style: "max-width:34rem" }, picker(list, { many: false, change: c => { if (c.length) go(toText(c[0])); } }))];
  }
  const t = await get(`documents/${id}/text` + (at ? `?at=${at}` : ""));
  document.title = t.title;
  if (t.closed) return [h("h1", null, t.title), h("div", { class: "note" }, h("p", null, `ამ ტექსტის უფლებების ჩანაწერი სრულ ჩვენებას არ უშვებს, მხოლოდ ${t.snippet}-ასოიან ნაწყვეტს კონკორდანსში.`), h("p", null, "თუ ეს თქვენი კანონიერი ასლია და მხოლოდ ამ კომპიუტერზე კითხულობთ, პროგრამა ასე გაუშვით: gtrdh app --own-copies")), h("p", null, link("ტექსტის აღწერა", `#/metadata/${id}`))];
  const text = h("div", { class: "text", tabindex: "0", role: "group", "aria-label": "ტექსტი. ისრებით გადადით სიტყვიდან სიტყვაზე" }), side = h("div", { class: "margin", "aria-live": "polite" }), spine = h("div", { class: "spine", "aria-hidden": "true" });
  let spans = [], chosen = null, info = null;
  const place = y => Math.min(100, 100 * y / t.length) + "%";
  const drawSpine = () => spine.replaceChildren(h("b", { style: `top:${place(t.from)};height:${100 * (t.to - t.from) / t.length}%` }), ...t.headings.map(q => h("u", { style: `top:${place(q.start)}`, "data-tip": q.title })), ...(info?.places ?? []).map(p => h("i", { style: `top:${place(p[0])}` })));
  spine.addEventListener("click", e => { const r = spine.getBoundingClientRect(), y = (e.clientY - r.top) / r.height * t.length, near = (info?.places ?? []).reduce((a, b) => Math.abs(b[0] - y) < Math.abs(a - y) ? b[0] : a, Infinity); go(toText(id, Math.min(Math.abs(near - y) * r.height / t.length < 12 ? near : Math.round(y), t.length - 1))); });
  const verse = t.paragraphs.length > 8 && t.paragraphs.filter(p => p.words.length <= 9).length > 0.8 * t.paragraphs.length;
  const draw = () => {
    spans = [];
    const marks = t.marks.filter(m => show[m.kind]).sort((a, b) => a.start - b.start);
    text.replaceChildren(...t.paragraphs.map(p => {
      const el = h("p", { class: p.heading ? "head" : verse ? "verse" : null }), chars = Array.from(p.text).length === p.text.length ? p.text : Array.from(p.text), cut = (a, b) => typeof chars === "string" ? chars.slice(a - p.start, b - p.start) : chars.slice(a - p.start, b - p.start).join("");
      let pos = p.start;
      for (const [a, b] of p.words) {
        if (a > pos) el.append(cut(pos, a));
        const mine = marks.filter(m => m.start < b && m.end > a), w = h("span", { class: ["w", ...new Set(mine.map(m => "k-" + m.kind))].join(" "), "data-tip": mine.length ? [...new Set(mine.map(m => m.label))].join("; ") : null }, cut(a, b));
        w._at = [a, b]; w._i = spans.length; spans.push(w); el.append(w); pos = b;
      }
      el.append(cut(pos, p.start + chars.length));
      return el;
    }));
  };
  const paint = () => { const same = new Set((info?.places ?? []).map(p => p[0])); for (const w of spans) { w.classList.toggle("on", !!chosen && w._at[0] < chosen[1] && w._at[1] > chosen[0]); w.classList.toggle("same", info?.kind === "word" && same.has(w._at[0]) && !w.classList.contains("on")); } drawSpine(); };
  let turn = 0;
  const choose = async (a, b) => {
    chosen = [a, b]; info = null; paint();
    const mine = ++turn, x = await get(`documents/${id}/at?start=${a}&end=${b}`).catch(e => { say(e.message, true); return null; });
    if (!x || mine !== turn) return;
    info = x; paint(); side.replaceChildren(...marginOf(x, id, t, choose).filter(Boolean)); side.scrollTop = 0;
    history.replaceState(null, "", toText(id, a));
  };
  text.addEventListener("mouseup", () => {
    const q = getSelection();
    if (q.isCollapsed || !text.contains(q.anchorNode)) return;
    const inside = spans.filter(w => q.containsNode(w, true));
    if (inside.length) choose(inside[0]._at[0], inside.at(-1)._at[1]);
  });
  text.addEventListener("click", e => { const w = e.target.closest(".w"); if (w && getSelection().isCollapsed) e.shiftKey && chosen ? choose(Math.min(chosen[0], w._at[0]), Math.max(chosen[1], w._at[1])) : choose(...w._at); });
  text.addEventListener("keydown", e => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const now = chosen ? spans.findIndex(w => w._at[0] >= chosen[0]) : -1, w = spans[Math.max(0, Math.min(spans.length - 1, now + step))];
    if (w) { choose(...w._at); w.scrollIntoView({ block: "nearest" }); }
  });
  draw(); drawSpine();
  side.replaceChildren(h("h3", null, "აირჩიეთ სიტყვა"), h("p", null, "დააჭირეთ სიტყვას ან მონიშნეთ ფრაზა, წინადადება, აბზაცი. აქ გამოჩნდება მისი ფორმა, სიხშირე, სხვა ადგილები და ყველაფერი, რაც მასზე შენახულია."));
  const kinds = [["character", "პერსონაჟები"], ["theme", "თემების სიტყვები"], ["passage", "საერთო ადგილები"], ["variant", "ვარიანტები"]].filter(([k]) => t.marks.some(m => m.kind === k));
  const turnPage = n => n >= 1 && n <= t.pages ? act(n < t.page ? "წინა გვერდი" : "შემდეგი გვერდი", async () => { const x = await get(`documents/${id}/text?page=${n}`); go(toText(id, x.from)); scrollTo(0, 0); }) : null;
  const steps = () => h("div", { class: "bar" }, turnPage(t.page - 1), h("span", { class: "wait" }, `გვერდი ${t.page} / ${t.pages}`), turnPage(t.page + 1));
  if (at !== undefined) setTimeout(() => { const w = spans.find(q => q._at[1] > +at); if (w && +at !== t.from) { choose(...w._at); w.scrollIntoView({ block: "center" }); } }, 0);
  return [h("h1", null, t.title), h("p", { class: "intro" }, `${val(t.period)} ქართული, ფენა: ${val(t.layer)}. `, link("აღწერა", `#/metadata/${id}`), ", ", link("ხედები", `#/studio/doc-${id}`)),
    h("div", { class: "bar" }, t.headings.length > 1 ? Object.assign(select([["", "თავები"], ...t.headings.map(q => [q.start, q.title])], "", v => v && go(toText(id, v))), { ariaLabel: "თავები" }) : null, kinds.map(([k, n]) => check(h("span", { class: "k-" + k }, n), show[k], v => { show[k] = v; draw(); paint(); }))),
    h("div", { class: "reader" }, h("div", null, text, steps()), spine, side)];
}
function marginOf(x, id, t, choose) {
  const block = (title, ...kids) => h("section", null, h("h3", null, title), ...kids), para = t.paragraphs.find(p => p.start <= x.start && x.start < p.start + Array.from(p.text).length);
  const wider = h("div", { class: "bar" }, x.kind !== "passage" && h("button", { type: "button", onclick: () => choose(...x.sentence) }, "წინადადება"), para && x.end - x.start < Array.from(para.text).length - 2 && h("button", { type: "button", onclick: () => choose(para.start, para.start + Array.from(para.text).length) }, "აბზაცი"));
  return [h("h2", null, x.kind === "passage" ? `მონაკვეთი, ${x.words} სიტყვა` : x.text ?? "(უფლებები ჩვენებას არ უშვებს)"),
    x.kind !== "passage" ? h("p", null, `ამ ტექსტში ${num(x.count)}-ჯერ, ${num(x.per_10k)} ყოველ 10 000 სიტყვაზე.`, x.texts ? ` სულ გვხვდება ${num(x.texts)} ტექსტში.` : "") : h("p", null, `${num(x.sentences)} წინადადება.`), wider,
    x.kind === "word" ? block("ფორმა", x.readings.length ? h("ul", null, x.readings.map(r => h("li", null, h("b", null, r.lemma ?? "ლემა უცნობია"), ` ${r.upos ?? ""} ${Object.entries(r.feats ?? {}).map(([k, v]) => `${k}=${v}`).join(", ")}`, r.draft ? h("div", { class: "wait" }, "შავი ვარიანტი, შეუმოწმებელი") : null))) : h("p", { class: "wait" }, "ამ ტექსტს ლემები და გრამატიკული წაკითხვები ჯერ არ აქვს.")) : null,
    x.characters.length ? block("პერსონაჟები", h("p", null, x.characters.map(c => `${c.name}${c.count > 1 ? ` (${c.count})` : ""}`).join(", "))) : null,
    x.themes.length ? block("თემების სია", h("ul", null, x.themes.map(q => h("li", null, link(q.entry, `#/run/${q.run}`), q.count > 1 ? ` (${q.count})` : ""))), h("p", { class: "wait" }, "სიის სიტყვა კვალია და არა თვითონ თემა.")) : null,
    x.passages.length ? block("ასეთივე ადგილი სხვა ტექსტში", h("ul", null, x.passages.map(q => h("li", null, link(q.title, toText(q.other, q.other_start)), h("div", { class: "wait" }, `${val(q.class)}, ${q.shared_words} საერთო სიტყვა`))))) : null,
    x.variants.length ? block("ვარიანტები", h("ul", null, x.variants.map(v => h("li", null, v.readings.map((r, i) => [i ? "; " : "", h("b", null, r.witnesses.join(" ")), ` ${r.text || "(არ არის)"}`])))), link("შედარების ნახვა", `#/run/${x.variants[0].run}`)) : null,
    x.marks.length ? block("მკითხველის ნიშნები", h("ul", null, x.marks.map(m => h("li", null, `${m.kind}, ${m.scheme}, ${m.by ?? ""}`)))) : null,
    x.claims.length ? block("მტკიცებები", h("ul", null, x.claims.map(c => h("li", null, `№${c.id} ${c.statement} (${val(c.status)})`)))) : null,
    x.lines?.length ? block(`კონკორდანსი${x.count > x.lines.length ? `, პირველი ${x.lines.length}` : ""}`, x.lines.map(l => l.match === null ? link(num(l.start), toText(id, l.start)) : h("button", { type: "button", class: "kwic", onclick: () => go(toText(id, l.start)) }, h("span", null, h("bdi", null, l.left)), h("b", null, l.match), h("span", null, l.right)))) : null,
    x.kind === "word" ? block("შემდეგ", h("ul", null, h("li", null, act("სიტყვა ყველა ტექსტში", async () => { const c = (await get("corpora")).find(q => q.frozen && q.name === "all") ?? (await get("corpora")).filter(q => q.frozen).sort((a, b) => b.texts - a.texts)[0]; const r = await post("analyse", c ? { method: "word", corpus: c.name, params: { word: x.text } } : { method: "word", documents: (await allDocs()).filter(d => d.words).map(d => d.id), params: { word: x.text } }); go(`#/run/${r.run}`); }, "plain", "ითვლება")), h("li", null, act("მეზობელი სიტყვები ამ ტექსტში", async () => go(`#/run/${(await post("analyse", { method: "collocates", documents: [+id], params: { word: x.text } })).run}`), "plain", "ითვლება")))) : null];
}

// ---------- routes ----------
let round = 0;
async function route() {
  if (!S) return;                       // the page is still asking the program what it can do
  const mine = ++round, hash = location.hash || "#/home", [, name = "home", ...rest] = (hash.startsWith("#/studio/") ? hash : decodeURIComponent(hash)).split("/"), arg = rest.join("/") || undefined, s = S.sections.find(x => x.id === name);
  tip.hidden = true;
  nav.classList.remove("open"); document.getElementById("menu").setAttribute("aria-expanded", "false");
  let out;
  visual?.leave();
  setTimeout(() => { if (!out && mine === round) main.replaceChildren(h("p", { class: "wait", role: "status" }, "იტვირთება")); }, 300);
  try { document.title = s?.title ?? "ქართული ტექსტების კვლევა"; out = name === "run" ? await runPage(arg) : s ? await pages[s.page](s, arg) : [h("h1", null, "ასეთი გვერდი არ არის"), link("დასაწყისი", "#/home")]; } catch (e) { out = [h("h1", null, "გვერდი ვერ ჩაიტვირთა"), h("div", { class: "note" }, h("p", null, e.message)), act("თავიდან ცდა", route)]; }
  if (mine !== round) return;
  const here = name === "run" ? out.section ?? null : s?.id, area = S.sections.find(x => x.id === here)?.area, inside = a => S.sections.filter(x => x.area === a);
  nav.replaceChildren(h("ul", { class: "spaces" }, Object.entries(S.areas).map(([a, t]) => h("li", null, h("a", { href: "#/" + inside(a)[0].id, "aria-current": a === area ? "true" : null }, t)))),
    area && inside(area).length > 1 ? h("ul", { class: "parts" }, inside(area).map(x => h("li", null, h("a", { href: "#/" + x.id, "aria-current": x.id === here ? "page" : null }, x.title)))) : null ?? "");
  main.replaceChildren(...out.flat(9).filter(Boolean));
  if (name !== "reader") scrollTo(0, 0);
}
document.getElementById("menu").addEventListener("click", e => { const on = nav.classList.toggle("open"); e.target.setAttribute("aria-expanded", String(on)); });
addEventListener("hashchange", route);
(async () => {
  if (location.search) history.replaceState(null, "", "/" + location.hash);        // the key leaves the address
  try { S = await get("start"); } catch (e) { main.replaceChildren(h("h1", null, "გვერდი ვერ ჩაიტვირთა"), h("p", null, e.message)); return; }
  route();
})();
