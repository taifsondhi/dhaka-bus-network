"""Shared helper for the document builders (report, slides, video).

The project itself is the C program. These scripts only turn its output into
documents: they compile ./busnet, run `./busnet results`, and parse the
tab-separated records it prints. No number is computed here.
"""

import os
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, "busnet")
FIG_DIR = os.path.join(ROOT, "others", "figures")


def build():
    """Compile the C program (same command as in the README)."""
    sources = ["main.c"] + sorted(os.path.join("support", f) for f in os.listdir(os.path.join(ROOT, "support"))
                                  if f.endswith(".c"))
    subprocess.check_call(["gcc", "-std=c99", "-Wall", "-Wextra", "-O2", "-o", "busnet"] + sources + ["-lm"],
                          cwd=ROOT)
    return BIN


def run(*args):
    """Run ./busnet with plain output and return what it printed."""
    return subprocess.run([BIN, "--no-color"] + list(args), cwd=ROOT, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, universal_newlines=True).stdout


class Results(object):
    def __init__(self, text):
        self.K = {}
        self.stops = {}          # id -> dict(name, lat, lon, deg)
        self.order = []          # stop ids in program order
        self.routes = []         # dicts: id, name, n, km, stops
        self.edges = []          # (u, v, w, [route ids])
        self.bridges = []        # (u, v)
        self.cuts = []           # (id, lost, [ids])   most damaging first
        self.close = {}          # id -> (pieces, [stranded ids])
        self.transfers = []      # (k, pairs, pct)
        self.paths = {}          # "dijkstra" -> (km, [ids]); "bfs" -> (hops, km, [ids])
        self.legs = []           # (route id, [ids])
        self.od = []             # (src, dst, dkm, dstops, bhops, bkm, transfers, tstops)
        self.mst = []            # (u, v, w)
        self.dtrace = []         # (step, id, dist, prev)
        self.ktrace = []         # (idx, u, v, w, accepted)
        self.times = {}          # name -> ms
        for line in text.splitlines():
            p = line.split("\t")
            t = p[0]
            if t == "K":
                self.K[p[1]] = p[2] if len(p) > 2 else ""
            elif t == "STOP":
                self.stops[p[1]] = dict(name=p[2], lat=float(p[3]), lon=float(p[4]), deg=int(p[5]))
                self.order.append(p[1])
            elif t == "ROUTE":
                self.routes.append(dict(id=p[1], name=p[2], n=int(p[3]), km=float(p[4]), stops=p[5].split(";")))
            elif t == "EDGE":
                self.edges.append((p[1], p[2], float(p[3]), p[4].split(";") if p[4] else []))
            elif t == "BRIDGE":
                self.bridges.append((p[1], p[2]))
            elif t == "CUT":
                self.cuts.append((p[1], int(p[2]), p[3].split(";") if p[3] else []))
            elif t == "CLOSE":
                self.close[p[1]] = (int(p[2]), p[3].split(";") if p[3] else [])
            elif t == "TRANSFER":
                self.transfers.append((int(p[1]), int(p[2]), float(p[3])))
            elif t == "PATH" and p[1] == "dijkstra":
                self.paths["dijkstra"] = (float(p[2]), p[3].split(";"))
            elif t == "PATH" and p[1] == "bfs":
                self.paths["bfs"] = (int(p[2]), float(p[3]), p[4].split(";"))
            elif t == "LEG":
                self.legs.append((p[1], p[2].split(";")))
            elif t == "OD":
                self.od.append((p[1], p[2], float(p[3]), int(p[4]), int(p[5]), float(p[6]), int(p[7]), int(p[8])))
            elif t == "MST":
                self.mst.append((p[2], p[3], float(p[4])))
            elif t == "DTRACE":
                self.dtrace.append((int(p[1]), p[2], float(p[3]), None if p[4] == "-" else p[4]))
            elif t == "KTRACE":
                self.ktrace.append((int(p[1]), p[2], p[3], float(p[4]), p[5] == "1"))
            elif t == "TIME":
                self.times[p[1]] = float(p[2])

    # convenience
    def i(self, key):
        return int(self.K[key])

    def f(self, key):
        return float(self.K[key])

    def ids(self, key):
        return [x for x in self.K.get(key, "").split(";") if x]

    def name(self, sid):
        return self.stops[sid]["name"]

    def short(self, sid):
        return self.name(sid).split(" (")[0]

    def hubs(self):
        return [(h.split(":")[0], int(h.split(":")[1])) for h in self.ids("hubs")]

    def route(self, rid):
        return next(r for r in self.routes if r["id"] == rid)


def load(rebuild=True):
    if rebuild or not os.path.exists(BIN):
        build()
    return Results(run("results"))


def figures(res=None):
    """Render the Graphviz pictures the C program exports, plus a degree chart."""
    os.makedirs(FIG_DIR, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="busnet_dot_")
    run("dot", tmp)
    names = {"network": "network", "path": "path_MR10_BSD", "mst": "mst", "critical": "critical"}
    for src, dst in names.items():
        subprocess.check_call(["neato", "-n2", "-Tpng", "-Gdpi=170", os.path.join(tmp, src + ".dot"),
                               "-o", os.path.join(FIG_DIR, dst + ".png")])
    # degree distribution (counts come from the C program's STOP records)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    res = res or load(rebuild=False)
    degs = [s["deg"] for s in res.stops.values()]
    ks = list(range(1, max(degs) + 1))
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    ax.bar(ks, [degs.count(k) for k in ks], color="#1f77b4")
    ax.set_xlabel("degree (number of directly connected stops)")
    ax.set_ylabel("number of stops")
    ax.set_xticks(ks)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_title("Degree distribution", fontsize=10)
    fig.savefig(os.path.join(FIG_DIR, "degree_hist.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)
    return sorted(os.listdir(FIG_DIR))


if __name__ == "__main__":
    r = load()
    print(figures(r))
    print("%s stops, %s edges, %s/%s tests" % (r.K["n"], r.K["m"], r.K["tests_passed"], r.K["tests_total"]))
