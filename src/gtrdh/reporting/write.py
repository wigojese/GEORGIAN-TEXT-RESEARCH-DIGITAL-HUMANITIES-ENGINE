"""One report in several formats. Every writer goes through the same blocks, so no format can say something else."""
import io
import re
import shutil
import subprocess
import tempfile
from dataclasses import asdict
from html import escape
from pathlib import Path

from lxml import etree

from ..runs import Refused
from .build import Block, Report

FORMATS = ("md", "html", "docx", "pdf", "json", "tei")
FONTS = Path(__file__).resolve().parents[1] / "fonts"
CSS = """body{font:16px/1.6 "Noto Serif Georgian",Sylfaen,serif;color:#191919;max-width:46rem;margin:3rem auto;padding:0 1.25rem}h1{font-size:1.9rem;line-height:1.25}h2{font-size:1.3rem;margin-top:2.6rem}h3{font-size:1.02rem;margin-top:1.8rem}
table{border-collapse:collapse;font:13px/1.45 "Noto Sans Georgian",sans-serif;font-variant-numeric:tabular-nums}.t{overflow-x:auto;margin:1rem 0}th,td{text-align:left;vertical-align:top;padding:.35rem .7rem .35rem 0;border-bottom:1px solid #dde2e1}caption{text-align:left;color:#5c6665;padding-bottom:.4rem}
figure{margin:1.6rem 0;break-inside:avoid}figure svg{width:100%;height:auto}figcaption{font:13px/1.5 "Noto Sans Georgian",sans-serif;color:#5c6665}figcaption b{display:block;color:#191919;font-size:15px}blockquote{margin:1rem 0;padding-left:1rem;border-left:3px solid #257de0}blockquote footer{font-size:.85rem;color:#5c6665}
.note{background:#fff4d6;padding:.7rem 1rem}@media print{body{margin:0;max-width:none}}"""


def head(r: Report) -> list[str]:
    return [x for x in (", ".join(y for y in (r.author, r.made_on) if y), r.notice, f"შავი ვარიანტი. აკლია: {'; '.join(r.missing)}." if r.draft else "") if x]


def as_json(r: Report) -> dict:
    def block(b: Block):
        d = {"kind": b.kind, "text": b.text}
        if b.columns:
            d["columns"] = list(b.columns)
        if b.rows:
            d["rows"] = [list(x) if isinstance(x, tuple) else x for x in b.rows]
        if b.figure:
            d["figure"] = {k: v for k, v in asdict(b.figure).items() if k != "svg"}
        return d
    return {"title": r.title, "author": r.author, "made_on": r.made_on, "draft": r.draft, "missing": r.missing, "notice": r.notice, "sections": [{"number": s.number, "title": s.title, "blocks": [block(b) for b in s.blocks]} for s in r.sections]}


def _md(s) -> str:
    return re.sub(r"([\\`*_\[\]<>|#])", r"\\\1", str(s))


def markdown(r: Report, pictures: str) -> tuple[str, dict[str, str]]:
    out, files = [f"# {_md(r.title)}", "", *(x for h in head(r) for x in (_md(h), ""))], {}
    for s in r.sections:
        out += [f"## {s.number}. {s.title}", ""]
        for b in s.blocks:
            if b.kind == "heading":
                out += [f"### {_md(b.text)}"]
            elif b.kind == "list":
                out += [f"- {_md(x)}" for x in b.rows]
            elif b.kind == "table":
                out += [*([_md(b.text), ""] if b.text else []), "| " + " | ".join(map(_md, b.columns)) + " |", "|" + " --- |" * len(b.columns), *("| " + " | ".join(_md(x).replace("\n", " ") for x in row) + " |" for row in b.rows)]
            elif b.kind == "figure":
                name = f"{len(files) + 1:02}-{b.figure.id}.svg"
                files[name] = b.figure.svg
                out += [f"![{_md(b.figure.title)}]({pictures}/{name})", "", f"**{_md(b.figure.title)}.** {_md(b.text)}"]
            elif b.kind == "quote":
                out += [f"> {_md(b.text)}", ">", f"> {_md(b.rows[0])}"]
            else:
                out += [_md(b.text)]
            out.append("")
    return "\n".join(out), files


