"""Matplotlib drawings of the network, a shortest path, and the MST.

Stops are placed at their real (lon, lat) so the picture looks like a map.
"""

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROUTE_COLOURS = [
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b",
    "#e377c2", "#7f7f7f", "#bcbd22", "#17becf", "#393b79", "#637939",
    "#8c6d31", "#843c39", "#7b4173", "#3182bd", "#e6550d", "#31a354",
]

LABEL_STOPS = {
    "ABD", "APT", "KUR", "BSD", "BAD", "RMP", "MTJ", "GLS", "SDG", "JTB", "SGB",
    "FMG", "SHB", "MHK", "MR10", "MR1", "GBT", "MPR", "AZP", "TNG",
    "PLB", "MR14", "BNS", "KMP", "AGR", "MGB",
}


def _base(ax, g, edge_colour="#cfcfcf", lw=1.2):
    for u, v, _ in g.edges():
        a, b = g.stops[u], g.stops[v]
        ax.plot([a.lon, b.lon], [a.lat, b.lat], color=edge_colour, lw=lw, zorder=1)
    xs = [s.lon for s in g.stops.values()]
    ys = [s.lat for s in g.stops.values()]
    ax.scatter(xs, ys, s=14, color="#444444", zorder=3)
    ax.set_aspect(1 / 0.915)  # cos(23.8 deg) keeps the map roughly to scale
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ax.spines.values():
        side.set_visible(False)


def _labels(ax, g, ids, fontsize=6.5):
    for sid in ids:
        s = g.stops[sid]
        ax.annotate(s.name.split(" (")[0], (s.lon, s.lat), xytext=(3, 2),
                    textcoords="offset points", fontsize=fontsize, zorder=5)


def _save(fig, out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_network(g, out_path, title="Dhaka bus network (stops = vertices, segments = edges)"):
    fig, ax = plt.subplots(figsize=(7, 8))
    for i, rid in enumerate(sorted(g.routes)):
        r = g.routes[rid]
        xs = [g.stops[s].lon for s in r.stops]
        ys = [g.stops[s].lat for s in r.stops]
        off = (i % 5 - 2) * 0.00025  # tiny offset so overlapping routes are visible
        ax.plot([x + off for x in xs], [y + off for y in ys], color=ROUTE_COLOURS[i % len(ROUTE_COLOURS)],
                lw=1.6, alpha=0.85, zorder=2, label=rid)
    xs = [s.lon for s in g.stops.values()]
    ys = [s.lat for s in g.stops.values()]
    ax.scatter(xs, ys, s=16, color="black", zorder=3)
    _labels(ax, g, [s for s in LABEL_STOPS if s in g.stops])
    ax.set_aspect(1 / 0.915)
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ax.spines.values():
        side.set_visible(False)
    ax.legend(loc="lower left", fontsize=6, ncol=3, frameon=False, title="Routes", title_fontsize=7)
    ax.set_title(title, fontsize=10)
    return _save(fig, out_path)


def plot_path(g, path, out_path, title=None):
    fig, ax = plt.subplots(figsize=(7, 8))
    _base(ax, g)
    xs = [g.stops[s].lon for s in path]
    ys = [g.stops[s].lat for s in path]
    ax.plot(xs, ys, color="#d62728", lw=3, zorder=4)
    ax.scatter(xs, ys, s=28, color="#d62728", zorder=5)
    ax.scatter([xs[0]], [ys[0]], s=90, marker="o", color="#2ca02c", zorder=6, label="start")
    ax.scatter([xs[-1]], [ys[-1]], s=110, marker="*", color="#1f1f1f", zorder=6, label="destination")
    _labels(ax, g, path, fontsize=7)
    ax.legend(loc="lower left", fontsize=7, frameon=False)
    ax.set_title(title or "Shortest path", fontsize=10)
    return _save(fig, out_path)


def plot_mst(g, tree_edges, out_path, title=None):
    fig, ax = plt.subplots(figsize=(7, 8))
    _base(ax, g, edge_colour="#e3e3e3", lw=1.0)
    for u, v, _ in tree_edges:
        a, b = g.stops[u], g.stops[v]
        ax.plot([a.lon, b.lon], [a.lat, b.lat], color="#2ca02c", lw=2.4, zorder=4)
    _labels(ax, g, [s for s in LABEL_STOPS if s in g.stops])
    total = sum(w for _, _, w in tree_edges)
    ax.set_title(title or "Minimum spanning tree: %d edges, %.1f km" % (len(tree_edges), total), fontsize=10)
    return _save(fig, out_path)


def plot_critical(g, cut_vertices, bridges, out_path, title="Critical stops (cut vertices) and bridges"):
    fig, ax = plt.subplots(figsize=(7, 8))
    _base(ax, g)
    for u, v in bridges:
        a, b = g.stops[u], g.stops[v]
        ax.plot([a.lon, b.lon], [a.lat, b.lat], color="#ff7f0e", lw=3, zorder=4)
    xs = [g.stops[s].lon for s in cut_vertices]
    ys = [g.stops[s].lat for s in cut_vertices]
    ax.scatter(xs, ys, s=80, color="#d62728", zorder=5, label="cut vertex")
    ax.plot([], [], color="#ff7f0e", lw=3, label="bridge")
    _labels(ax, g, cut_vertices, fontsize=7)
    ax.legend(loc="lower left", fontsize=7, frameon=False)
    ax.set_title(title, fontsize=10)
    return _save(fig, out_path)


def plot_degree_histogram(g, out_path):
    seq = g.degree_sequence()
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    ks = list(range(1, max(seq) + 1))
    counts = [seq.count(k) for k in ks]
    ax.bar(ks, counts, color="#1f77b4")
    ax.set_xlabel("degree (number of directly connected stops)")
    ax.set_ylabel("number of stops")
    ax.set_xticks(ks)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_title("Degree distribution", fontsize=10)
    return _save(fig, out_path)
