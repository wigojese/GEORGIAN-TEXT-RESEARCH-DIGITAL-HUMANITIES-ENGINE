"""Writes the texts of a corpus to a JSON file for the other scripts here. The file holds full texts: keep it outside the repository.

Usage: GTRDH_DSN=... python validation/export_texts.py corpus-name texts.json
"""
import json
import os
import sys
from pathlib import Path

import psycopg

if __name__ == "__main__":
    with psycopg.connect(os.environ["GTRDH_DSN"]) as conn:
        rows = conn.execute("""SELECT d.id, d.title, m.stratum, r.body FROM corpus c JOIN corpus_version v ON v.corpus_id=c.id JOIN corpus_member m ON m.corpus_version_id=v.id JOIN representation r ON r.id=m.representation_id
            JOIN document_version x ON x.id=r.document_version_id JOIN document d ON d.id=x.document_id WHERE c.name=%s AND v.id=(SELECT max(id) FROM corpus_version WHERE corpus_id=c.id) ORDER BY d.id""", (sys.argv[1],)).fetchall()
    Path(sys.argv[2]).write_text(json.dumps([{"id": i, "title": t, **(s or {}), "text": b} for i, t, s, b in rows], ensure_ascii=False), encoding="utf-8")
    print(len(rows), "texts")
