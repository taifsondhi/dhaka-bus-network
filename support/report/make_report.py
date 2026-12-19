"""Build the IEEE-format update report (2 pages) and final report (8 pages).

Every number and table in the reports is computed here from the project code,
written to build/numbers.tex as LaTeX macros, and then compiled with Tectonic.

Usage:  python support/report/make_report.py [update|final|all]
"""

import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from support.connectivity import (articulation_points_and_bridges, connected_components,  # noqa: E402
                                  cut_vertex_report, removal_impact, warshall_closure)
from support.graph import ROAD_DETOUR_FACTOR, load_graph  # noqa: E402
from support.shortest_path import (bfs_fewest_stops, dijkstra, eccentricity_stats,  # noqa: E402
                                   fewest_transfers, floyd_warshall, path_length_km, shortest_path)
from support.spanning_tree import is_spanning_tree, kruskal, prim  # noqa: E402

BUILD = os.path.join(HERE, "build")
OUT = os.path.join(ROOT, "others")

OD_PAIRS = [
    ("MR10", "BSD"), ("GBT", "MTJ"), ("MPR", "BNS"), ("PLB", "SGB"),
    ("TNG", "SDG"), ("AZP", "GL2"), ("ASG", "KMP"), ("MR1", "APT"),
]


def tex_escape(s):
    return (s.replace("\\", r"\textbackslash{}").replace("&", r"\&").replace("%", r"\%")
            .replace("#", r"\#").replace("_", r"\_"))


def short(g, sid):
    return tex_escape(g.name(sid).split(" (")[0])


def timed(fn, repeat=20):
    t0 = time.perf_counter()
    for _ in range(repeat):
        fn()
    return (time.perf_counter() - t0) / repeat * 1000.0


def macro(name, value):
    return "\\newcommand{\\%s}{%s}\n" % (name, value)


