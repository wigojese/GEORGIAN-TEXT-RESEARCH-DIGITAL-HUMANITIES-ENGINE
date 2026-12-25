import json
import random

import pytest
from lxml import etree

from gtrdh import study
from gtrdh.cli import main
from gtrdh.editing import apparatus, export, witnesses
from gtrdh.importer import import_file
from gtrdh.metadata import ImportRecord
from gtrdh.runs import Refused
from tests.integration.test_themes import add  # noqa: F401
from tests.unit.test_reuse import invented

pytestmark = pytest.mark.db
NS = {"t": "http://www.tei-c.org/ns/1.0"}
WORDS = "ხოლო წმიდამან შუშანიკ ჰრქუა მას და წარვიდა სახიდ თჳსა დიდითა სიხარულითა".split()


@pytest.fixture
def three(add):  # noqa: F811
    def go(**rights):
        text = invented(random.Random(11), 700)()[:120] + WORDS
        other = [{"სახიდ": "ტაძრად", "თჳსა": "თვისა"}.get(w, w) for w in text]
        rights = {"may_export_text": True, "may_export_derived": True, **rights}
        return [add(" ".join(x) + ".", **rights) for x in (text, other, text[:125] + text[127:])]
    return go


def register(docs, **kw):
    return {"work": "წამება", "source": "test", "witnesses": [{"document": d, "siglum": s} for d, s in zip(docs, "ABC")], **kw}


def compared(conn, docs):
    witnesses.add(conn, register(docs), by="T")
    return study.analyse(conn, "collation", documents=docs, by="T")


def test_registered_witnesses_belong_to_one_work_and_are_compared(conn, three):
    docs = three()
    r = compared(conn, docs)
    w, = [w for w in witnesses.listing(conn) if w["witnesses"][0]["document"] == docs[0]]
    assert w["title"] == "წამება" and [x["siglum"] for x in w["witnesses"]] == ["A", "B", "C"]
    shown = apparatus.show(conn, r.run_id, kinds=["lexical"])
    e = shown["entries"][0]
    assert e["before"].endswith("წარვიდა") and e["after"].startswith("თჳსა") and [(x["text"], x["witnesses"]) for x in e["readings"]] == [("სახიდ", ["A", "C"]), ("ტაძრად", ["B"])]
    assert not any("registered" in x for x in r.warnings) and study.repeat(conn, r.run_id, by="T").same


def test_texts_that_nobody_registered_are_compared_with_a_warning(conn, three):
    r = study.analyse(conn, "collation", documents=three()[:2], by="T")
    assert any("registered" in x for x in r.warnings)
    with pytest.raises(Refused, match="registered"):
        apparatus.keep(conn, r.run_id)


def test_a_judgement_is_by_a_person_with_a_reason_and_others_may_disagree(conn, three):
    r = compared(conn, three())
    n = apparatus.show(conn, r.run_id, kinds=["lexical"])["entries"][0]["entry"]
    with pytest.raises(Refused, match="reason"):
        apparatus.judge(conn, r.run_id, n, "B", "secondary", by="T", reason=" ")
    with pytest.raises(Refused, match="same reading"):
        apparatus.judge(conn, r.run_id, n, "A", "primary", by="T", reason="x", against="C")
    apparatus.judge(conn, r.run_id, n, "B", "secondary", by="T", reason="harder reading is A", against="A")
    apparatus.judge(conn, r.run_id, n, "B", "primary", by="U", reason="the other way")
    e = apparatus.show(conn, r.run_id, kinds=["lexical"])["entries"][0]
    assert [(j["by"], j["direction"], j["against"]) for j in e["judgements"]] == [("T", "secondary", "სახიდ"), ("U", "primary", None)]


def test_a_wrong_register_is_refused(conn, three):
    docs = three()
    for change, message in (({"source": ""}, "source"), ({"witnesses": [{"document": docs[0], "siglum": "A"}, {"document": docs[1], "siglum": "A"}]}, "own sign"),
                            ({"witnesses": [{"document": docs[0], "siglum": "A"}, {"document": docs[1], "siglum": "B", "date": 978}]}, "metadata"),
                            ({"witnesses": [{"document": docs[0], "siglum": "A"}, {"document": docs[1], "siglum": "B", "based_on": "Z"}]}, "based on")):
        with pytest.raises(Refused, match=message):
            witnesses.add(conn, register(docs, **change), by="T")


