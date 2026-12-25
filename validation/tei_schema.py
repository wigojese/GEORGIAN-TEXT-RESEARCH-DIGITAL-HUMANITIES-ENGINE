"""Do the TEI files that the program writes follow the TEI schema?

Usage: python validation/tei_schema.py tei_all.rng FILE.xml ...     The schema: https://tei-c.org/release/xml/tei/custom/schema/relaxng/tei_all.rng
"""
import sys
from collections import Counter

from lxml import etree


def main(schema, files):
    rng = etree.RelaxNG(etree.parse(schema))
    bad = 0
    for f in files:
        ok = rng.validate(etree.parse(f))
        bad += not ok
        print(f, "valid" if ok else "NOT valid", "" if ok else Counter(e.message for e in rng.error_log).most_common(5), *([] if ok else [f"line {rng.error_log[0].line}"]))
    return bad


if __name__ == "__main__":
    sys.exit(min(1, main(sys.argv[1], sys.argv[2:])))
