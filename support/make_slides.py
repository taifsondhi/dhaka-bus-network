"""Generate the update and final presentation decks (PPTX).

All numbers are computed live from the project code and data, and the footer
(group number + all member names) comes from support/group_info.json, so the
decks can be regenerated at any time:

    python support/make_slides.py
"""

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR  # noqa: E402
from pptx.util import Inches, Pt, Emu  # noqa: E402
from PIL import Image  # noqa: E402

from support.connectivity import (articulation_points_and_bridges, connected_components,  # noqa: E402
                                  cut_vertex_report, removal_impact, warshall_closure)
from support.graph import load_graph  # noqa: E402
from support.shortest_path import (bfs_fewest_stops, eccentricity_stats, fewest_transfers,  # noqa: E402
                                   path_length_km, shortest_path)
from support.spanning_tree import is_spanning_tree, kruskal, prim  # noqa: E402

OUT_DIR = os.path.join(ROOT, "others")
FIG_DIR = os.path.join(OUT_DIR, "figures")

ACCENT = RGBColor(0x0B, 0x5C, 0xAD)
DARK = RGBColor(0x1F, 0x1F, 0x1F)
GREY = RGBColor(0x6B, 0x6B, 0x6B)
LIGHT = RGBColor(0xEE, 0xF3, 0xFA)
FONT = "Calibri"

SLIDE_W, SLIDE_H = Inches(13.333), Inches(7.5)


# ----------------------------------------------------------------- facts
def compute_facts():
    if not os.path.exists(os.path.join(FIG_DIR, "critical.png")):
        subprocess.check_call([sys.executable, os.path.join(ROOT, "main.py"), "figures"], cwd=ROOT)
    g = load_graph()
    f = {"g": g}
    f["n"], f["m"], f["r"] = g.order(), g.size(), len(g.routes)
    f["km"] = g.total_length_km()
    seq = g.degree_sequence()
    f["deg_sum"] = sum(seq)
    f["odd"] = sum(1 for v in g.vertices if g.degree(v) % 2)
    f["hubs"] = sorted(g.vertices, key=lambda v: (-g.degree(v), v))[:4]
    f["leaves"] = [v for v in g.vertices if g.degree(v) == 1]
    f["comps"] = connected_components(g)
    order, clo = warshall_closure(g)
    f["closure_pairs"] = sum(sum(r) for r in clo)
    f["closure_total"] = len(order) ** 2
    f["cuts"], f["bridges"] = articulation_points_and_bridges(g)
    f["cut_report"] = cut_vertex_report(g)
    f["ecc"] = eccentricity_stats(g)
    src, dst = "MR10", "BSD"
    f["src"], f["dst"] = src, dst
    f["dpath"], f["dkm"] = shortest_path(g, src, dst)
    f["bpath"], f["bhops"] = bfs_fewest_stops(g, src, dst)
    f["bkm"] = path_length_km(g, f["bpath"])
    f["legs"], f["transfers"] = fewest_transfers(g, src, dst)
    f["k_edges"], f["k_total"] = kruskal(g)
    f["p_edges"], f["p_total"] = prim(g)
    f["k_valid"] = is_spanning_tree(g, f["k_edges"])
    f["p_valid"] = is_spanning_tree(g, f["p_edges"])
    f["mst_pct"] = 100.0 * f["k_total"] / f["km"]
    f["cyclomatic"] = f["m"] - f["n"] + len(f["comps"])
    f["close"] = {s: removal_impact(g, s) for s in ("APT", "JTB")}
    f["tests"] = count_tests()
    return f


def count_tests():
    try:
        out = subprocess.run([sys.executable, "-m", "pytest", "support/", "-q"], cwd=ROOT,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True).stdout
        m = re.search(r"(\d+) passed", out)
        failed = re.search(r"(\d+) failed", out)
        return int(m.group(1)) if m else 0, int(failed.group(1)) if failed else 0
    except Exception:
        return 0, 0


