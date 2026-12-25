"""Adapter to the UDPipe 2 web service of LINDAT/CLARIAH-CZ. The text leaves this computer, so the rights record must allow it."""
import json
import urllib.parse
import urllib.request

URL = "https://lindat.mff.cuni.cz/services/udpipe/api/process"
CHUNK = 40_000


def _post(url: str, fields: dict) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, urllib.parse.urlencode(fields).encode()), timeout=120) as r:
        return r.read()


def analyse(conllu: str, model: str, *, post=_post) -> tuple[str, str]:
    """Send words with fixed borders and return (CoNLL-U with analyses, exact model name). Long texts go in several parts, cut between sentences."""
    out, used, part = [], None, []
    blocks = [b for b in conllu.split("\n\n") if b.strip()]
    for i, b in enumerate(blocks):
        part.append(b)
        if i + 1 == len(blocks) or sum(map(len, part)) > CHUNK:
            answer = json.loads(post(URL, {"data": "\n\n".join(part) + "\n\n", "model": model, "input": "conllu", "tagger": "", "parser": "", "output": "conllu"}))
            if "result" not in answer:
                raise ValueError("The service gave no result")
            if used not in (None, answer["model"]):
                raise ValueError("The service changed its model during the work")
            used, part = answer["model"], []
            out.append(answer["result"])
    return "".join(out), used or model
