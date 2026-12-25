"""Phase 6 on stored texts: normalized layers, words, sentences and readings, each as a recorded run."""
from dataclasses import dataclass
from pathlib import Path

from psycopg.types.json import Jsonb

from .linguistic import udpipe
from .linguistic.attested import Attested
from .linguistic.conllu import as_text, parse, serialize
from .preprocessing import normalize as norm
from .preprocessing import profiles, tokenize
from .runs import Method, Refused, recorded

BLOCKS = ("paragraph", "heading", "division", "stanza", "item", "speech", "utterance", "speaker", "stage", "sentence")
NORMALIZE = Method("normalize", "1", "Normalization by a named profile", "tested", "How does the text read under this profile?", "characters changed, by rule",
                   "the profile fits the period and the purpose", "editors have already changed spelling before the text reached us", "rules look at letters, not at words; search profiles also join forms that differ in meaning")
TOKENIZE = Method("tokenize", tokenize.VERSION, "Words and sentences by rule", "tested", "Where do written words and sentences begin and end?", "word, number, punctuation, sentence",
                  "words are divided by spaces and punctuation", "punctuation was often added by a modern editor", "scriptio continua is not divided; sentences in Old Georgian follow the editor's punctuation")
TREEBANK = Method("treebank-analysis", "1", "Analyses taken from a treebank file", "tested", "What does the treebank say about each word?", "lemma, part of speech, features, relations",
                  "the file is internally correct", "treebanks choose dictionary forms differently", "parts marked by the authors as automatic draft are drafts here too")
ATTESTED = Method("attested-forms", "1", "Readings from attested forms and endings", "tested", "Which readings does this form have in the named treebanks?", "lemma, part of speech, features",
                  "the treebank is of the same period and spelling", "genre and spelling of the treebank", "does not look at the sentence; guessed readings are right about half the time")
UDPIPE = Method("udpipe", "2", "UDPipe 2 web service", "tested", "What does the named model predict for each word?", "lemma, part of speech, features, relations",
                "the model was trained on this kind of text", "all Georgian models were trained on modern texts", "a draft for Old and Middle Georgian")


@dataclass
class NormalizedLayer:
    run_id: int
    representation_id: int
    source_layer: str
    variant: str
    changes: list
    problems: list


@dataclass
class Tokenized:
    run_id: int
    tokenization_id: int
    representation_id: int
    layer: str
    tokens: int
    words: int
    sentences: int


@dataclass
class Annotated:
    run_id: int
    annotation_set_id: int
    tokenization_id: int
    words: int
    without_reading: int
    details: dict


def find_layer(conn, document_id: int, layer: str | None = None, variant: str | None = None) -> tuple[int, str, str, str]:
    """(id, layer, variant, text). Without a wish: the newest normalized layer, else the corrected, else the diplomatic one. Search layers only on request."""
    row = conn.execute("""SELECT r.id, r.layer::text, r.variant, r.body FROM representation r JOIN document_version v ON v.id=r.document_version_id
        WHERE v.document_id=%(d)s AND v.version_no=(SELECT max(version_no) FROM document_version WHERE document_id=%(d)s) AND r.variant<>'as_encoded'
          AND (r.layer::text=%(l)s OR (%(l)s::text IS NULL AND (r.layer<>'analytical' OR %(v)s::text IS NOT NULL))) AND (%(v)s::text IS NULL OR r.variant=%(v)s)
        ORDER BY array_position(ARRAY['normalized','corrected','diplomatic','analytical'], r.layer::text), r.id DESC LIMIT 1""", {"d": document_id, "l": layer, "v": variant}).fetchone()
    if row is None:
        if conn.execute("SELECT 1 FROM document WHERE id=%s", (document_id,)).fetchone() is None:
            raise Refused(f"There is no document {document_id}")
        raise Refused(f"Document {document_id} has no such text layer. See: gtrdh show {document_id}")
    return row


def find_tokenization(conn, document_id: int, layer=None, variant=None, tokenization_id=None):
    """(id, representation id, layer, variant, stage) of the newest word division, of the wished layer if one is named."""
    row = conn.execute("""SELECT z.id, r.id, r.layer::text, r.variant, z.stage FROM tokenization z JOIN representation r ON r.id=z.representation_id JOIN document_version v ON v.id=r.document_version_id
        WHERE v.document_id=%(d)s AND (%(t)s::bigint IS NULL OR z.id=%(t)s) AND (%(l)s::text IS NULL OR r.layer::text=%(l)s) AND (%(v)s::text IS NULL OR r.variant=%(v)s)
          AND (%(l)s::text IS NOT NULL OR %(t)s::bigint IS NOT NULL OR %(v)s::text IS NOT NULL OR r.layer<>'analytical')
        ORDER BY v.version_no DESC, z.id DESC LIMIT 1""", {"d": document_id, "t": tokenization_id, "l": layer, "v": variant}).fetchone()
    if row is None:
        raise Refused(f"Document {document_id} is not divided into words yet. Run: gtrdh tokenize {document_id} --period old|middle|new|modern")
    return row