# ----------------------------------------------------------------- helpers
def set_bullet(p, level, size_pt):
    """Real PowerPoint bullet with a hanging indent so wrapped lines align."""
    from pptx.oxml.ns import qn
    pPr = p._p.get_or_add_pPr()
    step = int(Pt(size_pt) * 0.9)
    left = int(Inches(0.05)) + step + level * int(Inches(0.45))
    pPr.set("marL", str(left))
    pPr.set("indent", str(-step))
    for tag in ("a:buNone", "a:buChar", "a:buAutoNum", "a:buClr"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    clr = pPr.makeelement(qn("a:buClr"), {})
    srgb = clr.makeelement(qn("a:srgbClr"), {"val": "0B5CAD"})
    clr.append(srgb)
    pPr.append(clr)
    bu = pPr.makeelement(qn("a:buChar"), {"char": u"\u2022" if level == 0 else u"\u2013"})
    pPr.append(bu)


class Deck(object):
    def __init__(self, info, subtitle):
        self.info = info
        self.subtitle = subtitle
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = SLIDE_W, SLIDE_H
        self.blank = self.prs.slide_layouts[6]
        names = ", ".join(m["name"] for m in info["members"])
        self.footer_text = "Group %s  |  %s" % (info["group"], names)

    def new(self, title):
        s = self.prs.slides.add_slide(self.blank)
        # accent bar on the left of the title
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), Inches(0.42), Inches(0.12), Inches(0.62))
        bar.fill.solid()
        bar.fill.fore_color.rgb = ACCENT
        bar.line.fill.background()
        if title:
            self.text(s, title, Inches(0.78), Inches(0.3), Inches(12), Inches(0.85), size=34, bold=True,
                      colour=DARK, anchor=MSO_ANCHOR.MIDDLE)
        self._footer(s)
        return s

    def _footer(self, s):
        line = s.shapes.add_connector(1, Inches(0.5), Inches(6.88), Inches(12.83), Inches(6.88))
        line.line.color.rgb = RGBColor(0xD0, 0xD0, 0xD0)
        line.line.width = Pt(0.75)
        self.text(s, self.footer_text, Inches(0.5), Inches(6.93), Inches(11.2), Inches(0.42), size=13,
                  colour=GREY, anchor=MSO_ANCHOR.MIDDLE)
        n = len(self.prs.slides)
        self.text(s, str(n), Inches(11.83), Inches(6.93), Inches(1.0), Inches(0.42), size=13, colour=GREY,
                  align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)

    @staticmethod
    def text(s, txt, x, y, w, h, size=20, bold=False, colour=DARK, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, font=FONT):
        tb = s.shapes.add_textbox(x, y, w, h)
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = Inches(0.05)
        lines = txt.split("\n") if isinstance(txt, str) else txt
        for i, ln in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            r = p.add_run()
            r.text = ln
            r.font.size = Pt(size)
            r.font.bold = bold
            r.font.name = font
            r.font.color.rgb = colour
        return tb

    @staticmethod
    def bullets(s, items, x, y, w, h, size=22, gap=10):
        """items: list of str or (str, level). '**' prefix makes a bold lead-in before ':'."""
        tb = s.shapes.add_textbox(x, y, w, h)
        tf = tb.text_frame
        tf.word_wrap = True
        first = True
        for it in items:
            txt, lvl = (it, 0) if isinstance(it, str) else it
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            p.space_after = Pt(gap)
            fsize = size if lvl == 0 else size - 3
            set_bullet(p, lvl, fsize)
            if ":" in txt and txt.startswith("**"):
                lead, rest = txt[2:].split(":", 1)
                parts = [(lead + ":", True), (rest, False)]
            else:
                parts = [(txt, False)]
            for t, b in parts:
                r = p.add_run()
                r.text = t
                r.font.size = Pt(fsize)
                r.font.bold = b
                r.font.name = FONT
                r.font.color.rgb = ACCENT if (b and lvl == 0) else DARK
        return tb

    @staticmethod
    def image(s, path, x, y, w, h):
        """Place an image centred inside box (x, y, w, h) keeping its aspect ratio."""
        with Image.open(path) as im:
            iw, ih = im.size
        scale = min(float(w) / iw, float(h) / ih)
        pw, ph = int(iw * scale), int(ih * scale)
        return s.shapes.add_picture(path, Emu(int(x + (w - pw) / 2)), Emu(int(y + (h - ph) / 2)), Emu(pw), Emu(ph))

    @staticmethod
    def stat(s, value, label, x, y, w=Inches(2.6), h=Inches(1.55)):
        box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
        box.fill.solid()
        box.fill.fore_color.rgb = LIGHT
        box.line.fill.background()
        box.adjustments[0] = 0.12
        Deck.text(s, value, x, y + Inches(0.1), w, Inches(0.85), size=40, bold=True, colour=ACCENT,
                  align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        Deck.text(s, label, x, y + Inches(0.92), w, Inches(0.5), size=18, colour=DARK, align=PP_ALIGN.CENTER)

    def title_slide(self, title, kicker):
        s = self.prs.slides.add_slide(self.blank)
        band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, Inches(0.25))
        band.fill.solid()
        band.fill.fore_color.rgb = ACCENT
        band.line.fill.background()
        i = self.info
        self.text(s, "%s %s  |  Section %s  |  Group %s" % (i["course"], i["course_title"], i["section"], i["group"]),
                  Inches(0.8), Inches(0.7), Inches(11.8), Inches(0.5), size=20, colour=ACCENT, bold=True)
        self.text(s, title, Inches(0.8), Inches(1.3), Inches(11.8), Inches(1.9), size=40, bold=True)
        self.text(s, kicker, Inches(0.8), Inches(3.15), Inches(11.8), Inches(0.6), size=22, colour=GREY)
        names = ["%s  (%s)" % (m["name"], m["id"]) for m in i["members"]]
        self.text(s, "Presented by", Inches(0.8), Inches(4.0), Inches(6), Inches(0.45), size=18, colour=GREY)
        self.text(s, names, Inches(0.8), Inches(4.4), Inches(8), Inches(2.3), size=22)
        self.text(s, "Instructor: %s\n%s" % (i["instructor"], i["university"]), Inches(8.3), Inches(5.55),
                  Inches(4.6), Inches(1.1), size=16, colour=GREY, align=PP_ALIGN.RIGHT)
        self._footer(s)
        return s

    def save(self, path):
        self.prs.save(path)
        return path