def html(r: Report) -> str:
    out = [f"<h1>{escape(r.title)}</h1>", *(f"<p{' class=note' if i or not (r.author or r.made_on) else ''}>{escape(h)}</p>" for i, h in enumerate(head(r)))]
    for s in r.sections:
        out.append(f"<h2>{s.number}. {escape(s.title)}</h2>")
        for b in s.blocks:
            t = escape(b.text)
            if b.kind == "heading":
                out.append(f"<h3>{t}</h3>")
            elif b.kind == "list":
                out.append("<ul>" + "".join(f"<li>{escape(x)}</li>" for x in b.rows) + "</ul>")
            elif b.kind == "table":
                out.append("<div class=t><table>" + (f"<caption>{t}</caption>" if t else "") + "<tr>" + "".join(f"<th>{escape(c)}</th>" for c in b.columns) + "</tr>" + "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in row) + "</tr>" for row in b.rows) + "</table></div>")
            elif b.kind == "figure":
                out.append(f"<figure>{b.figure.svg}<figcaption><b>{escape(b.figure.title)}</b>{t}</figcaption></figure>")
            elif b.kind == "quote":
                out.append(f"<blockquote>{t}<footer>{escape(b.rows[0])}</footer></blockquote>")
            else:
                out.append(f"<p{' class=note' if b.kind == 'missing' else ''}>{t}</p>")
    return f'<!DOCTYPE html>\n<html lang="ka"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{escape(r.title)}</title><style>{CSS}</style></head><body>\n' + "\n".join(out) + "\n</body></html>\n"


def png(svg: str, width=1520) -> bytes:
    import resvg_py
    return bytes(resvg_py.svg_to_bytes(svg_string=svg, width=width, font_files=[str(f) for f in sorted(FONTS.glob("*.ttf"))], skip_system_fonts=True, font_family="Noto Sans Georgian"))


def docx(r: Report) -> bytes:
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt, RGBColor
    d = Document()
    page = d.sections[0]
    page.page_width, page.page_height, page.left_margin, page.right_margin = Mm(210), Mm(297), Mm(22), Mm(22)
    d.core_properties.title, d.core_properties.author, d.core_properties.language = r.title, r.author, "ka-GE"
    for name, size in (("Normal", 11), ("Title", 22), ("Heading 1", 15), ("Heading 2", 12), ("List Bullet", 11), ("Quote", 11), ("Caption", 9)):
        st = d.styles[name]
        st.font.name, st.font.size = "Sylfaen", Pt(size)       # comes with Windows and has every Georgian letter
        fonts = st.element.get_or_add_rPr().get_or_add_rFonts()
        for a in list(fonts.attrib):
            if "Theme" in a:
                del fonts.attrib[a]
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            fonts.set(qn(a), "Sylfaen")
        if name != "Normal":
            st.font.color.rgb = RGBColor(0x19, 0x19, 0x19)
    d.styles["Caption"].font.bold = False
    d.add_paragraph(r.title, "Title")
    for h in head(r):
        d.add_paragraph(h)
    for s in r.sections:
        d.add_heading(f"{s.number}. {s.title}", 1)
        for b in s.blocks:
            if b.kind == "heading":
                d.add_heading(b.text, 2)
            elif b.kind == "list":
                for x in b.rows:
                    d.add_paragraph(x, "List Bullet")
            elif b.kind == "table":
                if b.text:
                    d.add_paragraph(b.text, "Caption").paragraph_format.keep_with_next = True
                t = d.add_table(1, len(b.columns))
                rules = t._tbl.tblPr.makeelement(qn("w:tblBorders"), {})
                for side in ("bottom", "insideH"):
                    rules.append(rules.makeelement(qn(f"w:{side}"), {qn("w:val"): "single", qn("w:sz"): "4", qn("w:color"): "C9D0CF"}))
                t._tbl.tblPr.append(rules)
                for c, x in zip(t.rows[0].cells, b.columns):
                    c.text = x
                mark = t.rows[0]._tr.get_or_add_trPr()
                mark.append(mark.makeelement(qn("w:tblHeader"), {}))       # repeat on every page
                for row in b.rows:
                    for c, x in zip(t.add_row().cells, row):
                        c.text = str(x)
                size = Pt(9 if len(b.columns) <= 6 else 7)
                for k, row in enumerate(t.rows):
                    row._tr.get_or_add_trPr().append(mark.makeelement(qn("w:cantSplit"), {}))
                    for c in row.cells:
                        for q in c.paragraphs:
                            q.paragraph_format.space_after = Pt(1)
                            for run in q.runs:
                                run.font.size, run.font.bold = size, k == 0
                d.add_paragraph()
            elif b.kind == "figure":
                d.add_picture(io.BytesIO(png(b.figure.svg)), width=Mm(166))
                d.paragraphs[-1].paragraph_format.keep_with_next = True
                d.add_paragraph(f"{b.figure.title}. {b.text}", "Caption")
            elif b.kind == "quote":
                d.add_paragraph(b.text, "Quote")
                d.add_paragraph(b.rows[0], "Caption")
            else:
                d.add_paragraph(b.text)
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


def pdf(r: Report) -> bytes:
    """Through LibreOffice, from the same Word file."""
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if office is None:
        raise Refused("PDF needs LibreOffice, which is not installed. Write html instead and print it to PDF from the browser")
    with tempfile.TemporaryDirectory() as d:
        Path(d, "r.docx").write_bytes(docx(r))
        done = subprocess.run([office, f"-env:UserInstallation=file://{d}/profile", "--headless", "--convert-to", "pdf", "--outdir", d, f"{d}/r.docx"], capture_output=True, timeout=180)
        out = Path(d, "r.pdf")
        if not out.exists():
            raise Refused(f"LibreOffice made no PDF: {done.stderr.decode(errors='replace')[:300]}")
        return out.read_bytes()


def tei(r: Report) -> bytes:
    ns = "http://www.tei-c.org/ns/1.0"
    root = etree.Element(f"{{{ns}}}TEI", nsmap={None: ns})

    def e(parent, tag, content=None, **kw):
        x = etree.SubElement(parent, f"{{{ns}}}{tag}", {"{http://www.w3.org/XML/1998/namespace}lang" if k == "lang" else k: v for k, v in kw.items()})
        if content is not None:
            x.text = "".join(c for c in str(content) if c in "\t\n" or c >= " ")
        return x
    desc = e(e(root, "teiHeader"), "fileDesc")
    st = e(desc, "titleStmt")
    e(st, "title", r.title)
    if r.author:
        e(st, "author", r.author)
    pub = e(desc, "publicationStmt")
    for h in head(r):
        e(pub, "p", h)
    e(e(desc, "sourceDesc"), "p", "Report written by gtrdh from stored runs.")
    body = e(e(root, "text", lang="ka"), "body")
    for s in r.sections:
        div = e(body, "div", n=str(s.number))
        e(div, "head", s.title)
        for b in s.blocks:
            if b.kind == "heading":
                e(e(div, "p"), "hi", b.text, rend="bold")
            elif b.kind == "list":
                l = e(div, "list")
                for x in b.rows:
                    e(l, "item", x)
            elif b.kind == "table":
                t = e(div, "table")
                if b.text:
                    e(t, "head", b.text)
                for k, row in enumerate((b.columns, *b.rows)):
                    q = e(t, "row", role="data" if k else "label")
                    for x in row:
                        e(q, "cell", x)
            elif b.kind == "quote":
                c = e(e(div, "p"), "cit")
                e(c, "quote", b.text)
                e(c, "bibl", b.rows[0])
            else:
                e(div, "p", f"{b.figure.title}. {b.text}" if b.figure else b.text)
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)


def write(r: Report, path, form: str | None = None) -> list[Path]:
    """Nothing is overwritten."""
    import json
    path = Path(path)
    form = form or path.suffix.lstrip(".").lower()
    if form not in FORMATS:
        raise Refused(f"'{form}' is not one of: {', '.join(FORMATS)}")
    if path.exists():
        raise FileExistsError(f"{path} exists. Choose another name")
    made = [path]
    if form == "md":
        folder = path.with_name(f"{path.stem}-pictures")
        body, files = markdown(r, folder.name)
        if files:
            folder.mkdir()
            for name, svg in files.items():
                (folder / name).write_text(svg, encoding="utf-8")
            made.append(folder)
        data = body.encode("utf-8")
    else:
        data = {"html": lambda: html(r).encode("utf-8"), "docx": lambda: docx(r), "pdf": lambda: pdf(r), "json": lambda: json.dumps(as_json(r), ensure_ascii=False, indent=2).encode("utf-8"), "tei": lambda: tei(r)}[form]()
    with open(path, "xb") as f:
        f.write(data)
    return made
