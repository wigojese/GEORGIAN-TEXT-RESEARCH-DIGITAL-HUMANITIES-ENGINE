"""Pictures of two analyses as plain SVG: the map of the narration and the network."""
from html import escape
from math import sqrt

import networkx as nx

from .runs import Refused
from .study import _results, closed_documents

LANES = (("speech_share", "პირდაპირი მეტყველების წილი", False), ("sentence_length", "წინადადების საშუალო სიგრძე", False), ("time", "დროის გამოთქმა, 1000 სიტყვაზე", True), ("looking_back", "მოგონება, 1000 სიტყვაზე", True), ("first_person", "პირველი პირი, 1000 სიტყვაზე", True))
FONT = 'font-family="Noto Sans Georgian, DejaVu Sans, sans-serif"'


def _narrative(rows) -> str:
    width, left, high, gap = 900, 250, 46, 16
    height = len(LANES) * (high + gap) + 60
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {left + width + 20} {height}" {FONT} font-size="12"><rect width="100%" height="100%" fill="#fff"/>']
    for k, (key, label, rate) in enumerate(LANES):
        y = 10 + k * (high + gap)
        v = [1000 * r[key] / r["narrator_words"] if rate and r["narrator_words"] else 0 if rate else r[key] for r in rows]
        top = max(v) or 1
        out.append(f'<text x="0" y="{y + 20}" fill="#222">{escape(label)}</text><text x="0" y="{y + 36}" fill="#666">0 – {top:.3g}</text><line x1="{left}" x2="{left + width}" y1="{y + high}" y2="{y + high}" stroke="#999"/>')
        out += [f'<rect x="{left + width * r["position"] + 1:.1f}" y="{y + high * (1 - x / top):.1f}" width="{max(1, width * r["share_of_text"] - 2):.1f}" height="{high * x / top:.1f}" fill="#33658a"><title>{escape(str(r["title"]))}: {x:.3g}</title></rect>' for r, x in zip(rows, v)]
    y = 10 + len(LANES) * (high + gap)
    out += [f'<text x="{left + width * (r["position"] + r["share_of_text"] / 2):.1f}" y="{y + 8}" text-anchor="middle" fill="#222">{escape(str(r["title"])[:12])}</text>' for r in rows if width * r["share_of_text"] > 9 * min(12, len(str(r["title"])))]
    return "\n".join([*out, f'<text x="{left}" y="{y + 30}" fill="#666">სიგანე: ნაწილის სიგრძე სიტყვებით</text></svg>\n'])


def _network(pairs, people) -> str:
    unit = people[0]["unit"]
    pairs, people = [r for r in pairs if r["unit"] == unit], [r for r in people if r["unit"] == unit]
    g = nx.Graph()
    g.add_nodes_from(r["character"] for r in people)
    g.add_edges_from((*r["pair"], {"weight": r["together"]}) for r in pairs)
    at = nx.circular_layout(sorted(g, key=lambda x: -g.degree(x)))
    top, most = max((r["together"] for r in pairs), default=1), max(r["mentions"] for r in people)
    xy = {k: (400 + 270 * x, 310 + 240 * y) for k, (x, y) in at.items()}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 660" {FONT} font-size="14"><rect width="100%" height="100%" fill="#fff"/>']
    for r in reversed(pairs):
        (a, b), (c, d) = xy[r["pair"][0]], xy[r["pair"][1]]
        out.append(f'<line x1="{a:.1f}" y1="{b:.1f}" x2="{c:.1f}" y2="{d:.1f}" stroke="{"#33658a" if r["p"] <= 0.05 else "#bbb"}" stroke-width="{1 + 7 * r["together"] / top:.1f}"><title>{escape(" - ".join(r["pair"]))}: {r["together"]}</title></line>')
    for r in people:
        x, y = xy[r["character"]]
        size = 5 + 17 * sqrt(r["mentions"] / most)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size:.1f}" fill="#f6ae2d" stroke="#222"/><text x="{x:.1f}" y="{y + (size + 16 if y >= 310 else -size - 6):.1f}" text-anchor="middle" fill="#222">{escape(r["character"])}</text>')
    return "\n".join([*out, f'<text x="10" y="630" fill="#666">ხაზი: ერთად ხსენება ({escape(unit)}), ლურჯი: შემთხვევითზე მეტი (p ≤ 0.05). წრე: ხსენებების რაოდენობა.</text><text x="10" y="650" fill="#666">ერთად ხსენება მეგობრობას ან კავშირს არ ნიშნავს.</text></svg>\n'])


def write(conn, run_id: int, path):
    code = conn.execute("SELECT m.code FROM analysis_run r JOIN method m ON m.id=r.method_id WHERE r.id=%s AND r.status='succeeded'", (run_id,)).fetchone()
    if code is None or code[0] not in ("narrative", "network"):
        raise Refused(f"Run {run_id} is not a finished 'narrative' or 'network' analysis")
    if closed := closed_documents(conn, run_id):
        raise Refused(f"The rights record does not allow the export of derived data for document(s) {', '.join(map(str, closed))}")
    r = _results(conn, run_id)
    with open(path, "x", encoding="utf-8") as f:
        f.write(_narrative(r["units"]) if code[0] == "narrative" else _network(r["pairs"], r["characters"]))