def build_numbers(g, info):
    n, m = g.order(), g.size()
    seq = g.degree_sequence()
    comps = connected_components(g)
    order, closure = warshall_closure(g)
    cuts, bridges = articulation_points_and_bridges(g)
    cut_rep = cut_vertex_report(g)
    stats = eccentricity_stats(g)
    k_edges, k_total = kruskal(g)
    p_edges, p_total = prim(g)
    hubs = sorted(g.vertices, key=lambda v: (-g.degree(v), v))[:6]
    leaves = [v for v in g.vertices if g.degree(v) == 1]
    odd = [v for v in g.vertices if g.degree(v) % 2]
    avg_route_len = sum(len(r.stops) for r in g.routes.values()) / float(len(g.routes))

    # Average shortest-path distance and hop count over all ordered pairs.
    _, d = floyd_warshall(g)
    pair_d = [d[i][j] for i in range(n) for j in range(n) if i != j]
    avg_km = sum(pair_d) / len(pair_d)
    hop_total, hop_pairs, transfer_hist = 0, 0, {}
    verts = g.vertices
    for s in verts:
        for t in verts:
            if s == t:
                continue
            _, h = bfs_fewest_stops(g, s, t)
            hop_total += h
            hop_pairs += 1
            _, tr = fewest_transfers(g, s, t)
            transfer_hist[tr] = transfer_hist.get(tr, 0) + 1
    avg_hops = hop_total / float(hop_pairs)
    direct_pct = 100.0 * transfer_hist.get(0, 0) / hop_pairs
    one_pct = 100.0 * transfer_hist.get(1, 0) / hop_pairs
    max_tr = max(transfer_hist)

    # Robustness: closing every stop in turn.
    worst = []
    for v in verts:
        cs = removal_impact(g, v)
        worst.append((len(cs[0]), v, len(cs)))
    worst.sort()

    # Detour caused by closing the busiest hub, averaged over affected pairs.
    hub = hubs[0]
    h2 = g.copy_without(removed_stops=[hub])
    _, d2 = floyd_warshall(h2)
    idx2 = {v: i for i, v in enumerate(h2.vertices)}
    idx = {v: i for i, v in enumerate(verts)}
    inc = []
    for s in h2.vertices:
        for t in h2.vertices:
            if s != t:
                before = d[idx[s]][idx[t]]
                after = d2[idx2[s]][idx2[t]]
                if after > before + 1e-9:
                    inc.append(100.0 * (after - before) / before)
    hub_pairs_affected = 100.0 * len(inc) / ((n - 1) * (n - 2))
    hub_avg_detour = sum(inc) / len(inc) if inc else 0.0
    hub_max_detour = max(inc) if inc else 0.0

    # Timings (milliseconds).
    t_load = timed(load_graph, 10)
    t_bfs = timed(lambda: connected_components(g))
    t_warshall = timed(lambda: warshall_closure(g), 5)
    t_tarjan = timed(lambda: articulation_points_and_bridges(g))
    t_dij = timed(lambda: dijkstra(g, "MR10"))
    t_fw = timed(lambda: floyd_warshall(g), 5)
    t_tr = timed(lambda: fewest_transfers(g, "PLB", "SGB"))
    t_kr = timed(lambda: kruskal(g))
    t_pr = timed(lambda: prim(g))

    mr_path, mr_km = shortest_path(g, "MR10", "BSD")
    mr_legs, mr_tr = fewest_transfers(g, "MR10", "BSD")

    s = ""
    s += macro("CourseCode", tex_escape(info["course"]))
    s += macro("CourseTitle", tex_escape(info["course_title"]))
    s += macro("CourseSection", tex_escape(info["section"]))
    s += macro("GroupNo", str(info["group"]))
    s += macro("ProjectTitle", tex_escape(info["project_title"]))
    s += macro("Instructor", tex_escape(info["instructor"]))
    s += macro("University", tex_escape(info["university"]))
    s += macro("MemberList", "; ".join("%s (%s)" % (tex_escape(x["name"]), tex_escape(x["id"]))
                                      for x in info["members"]))
    s += macro("NStops", str(n))
    s += macro("NEdges", str(m))
    s += macro("NRoutes", str(len(g.routes)))
    s += macro("AvgRouteLen", "%.1f" % avg_route_len)
    s += macro("TotalKm", "%.1f" % g.total_length_km())
    s += macro("Density", "%.3f" % (2.0 * m / (n * (n - 1))))
    s += macro("DegSum", str(sum(seq)))
    s += macro("AvgDeg", "%.2f" % (sum(seq) / float(n)))
    s += macro("MaxDeg", str(seq[0]))
    s += macro("NOdd", str(len(odd)))
    s += macro("NLeaves", str(len(leaves)))
    s += macro("LeafNames", ", ".join(short(g, v) for v in leaves))
    s += macro("HubNames", ", ".join("%s (%d)" % (short(g, h), g.degree(h)) for h in hubs))
    s += macro("TopHub", short(g, hubs[0]))
    s += macro("TopHubDeg", str(g.degree(hubs[0])))
    s += macro("NComponents", str(len(comps)))
    s += macro("ReachPairs", str(sum(sum(r) for r in closure)))
    s += macro("AllPairs", str(n * n))
    s += macro("NCut", str(len(cuts)))
    s += macro("NBridges", str(len(bridges)))
    s += macro("CutNames", ", ".join(short(g, c) for c in cuts))
    s += macro("BridgeNames", "; ".join("%s--%s" % (short(g, u), short(g, v)) for u, v in bridges))
    s += macro("Radius", "%.2f" % stats["radius"])
    s += macro("Diameter", "%.2f" % stats["diameter"])
    s += macro("CentreNames", ", ".join(short(g, c) for c in stats["centre"]))
    s += macro("PeripheryNames", ", ".join(short(g, c) for c in stats["periphery"]))
    s += macro("AvgKm", "%.2f" % avg_km)
    s += macro("AvgHops", "%.2f" % avg_hops)
    s += macro("DirectPct", "%.1f" % direct_pct)
    s += macro("OneTransferPct", "%.1f" % one_pct)
    s += macro("MaxTransfers", str(max_tr))
    s += macro("MSTEdges", str(len(k_edges)))
    s += macro("MSTKm", "%.2f" % k_total)
    s += macro("PrimKm", "%.2f" % p_total)
    s += macro("MSTPct", "%.1f" % (100.0 * k_total / g.total_length_km()))
    s += macro("MSTValid", "true" if is_spanning_tree(g, k_edges) and is_spanning_tree(g, p_edges) else "false")
    s += macro("Cyclomatic", str(m - n + len(comps)))
    s += macro("DetourFactor", "%.1f" % ROAD_DETOUR_FACTOR)
    s += macro("WorstStop", short(g, worst[0][1]))
    s += macro("WorstStopLeft", str(worst[0][0]))
    s += macro("WorstStopLost", str(n - 1 - worst[0][0]))
    s += macro("HubPairsAffected", "%.1f" % hub_pairs_affected)
    s += macro("HubAvgDetour", "%.1f" % hub_avg_detour)
    s += macro("HubMaxDetour", "%.1f" % hub_max_detour)
    s += macro("MRKm", "%.2f" % mr_km)
    s += macro("MRHops", str(len(mr_path) - 1))
    s += macro("MRPath", " $\\rightarrow$ ".join(short(g, x) for x in mr_path))
    s += macro("MRTransfers", str(mr_tr))
    s += macro("MRLegs", "; ".join("%s %s$\\rightarrow$%s" % (rid, short(g, st[0]), short(g, st[-1]))
                                   for rid, st in mr_legs))
    for name, val in [("TLoad", t_load), ("TBFS", t_bfs), ("TWarshall", t_warshall), ("TTarjan", t_tarjan),
                      ("TDijkstra", t_dij), ("TFloyd", t_fw), ("TTransfer", t_tr), ("TKruskal", t_kr),
                      ("TPrim", t_pr)]:
        s += macro(name, "%.2f" % val)

    # ---- tables
    rows = []
    for a, b in OD_PAIRS:
        p, km = shortest_path(g, a, b)
        hp, h = bfs_fewest_stops(g, a, b)
        legs, tr = fewest_transfers(g, a, b)
        legs_stops = sum(len(st) - 1 for _, st in legs)
        rows.append("%s $\\rightarrow$ %s & %.2f & %d & %d & %.2f & %d & %d \\\\"
                    % (short(g, a), short(g, b), km, len(p) - 1, h, path_length_km(g, hp), tr, legs_stops))
    s += "\\newcommand{\\ODRows}{%s}\n" % "\n".join(rows)

    rows = []
    for c, ncomp, stranded, rest in cut_rep:
        cut_off = ", ".join(short(g, x) for comp in rest for x in comp)
        rows.append("%s & %d & %s \\\\" % (short(g, c), stranded, cut_off))
    s += "\\newcommand{\\CutRows}{%s}\n" % "\n".join(rows)

    rows = []
    for rid in sorted(g.routes):
        r = g.routes[rid]
        km = path_length_km(g, r.stops)
        rows.append("%s & %s & %d & %.1f \\\\" % (rid, tex_escape(r.name), len(r.stops), km))
    s += "\\newcommand{\\RouteRows}{%s}\n" % "\n".join(rows)

    # Dijkstra trace from Mirpur 10: settle order with distance and predecessor.
    import heapq
    dist, prev_, settled, heap, trace = {"MR10": 0.0}, {}, set(), [(0.0, "MR10")], []
    while heap and len(trace) < 12:
        dd, u = heapq.heappop(heap)
        if u in settled:
            continue
        settled.add(u)
        trace.append((u, dd, prev_.get(u)))
        for v, w in g.adj[u].items():
            if dd + w < dist.get(v, float("inf")):
                dist[v] = dd + w
                prev_[v] = u
                heapq.heappush(heap, (dist[v], v))
    rows = ["%d & %s & %.2f & %s \\\\" % (i + 1, short(g, u), dd, short(g, p) if p else "--")
            for i, (u, dd, p) in enumerate(trace)]
    s += "\\newcommand{\\DijkstraRows}{%s}\n" % "\n".join(rows)

    # Kruskal trace: first edges examined, accepted or rejected (cycle).
    from support.spanning_tree import DisjointSet
    ds = DisjointSet(g.vertices)
    steps, rejected_total = [], 0
    for i, (u, v, w) in enumerate(sorted(g.edges(), key=lambda e: (e[2], e[0], e[1]))):
        ok = ds.union(u, v)
        rejected_total += 0 if ok else 1
        steps.append((i + 1, u, v, w, ok))
    first_rej = [st for st in steps if not st[4]][:3]
    keep = steps[:8] + [st for st in steps if st[0] > 8 and st in first_rej]
    rows, last = [], 0
    for idx, u, v, w, ok in keep:
        if idx != last + 1:
            rows.append("\\multicolumn{4}{c}{$\\vdots$} \\\\")
        rows.append("%d & %s--%s & %.2f & %s \\\\" % (idx, short(g, u), short(g, v), w,
                                                      "accept" if ok else "\\textbf{reject (cycle)}"))
        last = idx
    s += "\\newcommand{\\KruskalRows}{%s}\n" % "\n".join(rows)
    s += macro("KruskalRejected", str(rejected_total))

    # Augmentation experiment: one hypothetical Uttara (House Building) - Pallabi link.
    aug = g.copy_without()
    aug.add_edge("HBD", "PLB", g.distance("HBD", "PLB"), "NEW")
    a_cuts, a_bridges = articulation_points_and_bridges(aug)
    a_rep = cut_vertex_report(aug)
    s += macro("AugKm", "%.2f" % g.distance("HBD", "PLB"))
    s += macro("AugNCut", str(len(a_cuts)))
    s += macro("AugNBridges", str(len(a_bridges)))
    s += macro("AugCutNames", ", ".join(short(g, c) for c in a_cuts))
    s += macro("AugWorstLost", str(a_rep[0][2] if a_rep else 0))
    a_k, a_total = kruskal(aug)
    _, a_d = floyd_warshall(aug)
    a_pairs = [a_d[i][j] for i in range(n) for j in range(n) if i != j]
    s += macro("AugAvgKm", "%.2f" % (sum(a_pairs) / len(a_pairs)))
    a_stats = eccentricity_stats(aug)
    s += macro("AugDiameter", "%.2f" % a_stats["diameter"])
    p1, k1 = shortest_path(g, "HBD", "MR10")
    p2, k2 = shortest_path(aug, "HBD", "MR10")
    s += macro("AugBeforeKm", "%.2f" % k1)
    s += macro("AugAfterKm", "%.2f" % k2)

    rows = []
    for k in sorted(transfer_hist):
        rows.append("%d & %d & %.1f \\\\" % (k, transfer_hist[k], 100.0 * transfer_hist[k] / hop_pairs))
    s += "\\newcommand{\\TransferRows}{%s}\n" % "\n".join(rows)
    return s


