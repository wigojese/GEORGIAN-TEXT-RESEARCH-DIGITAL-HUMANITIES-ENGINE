"""A view and a story as checked documents. They name runs and choices, never numbers: those stay in the results."""
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from .. import study
from ..runs import Refused
from . import adapters, registry

Colour = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Value = str | int | float | bool | None | list[str | int]
FIELDS = {"names": "პერსონაჟები", "units": "თავები", "texts": "ტექსტები", "words": "სიტყვები"}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _blank(cls, v):
        """A line left empty in a sheet means nothing was said there."""
        return {k: x for k, x in v.items() if x is not None} if isinstance(v, dict) else v


class Group(Strict):
    """A grouping made by a person, for example the country of each character. It is not a result of the analysis."""
    name: Short
    members: list[Short] = Field(min_length=1)
    colour: Colour | None = None


class View(Strict):
    version: Literal[1] = 1
    title: Short
    question: str = ""
    form: str
    runs: list[int] = Field(min_length=1, max_length=12)
    state: dict[str, Value] = {}
    colours: list[Colour] = Field([], max_length=12)
    groups: list[Group] = Field([], max_length=12)
    note: str = ""
    beside: "View | None" = None       # a second picture to compare with

    @field_validator("colours")
    @classmethod
    def _seen(cls, v, info):
        form = registry.FORMS.get(info.data.get("form"))
        if form and not form.outlined and (pale := [c for c in v if contrast(c) < 3]):
            raise ValueError(f"These colours cannot be seen on a light page: {', '.join(pale)}")
        return v

    @model_validator(mode="after")
    def _own(self):
        if self.form not in registry.FORMS:
            raise ValueError(f"There is no form '{self.form}'. Known: {', '.join(registry.FORMS)}")
        known = {c.name for c in registry.FORMS[self.form].controls}
        if strange := set(self.state) - known:
            raise ValueError(f"The form '{self.form}' has no control {', '.join(sorted(strange))}. Known: {', '.join(sorted(known))}")
        if not registry.FORMS[self.form].outlined and (pale := [g.colour for g in self.groups if g.colour and contrast(g.colour) < 3]):
            raise ValueError(f"These colours cannot be seen on a light page: {', '.join(pale)}")
        if self.beside and self.beside.beside:
            raise ValueError("A comparison takes two pictures")
        members = [m for g in self.groups for m in g.members]
        if len(set(members)) < len(members):
            raise ValueError("One name stands in two groups")
        return self


class Step(Strict):
    """One place in the text beside the picture, and what the picture then shows."""
    text: Words
    state: dict[str, Value] = {}


class Section(Strict):
    kind: Literal["text", "steps", "travel", "across", "pair", "explore"]
    title: Short
    text: str = ""
    view: View | int | None = None     # a number is a saved view
    steps: list[Step] = Field([], max_length=20)
    side: Literal["left", "right"] = "left"
    trust: str = ""                    # how far the reader may rely on this
    ground: Colour | None = None       # another light ground for this section
    origin: int | None = None          # which section of a proposal it came from
    hidden: bool = False               # kept in the sheet, left out of the page

    @field_validator("ground")
    @classmethod
    def _light(cls, v):
        return light(v)

    @model_validator(mode="after")
    def _whole(self):
        if (self.kind == "text") != (self.view is None):
            raise ValueError("A section of text has no view, and every other section needs one")
        if (self.kind in ("steps", "across", "pair")) != bool(self.steps):
            raise ValueError("Sections 'steps', 'across' and 'pair' need steps, and the others take none")
        if self.kind == "pair" and len(self.steps) not in (2, 3):
            raise ValueError("A comparison takes two or three pictures")
        if self.kind == "across" and len(self.steps) < 3:
            raise ValueError("A sideways section needs at least three panels: fewer fit under each other")
        if self.kind == "text" and not self.text.strip():
            raise ValueError("This section is empty")
        return self


class Opening(Strict):
    """The first screen. `poster` is words alone; the others begin with the material itself."""
    kind: Literal["poster", "picture", "beside", "passage"] = "poster"
    view: View | int | None = None

    @model_validator(mode="after")
    def _whole(self):
        if (self.kind == "poster") != (self.view is None):
            raise ValueError("An opening with a picture or a passage needs a view, and a poster takes none")
        return self


class Story(Strict):
    version: Literal[1] = 1
    title: Short
    question: Short
    introduction: Words
    sections: list[Section] = Field(min_length=1, max_length=20)
    limitations: list[Words] = Field(min_length=1)      # a story without them claims too much
    conclusion: str = ""
    colour: Colour = "#ffffff"
    display: Literal["black", "thin"] = "black"
    direction: Literal["", "text", "space", "time", "levels", "parallel", "experiment"] = ""
    opening: Opening = Opening()
    proposal: int | None = None        # the storyboard it grew out of, if a program or a model proposed one

    @field_validator("colour")
    @classmethod
    def _light(cls, v):
        return light(v)

    @model_validator(mode="after")
    def _seen(self):
        if all(s.hidden for s in self.sections):
            raise ValueError("Every section is hidden")
        return self


def light(v: str | None) -> str | None:
    """A ground may be white, cool or coloured, but light and never beige."""
    if v is None:
        return v
    r, g, b = (int(v[i:i + 2], 16) for i in (1, 3, 5))
    if contrast(v) > 1.5:
        raise ValueError("The ground of a story must be light")
    if r - b > 8 and g - b > 4 and r >= g:
        raise ValueError("The ground of a story is not beige or cream")
    return v