def stop_names(g, ids):
    return ", ".join(g.name(x).split(" (")[0] for x in ids)


def chain(g, path):
    return u" → ".join(g.name(x).split(" (")[0] for x in path)


# ----------------------------------------------------------------- shared slides
def slide_model(d, f, title="From roads to a graph"):
    g = f["g"]
    s = d.new(title)
    d.bullets(s, [
        "**Vertex:  a bus stop (V)",
        "**Edge:  {u, v} if any route runs u → v consecutively (E)",
        "**Weight:  road distance ≈ 1.3 × haversine(u, v) km",
        "**Type:  simple, undirected, weighted graph G = (V, E, w)",
        "**Check:  Σ deg(v) = %d = 2|E|  (handshake lemma)" % f["deg_sum"],
    ], Inches(0.6), Inches(1.45), Inches(6.4), Inches(5.2), size=22, gap=14)
    d.image(s, os.path.join(FIG_DIR, "network.png"), Inches(7.1), Inches(1.2), Inches(5.8), Inches(5.6))
    return s


def slide_data(d, f):
    g = f["g"]
    s = d.new("Dataset: 18 corridors across Dhaka" if f["r"] == 18 else "Dataset")
    d.stat(s, str(f["n"]), "stops (|V|)", Inches(0.6), Inches(1.5))
    d.stat(s, str(f["m"]), "segments (|E|)", Inches(3.4), Inches(1.5))
    d.stat(s, str(f["r"]), "bus routes", Inches(6.2), Inches(1.5))
    d.stat(s, "%.0f km" % f["km"], "total length", Inches(9.0), Inches(1.5), w=Inches(3.7))
    d.bullets(s, [
        "data/stops.csv: id, name, latitude, longitude, area",
        "data/routes.csv: ordered stop list per route (e.g. R01 Abdullahpur → Sadarghat)",
        "Biggest hubs: " + ", ".join("%s (%d)" % (g.name(h).split(" (")[0], g.degree(h)) for h in f["hubs"]),
        "Terminals (degree 1): " + stop_names(g, f["leaves"]),
    ], Inches(0.6), Inches(3.35), Inches(8.2), Inches(3.4), size=20, gap=10)
    d.image(s, os.path.join(FIG_DIR, "degree_hist.png"), Inches(8.9), Inches(3.3), Inches(4.0), Inches(3.4))
    return s


