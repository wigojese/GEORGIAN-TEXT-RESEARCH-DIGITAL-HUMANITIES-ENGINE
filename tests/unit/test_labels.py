import re
from pathlib import Path

from gtrdh import labels, metadata, study


def test_every_analysis_and_setting_has_a_georgian_name_question_and_limits():
    for code, a in study.ANALYSES.items():
        m = labels.METHODS[code]
        assert m.name and m.question.endswith("?") and m.limits
        assert not [k for k in a.defaults if k not in labels.SETTINGS], code


def test_every_metadata_field_has_a_georgian_name():
    assert set(labels.FIELDS) == set(metadata.FIELDS)


def test_a_known_warning_is_translated_with_its_numbers_and_an_unknown_one_stays():
    assert labels.warning("With 3 characters a table says more than a graph or a measure").startswith("პერსონაჟი სულ 3")
    assert labels.warning("Something new") == "Something new"


def test_every_warning_written_in_the_program_has_a_translation():
    """Literal warnings in the code. Those with inserted values are filled with a number."""
    missing = []
    for f in [Path("src/gtrdh/study.py"), *Path("src/gtrdh").glob("*/analyses.py"), Path("src/gtrdh/analysis/lexical.py")]:
        for x in re.findall(r'warnings\.append\((f?)"((?:[^"\\]|\\.)*)"', f.read_text(encoding="utf-8")):
            s = re.sub(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", "7", x[1]) if x[0] else x[1]
            if s.endswith(": "):                   # the rest is joined with +
                s += "A. Differences may come from editing" if "layer" in s else "A. They may be different texts"
            if labels.warning(s) == s:
                missing.append(s)
    assert not missing
