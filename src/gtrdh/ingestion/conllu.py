"""Treebanks in CoNLL-U. The import keeps the text; the analyses are added by `gtrdh annotate --treebank`."""
from ..linguistic import conllu
from .model import Extraction, ImportRefused, Layer, Mark


def read_conllu(data: bytes) -> Extraction:
    try:
        sentences = conllu.parse(data.decode("utf-8"))
        text, placed = conllu.as_text(sentences)
    except UnicodeDecodeError as e:
        raise ImportRefused("A CoNLL-U file must be UTF-8") from e
    except ValueError as e:
        raise ImportRefused(f"This is not a valid CoNLL-U file: {e}") from e
    marks = [Mark("sentence", p.start, p.end, p.sentence.meta.get("sent_id")) for p in placed]
    return Extraction("conllu", "text/x-conllu", [Layer("diplomatic", "default", text, marks)], parameters={"sentences": len(placed), "draft_sentences": sum(p.sentence.draft for p in placed)})