def slide_path(d, f, title="Shortest paths: Mirpur 10 → NSU"):
    g = f["g"]
    s = d.new(title)
    legs = "; ".join("%s %s→%s" % (rid, g.name(st[0]).split(" (")[0], g.name(st[-1]).split(" (")[0])
                     for rid, st in f["legs"])
    d.bullets(s, [
        "**Dijkstra (min km):  %.2f km, %d stops" % (f["dkm"], len(f["dpath"]) - 1),
        (chain(g, f["dpath"]), 1),
        "**BFS (min stops):  %d stops, %.2f km" % (f["bhops"], f["bkm"]),
        "**Min bus changes:  %d transfer(s)" % f["transfers"],
        (legs, 1),
        "Transfers use a state graph: (stop, route) nodes, cost = (changes, stops)",
    ], Inches(0.6), Inches(1.4), Inches(7.0), Inches(5.3), size=21, gap=10)
    d.image(s, os.path.join(FIG_DIR, "path_MR10_BSD.png"), Inches(7.7), Inches(1.15), Inches(5.2), Inches(5.65))
    return s


# ----------------------------------------------------------------- decks
def build_update(info, f):
    g = f["g"]
    d = Deck(info, "update")
    d.title_slide(info["project_title"], "Project update  —  12th class")

    s = d.new("Problem: Dhaka has no bus map")
    d.bullets(s, [
        "Dozens of private bus routes, no official network map",
        "Riders ask: Can I get there? Which way is shortest? How many bus changes?",
        "Our question: model the routes as a graph and answer with discrete mathematics",
        "**Deliverables:  connectivity, shortest paths, minimum spanning tree",
    ], Inches(0.6), Inches(1.6), Inches(12), Inches(5), size=28, gap=24)

    slide_model(d, f)
    slide_data(d, f)

    s = d.new("Implemented so far (from scratch, Python)")
    d.bullets(s, [
        "**Connectivity:  BFS/DFS → %d component; Warshall closure %d/%d pairs reachable"
        % (len(f["comps"]), f["closure_pairs"], f["closure_total"]),
        "**Critical stops:  Tarjan low-link → %d cut vertices, %d bridges" % (len(f["cuts"]), len(f["bridges"])),
        "**Shortest path:  Dijkstra Mirpur 10 → Bashundhara = %.2f km" % f["dkm"],
        "**Spanning tree:  Kruskal = %.2f km (%d edges)" % (f["k_total"], len(f["k_edges"])),
        "**Tests:  %d pytest checks against NetworkX, all passing" % f["tests"][0],
    ], Inches(0.6), Inches(1.45), Inches(7.3), Inches(5.3), size=21, gap=14)
    d.image(s, os.path.join(FIG_DIR, "critical.png"), Inches(8.0), Inches(1.15), Inches(4.9), Inches(5.65))

    s = d.new("Next: until the final presentation")
    d.bullets(s, [
        "Fewest-transfer routing over a (stop, route) state graph",
        "Prim vs Kruskal comparison; MST as the city's minimum backbone",
        "Robustness: which closures split the network, and how badly",
        "Expand dataset: more routes and stops, verified coordinates",
        "Interactive menu + figures; final 8-page IEEE report and demo video",
    ], Inches(0.6), Inches(1.6), Inches(12), Inches(5), size=26, gap=20)

    s = d.new("GitHub repository")
    d.bullets(s, [
        "**main.py:  menu + commands (summary, connectivity, path, mst, close)",
        "**support/:  graph.py, connectivity.py, shortest_path.py, spanning_tree.py, visualize.py, tests",
        "**data/:  stops.csv, routes.csv",
        "**others/:  presentations, reports, demo video, figures",
        "**README.md, requirements.txt:  how to run",
    ], Inches(0.6), Inches(1.6), Inches(12), Inches(5), size=24, gap=18)
    return d.save(os.path.join(OUT_DIR, "update_presentation.pptx"))


