"""Provenance of a document as W3C PROV-JSON: which run made which text from which file, and who was responsible."""


def _activity(conn, p, rel, run_id):
    """A run with its software and the person who started it."""
    t0, t1, params, env, code, ver, aid, who = conn.execute("""SELECT r.started_at, r.finished_at, r.parameters, r.environment, m.code, m.version, a.id, a.preferred_name
        FROM analysis_run r JOIN method m ON m.id=r.method_id LEFT JOIN agent a ON a.id=r.started_by WHERE r.id=%s""", (run_id,)).fetchone()
    run, soft = f"gtrdh:run/{run_id}", f"gtrdh:software/{code}-{ver}"
    p["activity"][run] = {"prov:startTime": t0.isoformat(), "prov:endTime": t1.isoformat() if t1 else None, "gtrdh:parameters": params, "gtrdh:environment": env}
    p["agent"][soft] = {"prov:type": "prov:SoftwareAgent", "prov:label": f"gtrdh {code} {ver}"}
    rel("wasAssociatedWith", activity=run, agent=soft)
    if aid:
        p["agent"][f"gtrdh:agent/{aid}"] = {"prov:type": "prov:Person", "prov:label": who}
        rel("wasAssociatedWith", activity=run, agent=f"gtrdh:agent/{aid}")


def export(conn, document_id: int) -> dict:
    p: dict = {"prefix": {"gtrdh": "urn:gtrdh:", "prov": "http://www.w3.org/ns/prov#"}, "entity": {}, "activity": {}, "agent": {},
               "wasGeneratedBy": {}, "used": {}, "wasDerivedFrom": {}, "wasAssociatedWith": {}, "hadMember": {}}

    def rel(kind, **kw):
        row = {f"prov:{k}": v for k, v in kw.items()}
        if row not in p[kind].values():
            p[kind][f"_:{kind}{len(p[kind]) + 1}"] = row

    title = conn.execute("SELECT title FROM document WHERE id=%s", (document_id,)).fetchone()
    if title is None:
        raise LookupError(f"There is no document {document_id}")
    doc = f"gtrdh:document/{document_id}"
    p["entity"][doc] = {"prov:label": title[0], "prov:type": "prov:Collection"}
    rows = conn.execute("""SELECT v.version_no, v.change_note, f.sha256, f.media_type, f.original_name, f.retrieved_from, v.run_id, v.id
        FROM document_version v JOIN source_file f ON f.id=v.source_file_id WHERE v.document_id=%s ORDER BY v.version_no""", (document_id,)).fetchall()
    for no, note, sha, media, name, src, run_id, vid in rows:
        file = f"gtrdh:file/{sha}"
        p["entity"][file] = {k: v for k, v in {"prov:label": name, "gtrdh:mediaType": media, "gtrdh:sha256": sha, "gtrdh:retrievedFrom": src, "gtrdh:version": no, "gtrdh:changeNote": note}.items() if v is not None}
        if run_id:
            _activity(conn, p, rel, run_id)
            rel("used", activity=f"gtrdh:run/{run_id}", entity=file)
        for rid, layer, variant, body_sha, parent, made_by in conn.execute("SELECT id, layer::text, variant, body_sha256, derived_from_id, run_id FROM representation WHERE document_version_id=%s ORDER BY id", (vid,)):
            rep = f"gtrdh:representation/{rid}"
            p["entity"][rep] = {"prov:label": f"{layer}, {variant}", "gtrdh:sha256": body_sha}
            rel("hadMember", collection=doc, entity=rep)
            rel("wasDerivedFrom", generatedEntity=rep, usedEntity=f"gtrdh:representation/{parent}" if parent else file)
            if made_by:
                rel("wasGeneratedBy", entity=rep, activity=f"gtrdh:run/{made_by}")
                if parent and made_by != run_id:
                    _activity(conn, p, rel, made_by)
                    rel("used", activity=f"gtrdh:run/{made_by}", entity=f"gtrdh:representation/{parent}")
    return p
