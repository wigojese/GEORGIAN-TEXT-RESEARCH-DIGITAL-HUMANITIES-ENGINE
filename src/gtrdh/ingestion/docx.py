"""Word files. The font of every run is resolved, because old Georgian texts depend on it."""
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..problems import Problem
from .archive import Archive
from .markup import local, parse_xml
from .model import Extraction, ImportRefused, TextBuilder

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _val(el, path):
    x = el.find(path) if el is not None else None
    return x.get(W + "val") if x is not None else None


class Styles:
    def __init__(self, root):
        self.styles = {}
        self.default = {}
        self.default_paragraph = None
        if root is None:
            return
        self.default = self._fonts(root.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr"))
        for s in root.iter(W + "style"):
            sid = s.get(W + "styleId")
            self.styles[sid] = (_val(s, W + "name"), _val(s, W + "basedOn"), self._fonts(s.find(W + "rPr")))
            if s.get(W + "type") == "paragraph" and s.get(W + "default") in ("1", "true"):
                self.default_paragraph = sid

    @staticmethod
    def _fonts(rpr):
        f = rpr.find(W + "rFonts") if rpr is not None else None
        if f is None:
            return {}
        out = {}
        for k in ("ascii", "hAnsi"):
            if f.get(W + k + "Theme"):
                out[k] = "(theme)"
            elif f.get(W + k):
                out[k] = f.get(W + k)
        return out

    def chain(self, sid):
        seen = set()
        while sid in self.styles and sid not in seen:
            seen.add(sid)
            yield self.styles[sid]
            sid = self.styles[sid][1]

    def font(self, rpr, pstyle):
        """Run, then character style, then paragraph style, then document defaults."""
        sources = [self._fonts(rpr), *(s[2] for s in self.chain(_val(rpr, W + "rStyle"))), *(s[2] for s in self.chain(pstyle or self.default_paragraph)), self.default]
        return {k: next((s[k] for s in sources if k in s), None) for k in ("ascii", "hAnsi")}

    def heading(self, pstyle):
        for name, *_ in self.chain(pstyle):
            if name and name.lower().startswith("heading ") and name[8:].isdigit():
                return name[8:]
        return None


class Reader:
    def __init__(self, archive, problems):
        self.a, self.problems = archive, problems
        styles = archive.read("word/styles.xml")
        self.styles = Styles(parse_xml(styles) if styles else None)
        self.b = TextBuilder()
        self.notes = {}
        self.deleted = self.symbols = 0
        for kind, part in (("footnote", "word/footnotes.xml"), ("endnote", "word/endnotes.xml")):
            if raw := archive.read(part):
                for n in parse_xml(raw).iter(W + kind):
                    if n.get(W + "type") in (None, "normal"):
                        self.notes[kind, n.get(W + "id")] = n

    def run(self, r, pstyle, b):
        fonts = self.styles.font(r.find(W + "rPr"), pstyle)
        for el in r:
            tag = local(el)
            if tag == "t":
                for ch in el.text or "":
                    b.add(ch, fonts["ascii"] if ch < "\x80" else fonts["hAnsi"] or fonts["ascii"])
            elif tag == "tab":
                b.add("\t")
            elif tag in ("br", "cr"):
                b.add("\n")
            elif tag == "noBreakHyphen":
                b.add("\u2011")
            elif tag == "sym":
                # The file names a glyph of a symbol font, not a character. Keep the code in the private use area.
                code = int(el.get(W + "char"), 16)
                b.add(chr(code if code >= 0xE000 else 0xF000 + code))
                self.symbols += 1
            elif tag in ("footnoteReference", "endnoteReference"):
                note = self.notes.get((tag[:-9], el.get(W + "id")))
                if note is not None:
                    sub = TextBuilder()
                    for p in note.iter(W + "p"):
                        sub.new_line()
                        self.inline(p, sub)
                    b.mark("note", b.pos, label=el.get(W + "id"), value={"text": sub.layers([])[-1].text.strip()})
            elif tag == "delText":
                self.deleted += 1

    def inline(self, node, b, pstyle=None):
        for el in node:
            tag = local(el)
            if tag == "r":
                self.run(el, pstyle, b)
            elif tag in ("del", "moveFrom"):
                self.deleted += 1
            elif tag in ("ins", "moveTo", "hyperlink", "smartTag", "sdt", "sdtContent", "fldSimple"):
                self.inline(el, b, pstyle)

    def paragraph(self, p):
        b = self.b
        pstyle = _val(p.find(W + "pPr"), W + "pStyle")
        start = b.pos
        self.inline(p, b, pstyle)
        if b.pos > start:
            h = self.styles.heading(pstyle)
            b.mark("heading" if h else "paragraph", start, label=h)

    def blocks(self, node):
        for el in node:
            tag = local(el)
            if tag == "p":
                if self.started:
                    self.b.add("\n")
                self.started = True
                self.paragraph(el)
            elif tag == "tbl":
                for row in el.iter(W + "tr"):
                    if self.started:
                        self.b.add("\n")
                    self.started = True
                    start = self.b.pos
                    for i, cell in enumerate(row.findall(W + "tc")):
                        if i:
                            self.b.add("\t")
                        for j, p in enumerate(cell.iter(W + "p")):
                            if j:
                                self.b.add(" ")
                            self.inline(p, self.b, _val(p.find(W + "pPr"), W + "pStyle"))
                    self.b.mark("table_row", start)
            elif tag in ("sdt", "sdtContent", "ins"):
                self.blocks(el)

    def read(self, root):
        self.started = False
        self.blocks(root.find(W + "body"))
        if self.deleted:
            self.problems.append(Problem("tracked-changes", "The file holds tracked changes. Inserted text was read, deleted text was left out", count=self.deleted))
        if self.symbols:
            self.problems.append(Problem("symbol-font-character", "Signs from a symbol font were kept as codes. Their meaning depends on the font", count=self.symbols))
        if any(True for _ in root.iter(W + "txbxContent")):
            self.problems.append(Problem("text-box-skipped", "The file has text boxes. Their text was not read"))
        for kind in ("header", "footer"):
            if any(n.startswith(f"word/{kind}") for n in self.a.names):
                self.problems.append(Problem(f"page-{kind}-skipped", f"The page {kind} was not read as text", "info"))


def read_docx(data, max_bytes) -> Extraction:
    a = Archive(data, max_bytes)
    main = a.read("word/document.xml")
    if main is None:
        raise ImportRefused("This container is not a Word document")
    problems: list[Problem] = []
    r = Reader(a, problems)
    root = parse_xml(main)
    if root.find(W + "body") is None:
        raise ImportRefused("The Word document has no body")
    r.read(root)
    hints = {}
    if core := a.read("docProps/core.xml"):
        for el in parse_xml(core):
            if local(el) == "title" and (el.text or "").strip():
                hints["title"] = el.text.strip()
    return Extraction("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", r.b.layers(problems), problems, hints)


def read_doc(path: Path, max_bytes) -> Extraction:
    """Old binary Word files go through LibreOffice. The original stays the source; the version of the converter is recorded."""
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office:
        raise ImportRefused("Reading .doc needs LibreOffice. Install it, or save the file as .docx")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copyfile(path, work / "in.doc")
        try:
            subprocess.run([office, f"-env:UserInstallation=file://{tmp}/profile", "--headless", "--convert-to", "docx", "--outdir", tmp, str(work / "in.doc")],
                           check=True, capture_output=True, timeout=180)
            converted = (work / "in.docx").read_bytes()
        except (subprocess.SubprocessError, FileNotFoundError):
            raise ImportRefused("LibreOffice could not convert this .doc file") from None
        version = subprocess.run([office, f"-env:UserInstallation=file://{tmp}/profile", "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    x = read_docx(converted, max_bytes)
    x.kind, x.media_type = "doc", "application/msword"
    x.parameters["converter"] = version
    x.problems.append(Problem("converted-by-libreoffice", "The text was read from a conversion of the .doc file", "info"))
    return x