def compile_tex(name, out_pdf):
    src = os.path.join(HERE, name + ".tex")
    subprocess.check_call(["tectonic", "--keep-logs", "--outdir", BUILD, src], cwd=HERE)
    pdf = os.path.join(BUILD, name + ".pdf")
    shutil.copyfile(pdf, out_pdf)
    info = subprocess.check_output(["pdfinfo", out_pdf]).decode()
    pages = [l.split()[-1] for l in info.splitlines() if l.startswith("Pages")][0]
    print("%s -> %s (%s pages)" % (name, os.path.relpath(out_pdf, ROOT), pages))


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    os.makedirs(BUILD, exist_ok=True)
    with open(os.path.join(ROOT, "support", "group_info.json"), encoding="utf-8") as f:
        info = json.load(f)
    g = load_graph()
    fig_dir = os.path.join(OUT, "figures")
    if not os.path.exists(os.path.join(fig_dir, "mst.png")):
        subprocess.check_call([sys.executable, os.path.join(ROOT, "main.py"), "figures"], cwd=ROOT)
    with open(os.path.join(BUILD, "numbers.tex"), "w", encoding="utf-8") as f:
        f.write(build_numbers(g, info))
    if which in ("update", "all"):
        compile_tex("update_report", os.path.join(OUT, "update_report.pdf"))
    if which in ("final", "all"):
        compile_tex("final_report", os.path.join(OUT, "final_report.pdf"))


if __name__ == "__main__":
    main()
