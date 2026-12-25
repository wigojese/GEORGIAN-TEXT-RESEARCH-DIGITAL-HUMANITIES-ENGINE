"""What we say about a text, with a source for every statement, and what we may do with it."""
from datetime import date
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

FIELDS = {
    "title": "Title as given in the edition used", "alternative_title": "Other titles", "author": "Author, if known", "attributed_author": "Author by attribution only",
    "author_confidence": "How sure the authorship is, and who says so", "composition_date": "When the work was composed", "date_range": "Wider range, if the date is disputed",
    "manuscript_date": "Date of the manuscript used", "publication_date": "Date of the edition used", "language": "Language of this text", "historical_period": "Old, Middle, New or Modern Georgian",
    "genre": "Genre", "subgenre": "Subgenre", "original_or_translation": "original, translation, adaptation, paraphrase, compilation, redaction", "source_language": "For translations: from",
    "target_language": "For translations: into", "manuscript_witnesses": "Known manuscripts, with shelfmarks", "edition": "Full reference of the edition", "editor": "Editor", "publisher": "Publisher",
    "archive": "Holding institution", "shelfmark": "Shelfmark", "provenance": "History of the object", "geographic_origin": "Where it was made", "transcription_type": "diplomatic, critical, normalized, ocr, manual",
    "normalization_status": "What was already changed in the spelling", "source_url": "Address the file came from", "license": "Licence as stated", "rights_holder": "Who holds the rights",
    "text_quality": "Known faults of this digital text", "notes": "Anything else",
}
Status = Literal["known", "uncertain", "disputed", "unknown", "not_applicable"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Statement(Strict):
    value: Any
    source: str = Field(min_length=1)
    date_from: int | None = Field(None, alias="from")
    date_to: int | None = Field(None, alias="to")

    @model_validator(mode="after")
    def _dates(self):
        _check_dates(self)
        return self


def _check_dates(s):
    if s.date_from is not None and s.date_to is not None and s.date_from > s.date_to:
        raise ValueError("'from' is later than 'to'")


class MetaField(Strict):
    """unknown means: looked for and not known. A field that is left out was not looked at."""
    status: Status
    value: Any = None
    source: str | None = None
    certainty: Literal["certain", "probable", "possible", "disputed", "unknown"] | None = None
    date_from: int | None = Field(None, alias="from")
    date_to: int | None = Field(None, alias="to")
    statements: list[Statement] = []

    @model_validator(mode="after")
    def _consistent(self):
        _check_dates(self)
        if self.status in ("known", "uncertain"):
            if self.value in (None, ""):
                raise ValueError(f"status '{self.status}' needs a value")
            if not self.source:
                raise ValueError("a value needs a source: say where it was read")
        elif self.value is not None or self.date_from is not None or self.date_to is not None:
            raise ValueError(f"status '{self.status}' cannot carry a value")
        if (self.status == "disputed") != bool(self.statements) or (self.statements and len(self.statements) < 2):
            raise ValueError("a disputed field needs at least two statements, and only a disputed field has them")
        fixed = {"known": "certain", "disputed": "disputed", "unknown": "unknown", "not_applicable": "unknown"}
        if self.status == "uncertain":
            if self.certainty not in (None, "probable", "possible"):
                raise ValueError("an uncertain value is 'probable' or 'possible'")
            self.certainty = self.certainty or "possible"
        else:
            if self.certainty not in (None, fixed[self.status]):
                raise ValueError(f"certainty '{self.certainty}' does not fit status '{self.status}'")
            self.certainty = fixed[self.status]
        return self


class Rights(Strict):
    """Everything not stated is not allowed."""
    basis: str = Field(min_length=1)
    checked_on: date
    licence: str | None = None
    rights_holder: str | None = None
    may_store: bool = False
    may_show_full: bool = False
    snippet_chars: int = Field(0, ge=0)
    may_export_text: bool = False
    may_export_derived: bool = False
    may_send_external: bool = False
    may_train: bool = False
    commercial_use: bool = False
    notes: str | None = None


def check_fields(metadata: dict[str, MetaField]):
    if wrong := sorted(set(metadata) - set(FIELDS)):
        raise ValueError(f"unknown metadata fields: {', '.join(wrong)}")


class ImportRecord(Strict):
    metadata: dict[str, MetaField]
    rights: Rights

    @model_validator(mode="after")
    def _fields(self):
        check_fields(self.metadata)
        t = self.metadata.get("title")
        if t is None or not isinstance(t.value, str) or not t.value.strip():
            raise ValueError("a title is needed. For an untitled text give a working title with status 'uncertain'")
        return self


def load(path) -> ImportRecord:
    return ImportRecord.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def template() -> str:
    """A form with every field set to 'unknown'. Delete the fields you did not look at."""
    out = ["# status: known | uncertain | disputed | unknown | not_applicable",
           "# A value needs a source:   author: {status: known, value: ..., source: ...}",
           "# Dates:                    composition_date: {status: uncertain, value: as written, from: 1100, to: 1300, source: ...}",
           "# Disputed:                 author: {status: disputed, statements: [{value: A, source: ...}, {value: B, source: ...}]}",
           "# 'unknown' means you looked and it is not known. Delete a field if you did not look.", "metadata:"]
    for name, meaning in FIELDS.items():
        out.append(f"  {name}: {{status: unknown}}".ljust(48) + f"# {meaning}")
    out += ["rights:                       # what is not allowed here stays forbidden", "  basis:                      # where you read the terms", f"  checked_on: {date.today()}",
            "  licence:", "  rights_holder:", "  may_store: false", "  may_show_full: false", "  snippet_chars: 0", "  may_export_text: false", "  may_export_derived: false",
            "  may_send_external: false    # to language models or other services", "  may_train: false", "  commercial_use: false", ""]
    return "\n".join(out)