def _profile_row(conn, p) -> int:
    conn.execute("INSERT INTO normalization_profile (name, version, rules) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", (p.name, p.version, Jsonb(p.as_dict())))      # two people may use a profile for the first time together
    row = conn.execute("SELECT id, rules FROM normalization_profile WHERE name=%s AND version=%s", (p.name, p.version)).fetchone()
    if row[1] != p.as_dict():
        raise Refused(f"Profile {p.variant} was already used with other rules. Give the changed profile a new version")
    return row[0]


def normalize_document(conn, document_id: int, profile: str, *, by: str, layer=None, variant=None) -> NormalizedLayer:
    p = profiles.load(profile)
    if layer is None and variant is None:              # normalize what the witness or the editor gives, not an earlier normalization
        layer = "corrected" if conn.execute("SELECT 1 FROM representation r JOIN document_version v ON v.id=r.document_version_id WHERE v.document_id=%s AND r.layer='corrected'"
                                            " AND v.version_no=(SELECT max(version_no) FROM document_version WHERE document_id=%s)", (document_id, document_id)).fetchone() else "diplomatic"
    source, source_layer, _, body = find_layer(conn, document_id, layer, variant)
    name = f"{p.variant}:{source_layer}"
    if conn.execute("SELECT 1 FROM representation r WHERE r.document_version_id=(SELECT document_version_id FROM representation WHERE id=%s) AND r.layer::text=%s AND r.variant=%s", (source, p.layer, name)).fetchone():
        raise Refused(f"This text already has the layer {p.layer}/{name}")
    with recorded(conn, NORMALIZE, f"Layer {name} of document {document_id}", by=by, parameters={"profile": p.variant, "layer": source_layer}, inputs=[source]) as run:
        profile_id = _profile_row(conn, p)
        r = norm.apply(body, p)
        rid = conn.execute("INSERT INTO representation (document_version_id, layer, variant, body, body_sha256, derived_from_id, profile_id, run_id)"
                           " SELECT document_version_id, %s, %s, %s, '', id, %s, %s FROM representation WHERE id=%s RETURNING id", (p.layer, name, r.text, profile_id, run.id, source)).fetchone()[0]
        with conn.cursor() as c, c.copy("COPY representation_alignment (representation_id, ord, start_pos, end_pos, parent_start, parent_end, rule) FROM STDIN") as copy:
            for i, a in enumerate(r.alignment, 1):
                copy.write_row((rid, i, a.start, a.end, a.parent_start, a.parent_end, a.rule))
        _carry_segments(conn, source, rid, norm.PositionMap(r.alignment), run.id)
        for x in r.problems:
            conn.execute("INSERT INTO import_problem (run_id, representation_id, code, severity, message, start_pos, end_pos, cases) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", (run.id, rid, x.code, x.severity, x.message, x.start, x.end, x.count))
        changed = norm.changes(body, r)
        run.notes["changes"] = {c["rule"]: c["count"] for c in changed}
    return NormalizedLayer(run.id, rid, source_layer, name, changed, r.problems)


def compare_layers(conn, document_id: int, *, layer=None, variant=None, limit=200) -> dict:
    """Every place where a derived layer differs from the layer it was made from, and by which rule."""
    rid, name, var, body = find_layer(conn, document_id, layer, variant)
    parent = conn.execute("SELECT p.id, p.layer::text, p.variant, p.body FROM representation r JOIN representation p ON p.id=r.derived_from_id WHERE r.id=%s", (rid,)).fetchone()
    if parent is None:
        raise Refused(f"The layer {name}/{var} is not made from another one. Run: gtrdh normalize {document_id} --profile NAME")
    full, snippet = conn.execute("SELECT x.may_show_full, x.snippet_chars FROM document d JOIN rights_record x ON x.id=d.rights_id WHERE d.id=%s", (document_id,)).fetchone()
    places = []
    for s, e, ps, pe, rule in conn.execute("SELECT start_pos, end_pos, parent_start, parent_end, rule FROM representation_alignment WHERE representation_id=%s AND rule IS NOT NULL AND rule<>'copy' ORDER BY ord", (rid,)):
        if places and places[-1][4] == rule and places[-1][1] == s and places[-1][3] == ps:          # neighbouring letters of one word
            places[-1][1], places[-1][3] = e, pe
        else:
            places.append([s, e, ps, pe, rule])
    total, out = len(places), []
    for s, e, ps, pe, rule in places[:limit]:
        show = full or max(e - s, pe - ps) <= snippet
        out.append({"rule": rule, "original": parent[3][ps:pe] if show else None, "normalized": body[s:e] if show else None, "original_place": [ps, pe], "place": [s, e]})
    return {"layer": f"{name}/{var}", "made_from": f"{parent[1]}/{parent[2]}", "total": total, "changes": out}