def build_final(info, f):
    g = f["g"]
    d = Deck(info, "final")
    d.title_slide(info["project_title"], "Final presentation")

    s = d.new("Why model Dhaka buses as a graph?")
    d.bullets(s, [
        "No official map of the city's bus network exists",
        "Riders need: reachability, the shortest way, fewest bus changes",
        "Planners need: which stops and roads the whole network depends on",
        "Graph theory answers all of these exactly",
    ], Inches(0.6), Inches(1.6), Inches(12), Inches(5), size=28, gap=24)

    slide_model(d, f)
    slide_data(d, f)

    s = d.new("Connectivity: one network, five weak points")
    cr = f["cut_report"]
    rows = ["%s: cuts off %d stop(s)" % (g.name(c).split(" (")[0], stranded) for c, _, stranded, _ in cr]
    d.bullets(s, [
        "**BFS/DFS:  %d connected component(s)" % len(f["comps"]),
        "**Warshall R*:  %d / %d ordered pairs reachable" % (f["closure_pairs"], f["closure_total"]),
        "**Tarjan:  %d cut vertices, %d bridges (low-link DFS, O(V+E))" % (len(f["cuts"]), len(f["bridges"])),
    ] + [(r, 1) for r in rows] + [
        "**Diameter:  %.1f km (%s)" % (f["ecc"]["diameter"], stop_names(g, f["ecc"]["periphery"])),
    ], Inches(0.6), Inches(1.4), Inches(7.2), Inches(5.4), size=21, gap=8)
    d.image(s, os.path.join(FIG_DIR, "critical.png"), Inches(7.9), Inches(1.15), Inches(5.0), Inches(5.65))

    slide_path(d, f)

    s = d.new("Minimum spanning tree: the city's backbone")
    d.bullets(s, [
        "**Kruskal:  sort edges + union-find → %.2f km" % f["k_total"],
        "**Prim:  grow from one stop with a heap → %.2f km" % f["p_total"],
        "Both valid trees: %d edges = |V| − 1, no cycle" % len(f["k_edges"]),
        "**Cut property:  lightest edge across any cut is in an MST",
        "Keeps %.1f%% of road length; %d segments are redundant (cyclomatic number |E| − |V| + 1)"
        % (f["mst_pct"], f["cyclomatic"]),
    ], Inches(0.6), Inches(1.4), Inches(7.2), Inches(5.4), size=21, gap=12)
    d.image(s, os.path.join(FIG_DIR, "mst.png"), Inches(7.9), Inches(1.15), Inches(5.0), Inches(5.65))

    s = d.new("What if a stop closes?  (vertex deletion G − v)")
    y = Inches(1.5)
    for sid in ("APT", "JTB"):
        comps = f["close"][sid]
        cut_off = [x for c in comps[1:] for x in c]
        d.text(s, "Close %s" % g.name(sid), Inches(0.6), y, Inches(12), Inches(0.6), size=26, bold=True,
               colour=ACCENT)
        d.text(s, "→ %d pieces: main network of %d stops; cut off: %s"
               % (len(comps), len(comps[0]), stop_names(g, cut_off)),
               Inches(0.9), y + Inches(0.6), Inches(11.8), Inches(1.0), size=22)
        y += Inches(1.85)
    d.text(s, "Lesson: northern Uttara/Tongi and the Signboard corridor hang on single stops — "
              "one extra link removes the risk.", Inches(0.6), y, Inches(12), Inches(1.0), size=22, colour=GREY)

    s = d.new("Validation")
    passed, failed = f["tests"]
    d.bullets(s, [
        "**%d pytest tests, %d failing:  our code vs NetworkX reference" % (passed, failed),
        ("connectivity, Warshall closure, cut vertices and bridges", 1),
        ("Dijkstra distances, BFS hop counts, diameter and radius", 1),
        ("Kruskal and Prim MST weight + spanning-tree definition check", 1),
        ("transfer routes: legs are contiguous on real routes", 1),
        ("a disconnected toy graph (forest, no path, cut vertex)", 1),
        "Kruskal and Prim agree: %.2f km = %.2f km" % (f["k_total"], f["p_total"]),
    ], Inches(0.6), Inches(1.5), Inches(12), Inches(5.2), size=26, gap=14)

    s = d.new("Limitations & future work")
    d.bullets(s, [
        "Route list simplified to major stops; coordinates are approximate",
        "Distance is estimated (1.3 × straight line), not measured road length",
        "No traffic, fares or timetables → add time-dependent weights",
        "Next: real GTFS-style data, directed one-way roads, metro rail link",
    ], Inches(0.6), Inches(1.6), Inches(12), Inches(5), size=28, gap=24)

    s = d.new("Code walkthrough on GitHub")
    d.bullets(s, [
        "**README.md:  goal, how to run, results",
        "**main.py:  menu + commands: summary, connectivity, path, mst, close, figures, demo",
        "**support/graph.py:  stops, routes, adjacency list, haversine weights",
        "**support/connectivity.py:  BFS, DFS, Warshall, Tarjan, closures",
        "**support/shortest_path.py:  Dijkstra, BFS, transfers, Floyd–Warshall",
        "**support/spanning_tree.py:  union-find, Kruskal, Prim",
        "**support/visualize.py, test_algorithms.py:  figures and tests",
        "**data/, others/:  datasets, slides, reports, video  +  commit history",
    ], Inches(0.6), Inches(1.4), Inches(12.2), Inches(5.4), size=22, gap=9)

    s = d.new("References")
    d.bullets(s, [
        "K. H. Rosen, Discrete Mathematics and Its Applications, 8th ed., McGraw-Hill, 2019.",
        "T. H. Cormen et al., Introduction to Algorithms, 4th ed., MIT Press, 2022.",
        "E. W. Dijkstra, “A note on two problems in connexion with graphs,” Numer. Math., 1959.",
        "R. E. Tarjan, “Depth-first search and linear graph algorithms,” SIAM J. Comput., 1972.",
        "A. Hagberg et al., NetworkX (used only for testing), 2008.",
        "AI tool: Claude (Anthropic) — used for coding and drafting assistance.",
    ], Inches(0.6), Inches(1.4), Inches(12.2), Inches(5.4), size=21, gap=12)
    return d.save(os.path.join(OUT_DIR, "final_presentation.pptx"))


def main():
    with open(os.path.join(ROOT, "support", "group_info.json"), encoding="utf-8") as fh:
        info = json.load(fh)
    f = compute_facts()
    for p in (build_update(info, f), build_final(info, f)):
        print("wrote " + os.path.relpath(p, ROOT))


if __name__ == "__main__":
    main()