def contrast(colour: str, ground="#ffffff") -> float:
    """WCAG 2 contrast of two colours."""
    def light(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(k * (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for k, x in zip((.2126, .7152, .0722), v))
    a, b = sorted((light(colour), light(ground)), reverse=True)
    return (a + .05) / (b + .05)


def _choices(control, d) -> list | None:
    """The values a control may take with this data. None: anything of the right kind."""
    if control.values:
        return [v for v, _ in control.values]
    if control.source in ("names", "words", "units", "texts", "paragraphs", "passages"):
        return list(range(len(d.get(control.source) or [])))
    if control.source == "labels":
        return sorted({k for t in d["texts"] for k in t["labels"]})
    return None


def check_state(form: registry.Form, state: dict, d: dict):
    for c in form.controls:
        if (v := state.get(c.name)) is None:
            continue
        given, allowed = v if isinstance(v, list) else [v], _choices(c, d)
        if (c.kind == "many") != isinstance(v, list):
            raise Refused(f"The control '{c.name}' takes {'a list' if c.kind == 'many' else 'one value'}")
        if c.kind == "number" and (isinstance(v, (bool, str)) or not c.low <= v <= c.high):
            raise Refused(f"The control '{c.name}' takes a number from {c.low:g} to {c.high:g}")
        if allowed is not None and (wrong := [x for x in given if isinstance(x, bool) or x not in allowed]):
            raise Refused(f"The data have no {c.name} {', '.join(map(str, wrong))}")


def check(conn, view: View, got: dict | None = None) -> dict:
    """Hold the view against the stored results. Refuses a form without its columns. Returns the data."""
    form = registry.FORMS[view.form]
    for n in view.runs:
        r = study.show_run(conn, n)
        if registry.family_of(r["method"]) != form.family:
            raise Refused(f"The form '{view.form}' cannot show run {n} of '{r['method']}'")
        for table, columns in form.needs.items():
            rows = r["results"].get(table) or []
            if missing := [c for c in columns if rows and c not in rows[0]] or ([] if rows else [table]):
                raise Refused(f"Run {n} has no {', '.join(missing)}, which the form '{view.form}' needs")
    got = got or adapters.data(conn, view.runs)
    if view.form not in got["forms"]:
        raise Refused(f"The form '{view.form}' cannot be drawn from these settings of the analysis")
    check_state(form, view.state, got["data"])
    known = set(got["data"].get("names") or [])
    if strange := [m for g in view.groups for m in g.members if m not in known]:
        raise Refused(f"The data have no {', '.join(strange)}")
    if view.beside:
        check(conn, view.beside)
    return got


def describe(view: View, got: dict) -> dict:
    """The full specification: what the person chose, with everything that follows from the form and the runs."""
    f, d, a = registry.FORMS[view.form], got["data"], got["about"]
    texts = [d["document"]] if "document" in d else []
    texts += [t["document"] for t in d.get("texts", []) if isinstance(t, dict)]
    looks, filters = ({c.name: view.state.get(c.name, c.default) for c in f.controls if c.role == role} for role in ("look", "filter"))
    more = {"compared_with": {"analysis_run_id": view.beside.runs, "visualization_type": view.beside.form, "state": view.beside.state}} if view.beside else {}
    return {**more, "visualization_version": view.version, "analysis_run_id": view.runs, "document_ids": texts, "title": view.title, "research_question": view.question or registry.FAMILIES[f.family]["question"],
            "visualization_family": f.family, "visualization_type": f.code, "source_dataset": {"method": a["method"], "tables": list(f.needs)}, "data_fields": {k: list(v) for k, v in f.needs.items()}, "visual_encodings": f.encodings,
            "scale_definitions": f.scale, "color_mapping": view.colours, "grouping": [g.model_dump() for g in view.groups], "filters": filters, "layout": looks, "interactions": f.actions, "breakpoints": {"860px": f.phone},
            "motion_preferences": "prefers-reduced-motion", "accessibility_description": f.shows, "evidence_references": len(adapters.places(got)), "uncertainty_information": {"hides": f.hides, "warnings": a["warnings"], "editions_unknown": a["editions_unknown"]},
            "methodological_notes": [a["limits"], *a["derived"]], "annotations": view.note, "fallback_representation": "table"}


def views_of(conn, story: Story) -> list[View | None]:
    """The view of the opening, then one for each section."""
    from . import saved
    return [saved.view(conn, v)["view"] if isinstance(v, int) else v for v in (story.opening.view, *(s.view for s in story.sections))]


def check_story(conn, story: Story, known: dict | None = None) -> dict[str, dict]:
    """Every view and every step must fit its data. Returns the data by the numbers of the runs. `known`: data already read."""
    out, known = {}, known or {}
    for section, view in zip((None, *story.sections), views_of(conn, story)):
        if view is None:
            continue
        key = "-".join(map(str, view.runs))
        out[key] = check(conn, view, out.get(key) or known.get(key))
        form = registry.FORMS[view.form]
        if section is None:
            if story.opening.kind == "passage" and registry.FORMS[view.form].family == "style":
                raise Refused("Results on style compare whole texts, so there is no passage to open with")
            continue
        if section.kind == "travel" and not form.travels:
            raise Refused(f"The form '{view.form}' cannot follow the scroll. Known: {', '.join(f.code for f in registry.FORMS.values() if f.travels)}")
        for step in section.steps:
            if strange := set(step.state) - {c.name for c in form.controls}:
                raise Refused(f"The form '{view.form}' has no control {', '.join(sorted(strange))}. Known: {', '.join(c.name for c in form.controls)}")
            check_state(form, step.state, out[key]["data"])
    return out


def read(path: Path, kind: type[BaseModel]):
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise Refused("The sheet is empty")
    return kind.model_validate(data)