def test_the_apparatus_as_tei_gives_every_witness_back(conn, store, three, tmp_path, record):
    docs = three()
    r = compared(conn, docs)
    n = apparatus.show(conn, r.run_id, kinds=["lexical"])["entries"][0]["entry"]
    apparatus.judge(conn, r.run_id, n, "B", "secondary", by="T", reason="why")
    data = export.comparison(conn, r.run_id, lead="A")
    root = etree.fromstring(data)
    app = root.find(f".//t:app[@{{http://www.w3.org/XML/1998/namespace}}id='v{n}']", NS)
    assert app.find("t:lem", NS).text == "სახიდ" and app.find("t:rdg", NS).get("type") == "lexical" and "why" in app.find("t:note", NS).text
    p = tmp_path / "w.xml"
    p.write_bytes(data)
    record["rights"]["may_show_full"] = True
    ids = [import_file(conn, store, p, ImportRecord.model_validate(record), by="T", section=s).document_id for s in "AB"]
    body = lambda d: conn.execute("SELECT r.body FROM representation r JOIN document_version v ON v.id=r.document_version_id WHERE v.document_id=%s AND r.layer='diplomatic'", (d,)).fetchone()[0]
    assert body(ids[1]).split() == body(docs[1]).split() and "ტაძრად" not in body(ids[0])


def test_nothing_is_exported_against_the_rights(conn, three):
    docs = three(may_export_text=False)
    r = compared(conn, docs)
    for f in (lambda: export.comparison(conn, r.run_id), lambda: export.document(conn, docs[0])):
        with pytest.raises(Refused, match="does not allow"):
            f()


def test_a_text_with_its_metadata_as_tei(conn, store, tmp_path, record):
    from gtrdh.characters import cast
    from gtrdh.preprocess import tokenize_document
    record["metadata"] |= {"shelfmark": {"status": "known", "value": "A-95", "source": "catalogue"}, "archive": {"status": "known", "value": "საცავი", "source": "catalogue"},
                           "manuscript_date": {"status": "uncertain", "value": "X ს.", "from": 901, "to": 1000, "source": "catalogue"}}
    record["rights"]["may_export_text"] = True
    p = tmp_path / "a.md"
    p.write_text("# თავი\n\nშუშანიკი მოვიდა. შუშანიკმა თქვა.\n", encoding="utf-8")
    d = import_file(conn, store, p, ImportRecord.model_validate(record), by="T").document_id
    tokenize_document(conn, d, "new", by="T")
    cast.add(conn, d, {"characters": [{"name": "შუშანიკი"}]}, by="T")
    root = etree.fromstring(export.document(conn, d, characters=True))
    assert root.find(".//t:msIdentifier/t:idno", NS).text == "A-95" and root.find(".//t:origDate", NS).get("notBefore") == "0901" and root.find(".//t:origDate", NS).get("cert") == "low"
    names = root.findall(".//t:text//t:persName", NS)
    assert [n.text for n in names] == ["შუშანიკი", "შუშანიკმა"] and names[0].get("ref") == "#" + root.find(".//t:listPerson/t:person", NS).get("{http://www.w3.org/XML/1998/namespace}id")
    assert root.find(".//t:div/t:head", NS).text == "თავი"
    with pytest.raises(Refused, match="no normalized"):
        export.document(conn, d, layer="normalized")


def test_the_commands(capsys, conn, dsn, three, tmp_path, monkeypatch):
    import yaml
    monkeypatch.setenv("GTRDH_DSN", dsn)
    docs = three()
    (tmp_path / "w.yaml").write_text(yaml.safe_dump(register(docs), allow_unicode=True), encoding="utf-8")

    def run(*args):
        code = main([str(a) for a in args])
        out = capsys.readouterr()
        return code, out.out + out.err
    assert "siglum" in run("witness", "template")[1] and run("witness", "add", tmp_path / "w.yaml", "--by", "T")[0] == 0 and "წამება" in run("witness", "list")[1]
    n = json.loads(run("analyse", "collation", "--documents", *docs, "--by", "T", "--json")[1])["run_id"]
    assert "ტაძრად" in run("variant", "show", n, "--kind", "lexical")[1]
    assert run("tei", "--run", n, "--out", tmp_path / "x.xml")[0] == 0 and run("tei", docs[0], "--out", tmp_path / "y.xml")[0] == 0
    assert run("tei", "--out", tmp_path / "z.xml")[0] == 2