def _carry_segments(conn, source, target, positions, run_id):
    """Pages, paragraphs, verse lines and editorial marks of the source, at their new places."""
    sets = conn.execute("SELECT id, scheme, scheme_version, origin::text, is_draft FROM segment_set WHERE representation_id=%s AND origin='A_source' ORDER BY id", (source,)).fetchall()
    for sid, scheme, ver, origin, draft in sets:
        new = conn.execute("INSERT INTO segment_set (representation_id, scheme, scheme_version, origin, run_id, is_draft) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id", (target, scheme, ver, origin, run_id, draft)).fetchone()[0]
        rows = conn.execute("SELECT kind, ord, label, value, start_pos, end_pos FROM segment WHERE segment_set_id=%s ORDER BY id", (sid,)).fetchall()
        with conn.cursor() as c, c.copy("COPY segment (segment_set_id, representation_id, kind, ord, label, value, start_pos, end_pos) FROM STDIN") as copy:
            for kind, no, label, value, s, e in rows:
                copy.write_row((new, target, kind, no, label, Jsonb(value) if value is not None else None, *positions.from_parent(s, e)))


def _store_tokens(conn, run, representation, rules, version, stage, sentence_spans, tokens, parameters) -> tuple[int, list[int]]:
    """tokens: (start, end, form, kind, index of the sentence)."""
    origin = "A_source" if rules == "treebank" else "B_measurement"
    sset = conn.execute("INSERT INTO segment_set (representation_id, scheme, scheme_version, origin, run_id, is_draft) VALUES (%s,%s,%s,%s,%s,false) RETURNING id",
                        (representation, f"sentences:{rules}", version, origin, run.id)).fetchone()[0]
    with conn.cursor() as c, c.copy("COPY segment (segment_set_id, representation_id, kind, ord, start_pos, end_pos) FROM STDIN") as copy:
        for i, (s, e) in enumerate(sentence_spans, 1):
            copy.write_row((sset, representation, "sentence", i, s, e))
    sid = [r[0] for r in conn.execute("SELECT id FROM segment WHERE segment_set_id=%s ORDER BY ord", (sset,))]
    tz = conn.execute("INSERT INTO tokenization (representation_id, rules, rules_version, stage, parameters, sentence_set_id, run_id) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                      (representation, rules, version, stage, Jsonb(parameters), sset, run.id)).fetchone()[0]
    with conn.cursor() as c, c.copy("COPY token (tokenization_id, representation_id, sentence_id, ord, start_pos, end_pos, form, kind) FROM STDIN") as copy:
        for i, (s, e, form, kind, k) in enumerate(tokens, 1):
            copy.write_row((tz, representation, sid[k], i, s, e, form, kind))
    return tz, [r[0] for r in conn.execute("SELECT id FROM token WHERE tokenization_id=%s ORDER BY ord", (tz,))]


def tokenize_document(conn, document_id: int, period: str, *, by: str, layer=None, variant=None, colon_ends=False) -> Tokenized:
    rid, name, var, body = find_layer(conn, document_id, layer, variant)
    if period not in tokenize.RULES:
        raise Refused(f"Unknown period '{period}'. Use one of: {', '.join(tokenize.RULES)}")
    with recorded(conn, TOKENIZE, f"Words and sentences of document {document_id}", by=by, parameters={"period": period, "layer": name, "variant": var, "colon_ends": colon_ends}, inputs=[rid]) as run:
        breaks = [r[0] for r in conn.execute("SELECT DISTINCT g.start_pos FROM segment g JOIN segment_set s ON s.id=g.segment_set_id WHERE g.representation_id=%s AND s.origin='A_source' AND g.kind=ANY(%s)", (rid, list(BLOCKS)))]
        toks = tokenize.tokenize(body, period)
        if not toks:
            raise Refused("This layer has no words")
        spans = tokenize.sentences(body, toks, period, breaks=breaks, colon_ends=colon_ends)
        rows, k = [], 0
        for t in toks:
            while t.start >= spans[k][1]:
                k += 1
            rows.append((t.start, t.end, t.form, t.kind, k))
        tz, _ = _store_tokens(conn, run, rid, tokenize.RULES[period], tokenize.VERSION, period, spans, rows, {"colon_ends": colon_ends})
    return Tokenized(run.id, tz, rid, f"{name}/{var}", len(toks), sum(t.kind == "word" for t in toks), len(spans))


def _annotation_set(conn, run, representation, tokenization, scheme, convention, origin, draft) -> int:
    return conn.execute("INSERT INTO annotation_set (representation_id, tokenization_id, scheme, scheme_version, lemma_convention, origin, run_id, is_draft) VALUES (%s,%s,%s,'2',%s,%s,%s,%s) RETURNING id",
                        (representation, tokenization, scheme, convention, origin, run.id, draft)).fetchone()[0]


def _store_analyses(conn, aset, convention, stage, rows):
    """rows: (token id, part, part form or None, alternative, lemma, upos, xpos, feats, score, basis)."""
    wanted = sorted({(r[4], r[5]) for r in rows if r[4] and r[5]})
    with conn.cursor() as c:
        c.executemany("INSERT INTO lemma (lemma, convention, stage, upos) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", [(l, convention, stage, u) for l, u in wanted])
    ids = {(l, u): i for i, l, u in conn.execute("SELECT id, lemma, upos FROM lemma WHERE convention=%s AND stage=%s", (convention, stage))}
    with conn.cursor() as c, c.copy("COPY token_analysis (annotation_set_id, token_id, part, part_form, alternative, lemma_id, upos, xpos, feats, score, basis) FROM STDIN") as copy:
        for tid, part, pf, alt, lemma, upos, xpos, feats, score, basis in rows:
            copy.write_row((aset, tid, part, pf, alt, ids.get((lemma, upos)), upos, xpos, Jsonb(feats) if feats else None, score, basis))


def _from_words(token_ids, sentences, basis):
    """Analyses and relations from parsed CoNLL-U whose written words are the given tokens in order."""
    rows, deps, i = [], [], 0
    for s in sentences:
        place = {}
        first = i
        for t in s.tokens:
            for part, w in enumerate(t.words, 1):
                place[w.number] = (token_ids[i], part)
                rows.append((token_ids[i], part, w.form if len(t.words) > 1 else None, 1, w.lemma, w.upos, w.xpos, w.feats, None, basis))
            i += 1
        i = first
        for t in s.tokens:
            for part, w in enumerate(t.words, 1):
                if w.deprel:
                    head = place.get(w.head) if w.head else None
                    deps.append((token_ids[i], part, *(head or (None, None)), w.deprel))
            i += 1
    return rows, deps


def _store_dependencies(conn, aset, deps):
    with conn.cursor() as c, c.copy("COPY dependency (annotation_set_id, token_id, part, head_token_id, head_part, relation) FROM STDIN") as copy:
        for d in deps:
            copy.write_row((aset, *d))


def annotate_from_treebank(conn, store, document_id: int, stage: str, *, convention: str, by: str, join_split_words=False) -> Annotated:
    rid, _, _, body = find_layer(conn, document_id, "diplomatic")
    sha, media = conn.execute("SELECT f.sha256, f.media_type FROM representation r JOIN document_version v ON v.id=r.document_version_id JOIN source_file f ON f.id=v.source_file_id WHERE r.id=%s", (rid,)).fetchone()
    if media != "text/x-conllu":
        raise Refused(f"Document {document_id} is not a treebank file (.conllu)")
    if stage not in tokenize.RULES:
        raise Refused(f"Unknown period '{stage}'. Use one of: {', '.join(tokenize.RULES)}")
    with recorded(conn, TREEBANK, f"Treebank analyses of document {document_id}", by=by, parameters={"convention": convention, "join_split_words": join_split_words, "period": stage}, inputs=[rid]) as run:
        sents = parse(store.read(sha).decode("utf-8"), join_split_words=join_split_words)
        text, placed = as_text(sents)
        if text != body:
            raise Refused("The stored text differs from the treebank file")
        kind = lambda f: "word" if any(c.isalpha() for c in f) else "number" if any(c.isdigit() for c in f) else "punctuation"
        rows = [(s, e, t.form, kind(t.form), k) for k, p in enumerate(placed) for t, s, e in p.tokens]
        tz, ids = _store_tokens(conn, run, rid, "treebank", "1", stage, [(p.start, p.end) for p in placed], rows, {"join_split_words": join_split_words})
        drafts = sum(s.draft for s in sents)
        aset = _annotation_set(conn, run, rid, tz, "UD", convention, "A_source", drafts > 0)
        analyses, deps = _from_words(ids, sents, "source")
        _store_analyses(conn, aset, convention, stage, analyses)
        _store_dependencies(conn, aset, deps)
        run.notes["draft_sentences"] = drafts
    return Annotated(run.id, aset, tz, len(analyses), 0, {"draft_sentences": drafts, "sentences": len(sents)})


def _tokens(conn, tokenization):
    return conn.execute("SELECT id, form, kind, sentence_id FROM token WHERE tokenization_id=%s ORDER BY ord", (tokenization,)).fetchall()


def annotate_attested(conn, document_id: int, files, *, convention: str, by: str, guess=True, layer=None, variant=None) -> Annotated:
    tz, rid, _, _, stage = find_tokenization(conn, document_id, layer, variant)
    sents = []
    for f in files:
        sents += parse(Path(f).read_text(encoding="utf-8"))
    model = Attested.learn(sents, name=convention)
    with recorded(conn, ATTESTED, f"Readings for document {document_id}", by=by, parameters={"files": [Path(f).name for f in files], "guess": guess, **model.fingerprint()}, inputs=[rid]) as run:
        aset = _annotation_set(conn, run, rid, tz, "UD", convention, "D_ml_prediction", True)
        rows, missing, by_basis, words = [], 0, {"attested": 0, "guessed": 0}, 0
        for tid, form, kind, _ in _tokens(conn, tz):
            if kind != "word":
                continue
            words += 1
            divided, single = model.written(form), model.lookup(form, guess=guess and not model.written(form))
            if not divided and not single:
                missing += 1
                continue
            by_basis["attested" if divided else single[0].basis] += 1
            alternatives = [r.parts for r in divided] + [(r,) for r in single]
            for alt, parts in enumerate(alternatives[:5], 1):
                rows += [(tid, n, r.form if len(parts) > 1 else None, alt, r.lemma, r.upos, None, r.feats, r.score, r.basis) for n, r in enumerate(parts, 1)]
        _store_analyses(conn, aset, convention, stage, rows)
        run.notes.update(words=words, without_reading=missing, **by_basis)
        if words and by_basis["attested"] / words < 0.5:
            run.warnings.append("Fewer than half of the words occur in the treebank")
    return Annotated(run.id, aset, tz, words, missing, by_basis)


def annotate_udpipe(conn, document_id: int, model: str, *, convention: str, by: str, layer=None, variant=None, post=udpipe._post) -> Annotated:
    tz, rid, _, _, stage = find_tokenization(conn, document_id, layer, variant)
    toks = _tokens(conn, tz)
    groups: dict[int, list] = {}
    for t in toks:
        groups.setdefault(t[3], []).append(t)
    mid = conn.execute("INSERT INTO model (name, version, provider, is_external, licence) VALUES ('UDPipe', %s, 'LINDAT/CLARIAH-CZ', true, 'models CC BY-NC-SA') ON CONFLICT (name, version) DO UPDATE SET provider=excluded.provider RETURNING id", (model,)).fetchone()[0]
    with recorded(conn, UDPIPE, f"Predicted analyses of document {document_id}", by=by, parameters={"model": model, "url": udpipe.URL}, inputs=[rid], model_id=mid) as run:
        answer, used = udpipe.analyse(serialize([[t[1] for t in g] for g in groups.values()]), model, post=post)
        sents = parse(answer)
        if [t.form for s in sents for t in s.tokens] != [t[1] for t in toks]:
            raise Refused("The service moved word borders, so its answer cannot be placed in the text")
        if used != model:
            mid = conn.execute("INSERT INTO model (name, version, provider, is_external, licence) VALUES ('UDPipe', %s, 'LINDAT/CLARIAH-CZ', true, 'models CC BY-NC-SA') ON CONFLICT (name, version) DO UPDATE SET provider=excluded.provider RETURNING id", (used,)).fetchone()[0]
            conn.execute("UPDATE analysis_run SET model_id=%s WHERE id=%s", (mid, run.id))
        aset = _annotation_set(conn, run, rid, tz, "UD", convention, "D_ml_prediction", True)
        rows, deps = _from_words([t[0] for t in toks], sents, "model")
        _store_analyses(conn, aset, convention, stage, rows)
        _store_dependencies(conn, aset, deps)
        if stage in ("old", "middle"):
            run.warnings.append("The model was trained on modern Georgian. In our test 61 to 70 percent of the lemmas were right on Old and Middle Georgian")
    return Annotated(run.id, aset, tz, len(rows), 0, {"model": used})
