"""Build the IEEE-format update report (2 pages) and final report (8 pages).

Every number in the reports comes from the C program (`./busnet results`). This
script only writes them into support/report/build/numbers.tex as LaTeX macros
and compiles the .tex files with Tectonic.

Usage:  python support/docs/make_report.py [update|final|all]
"""

import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import results  # noqa: E402

ROOT = results.ROOT
TEX_DIR = os.path.join(ROOT, "support", "report")
BUILD = os.path.join(TEX_DIR, "build")
OUT = os.path.join(ROOT, "others")
ARROW = " $\\rightarrow$ "


def esc(s):
    return (s.replace("\\", r"\textbackslash{}").replace("&", r"\&").replace("%", r"\%")
            .replace("#", r"\#").replace("_", r"\_"))


def macro(name, value):
    return "\\newcommand{\\%s}{%s}\n" % (name, value)


def table(name, rows):
    return "\\newcommand{\\%s}{%s}\n" % (name, "\n".join(rows))


def numbers(r, info):
    K = r.K
    sh = lambda sid: esc(r.short(sid))  # noqa: E731
    names = lambda ids: ", ".join(sh(x) for x in ids)  # noqa: E731
    s = ""
    s += macro("CourseCode", esc(info["course"]))
    s += macro("CourseTitle", esc(info["course_title"]))
    s += macro("CourseSection", esc(info["section"]))
    s += macro("GroupNo", str(info["group"]))
    s += macro("ProjectTitle", esc(info["project_title"]))
    s += macro("Instructor", esc(info["instructor"]))
    s += macro("University", esc(info["university"]))
    s += macro("MemberList", "; ".join("%s (%s)" % (esc(x["name"]), esc(x["id"])) for x in info["members"]))

    plain = {"NStops": "n", "NEdges": "m", "NRoutes": "routes", "AvgRouteLen": "avg_route_len",
             "TotalKm": "total_km", "Density": "density", "DegSum": "degsum", "AvgDeg": "avgdeg",
             "MaxDeg": "maxdeg", "NOdd": "nodd", "NComponents": "ncomp", "ReachPairs": "reach",
             "AllPairs": "allpairs", "NCut": "ncut", "NBridges": "nbridges", "Radius": "radius",
             "Diameter": "diameter", "AvgKm": "avg_km", "AvgHops": "avg_hops", "DirectPct": "direct_pct",
             "OneTransferPct": "one_transfer_pct", "MaxTransfers": "max_transfers", "MSTEdges": "mst_edges",
             "MSTKm": "mst_km", "PrimKm": "prim_km", "MSTPct": "mst_pct", "MSTValid": "mst_valid",
             "Cyclomatic": "cyclomatic", "DetourFactor": "detour", "WorstStopLeft": "worst_left",
             "WorstStopLost": "worst_lost", "TopHubDeg": "top_hub_deg", "HubPairsAffected": "hub_pairs_affected",
             "HubAvgDetour": "hub_avg_detour", "HubMaxDetour": "hub_max_detour", "KruskalRejected": "kruskal_rejected",
             "AugKm": "aug_km", "AugNCut": "aug_ncut", "AugNBridges": "aug_nbridges", "AugWorstLost": "aug_worst_lost",
             "AugAvgKm": "aug_avg_km", "AugDiameter": "aug_diameter", "AugBeforeKm": "aug_before_km",
             "AugAfterKm": "aug_after_km", "TestsPassed": "tests_passed", "TestsTotal": "tests_total",
             "MRTransfers": "example_transfers"}
    for mac, key in plain.items():
        s += macro(mac, K[key])

    leaves = r.ids("leaves")
    s += macro("NLeaves", str(len(leaves)))
    s += macro("LeafNames", names(leaves))
    s += macro("HubNames", ", ".join("%s (%d)" % (sh(h), d) for h, d in r.hubs()))
    s += macro("TopHub", sh(K["top_hub"]))
    s += macro("WorstStop", sh(K["worst_stop"]))
    s += macro("CutNames", names(sorted((c[0] for c in r.cuts), key=lambda x: r.short(x))))
    s += macro("BridgeNames", "; ".join("%s--%s" % (sh(u), sh(v)) for u, v in r.bridges))
    s += macro("CentreNames", names(r.ids("centre")))
    s += macro("PeripheryNames", names(r.ids("periphery")))
    s += macro("AugCutNames", names(r.ids("aug_cuts")))

    km, dpath = r.paths["dijkstra"]
    s += macro("MRKm", "%.2f" % km)
    s += macro("MRHops", str(len(dpath) - 1))
    s += macro("MRPath", ARROW.join(sh(x) for x in dpath))
    s += macro("MRLegs", "; ".join("%s %s$\\rightarrow$%s" % (rid, sh(st[0]), sh(st[-1])) for rid, st in r.legs))

    # run times: the C program reports milliseconds; microseconds read better
    for mac, key in [("TBFS", "bfs"), ("TWarshall", "warshall"), ("TTarjan", "tarjan"), ("TDijkstra", "dijkstra"),
                     ("TFloyd", "floyd"), ("TTransfer", "transfers"), ("TKruskal", "kruskal"), ("TPrim", "prim")]:
        s += macro(mac, "%.1f" % (r.times[key] * 1000.0))

    s += table("ODRows", ["%s%s%s & %.2f & %d & %d & %.2f & %d & %d \\\\" % (sh(a), ARROW, sh(b), dkm, ds, bh, bkm, tr, ts)
                          for a, b, dkm, ds, bh, bkm, tr, ts in r.od])
    s += table("CutRows", ["%s & %d & %s \\\\" % (sh(c), lost, names(ids)) for c, lost, ids in r.cuts])
    s += table("RouteRows", ["%s & %s & %d & %.1f \\\\" % (x["id"], esc(x["name"]), x["n"], x["km"]) for x in r.routes])
    s += table("TransferRows", ["%d & %d & %.1f \\\\" % t for t in r.transfers])
    s += table("DijkstraRows", ["%d & %s & %.2f & %s \\\\" % (st, sh(v), d, sh(p) if p else "--")
                                for st, v, d, p in r.dtrace])

    # Kruskal trace: first 8 steps, then the first three rejections
    rej = [t for t in r.ktrace if not t[4]][:3]
    keep = r.ktrace[:8] + [t for t in rej if t[0] > 8]
    rows, last = [], 0
    for idx, u, v, w, ok in keep:
        if idx != last + 1:
            rows.append("\\multicolumn{4}{c}{$\\vdots$} \\\\")
        rows.append("%d & %s--%s & %.2f & %s \\\\" % (idx, sh(u), sh(v), w, "accept" if ok else "\\textbf{reject (cycle)}"))
        last = idx
    s += table("KruskalRows", rows)

    # numbers quoted in the running text
    od = {(a, b): row for row in r.od for a, b in [row[:2]]}
    g_m = od[("GBT", "MTJ")]
    p_s = od[("PLB", "SGB")]
    a_k = od[("ASG", "KMP")]
    s += macro("GabMotExtra", "%.1f" % (g_m[5] - g_m[2]))
    s += macro("GabMotSaved", str(g_m[3] - g_m[4]))
    s += macro("PalSigExtra", "%.0f" % (p_s[5] - p_s[2]))
    s += macro("AsgKmpGap", "%.1f" % max(0.1, a_k[5] - a_k[2]))
    return s


def compile_tex(name, out_pdf):
    subprocess.check_call(["tectonic", "--keep-logs", "--outdir", BUILD, os.path.join(TEX_DIR, name + ".tex")],
                          cwd=TEX_DIR)
    shutil.copyfile(os.path.join(BUILD, name + ".pdf"), out_pdf)
    info = subprocess.check_output(["pdfinfo", out_pdf]).decode()
    pages = [l.split()[-1] for l in info.splitlines() if l.startswith("Pages")][0]
    print("%s -> %s (%s pages)" % (name, os.path.relpath(out_pdf, ROOT), pages))


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    os.makedirs(BUILD, exist_ok=True)
    with open(os.path.join(ROOT, "support", "group_info.json"), encoding="utf-8") as f:
        info = json.load(f)
    r = results.load()
    if not os.path.exists(os.path.join(results.FIG_DIR, "critical.png")):
        results.figures(r)
    with open(os.path.join(BUILD, "numbers.tex"), "w", encoding="utf-8") as f:
        f.write(numbers(r, info))
    if which in ("update", "all"):
        compile_tex("update_report", os.path.join(OUT, "update_report.pdf"))
    if which in ("final", "all"):
        compile_tex("final_report", os.path.join(OUT, "final_report.pdf"))


if __name__ == "__main__":
    main()
