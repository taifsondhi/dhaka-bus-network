"""Dhaka Bus Network as a Graph - CSE 173 (Discrete Mathematics) semester project.

Models Dhaka's bus routes as an undirected weighted graph and computes
  * connectivity (components, Warshall reachability, cut vertices, bridges)
  * shortest paths (by distance, by number of stops, by number of transfers)
  * a minimum spanning tree (Kruskal and Prim)

Usage
  python main.py                       interactive menu
  python main.py summary               graph statistics
  python main.py connectivity          components, cut vertices, bridges
  python main.py path <from> <to>      shortest routes between two stops
  python main.py mst                   minimum spanning tree
  python main.py close <stop>          what if a stop is closed?
  python main.py figures               save all figures to others/figures
  python main.py demo                  run everything once (used for the video)
"""

import argparse
import os
import sys

from support.connectivity import (articulation_points_and_bridges, connected_components,
                                  cut_vertex_report, is_connected, removal_impact, warshall_closure)
from support.graph import load_graph
from support.shortest_path import (bfs_fewest_stops, eccentricity_stats, fewest_transfers,
                                   path_length_km, shortest_path)
from support.spanning_tree import is_spanning_tree, kruskal, prim

HERE = os.path.dirname(os.path.abspath(__file__))
FIG_DIR = os.path.join(HERE, "others", "figures")


def hr(title=""):
    print("\n" + "=" * 70)
    if title:
        print(" " + title)
        print("=" * 70)


def names(g, path):
    return " -> ".join(g.name(s) for s in path)


# --------------------------------------------------------------------- views
def cmd_summary(g):
    hr("GRAPH SUMMARY")
    n, m = g.order(), g.size()
    seq = g.degree_sequence()
    print("Stops (vertices)      |V| = %d" % n)
    print("Road segments (edges) |E| = %d" % m)
    print("Bus routes                = %d" % len(g.routes))
    print("Total network length      = %.1f km" % g.total_length_km())
    print("Density 2|E|/(|V|(|V|-1)) = %.3f" % (2.0 * m / (n * (n - 1))))
    print("Handshake lemma: sum of degrees = %d = 2|E| = %d  -> %s"
          % (sum(seq), 2 * m, "OK" if sum(seq) == 2 * m else "FAIL"))
    odd = [v for v in g.vertices if g.degree(v) % 2]
    print("Odd-degree stops: %d (an even number, as the handshake lemma predicts)" % len(odd))
    print("Euler circuit possible? %s (needs every degree even)" % ("yes" if not odd else "no"))
    print("Degree sequence: %s" % seq)
    hubs = sorted(g.vertices, key=lambda v: (-g.degree(v), v))[:5]
    print("Top hubs: " + ", ".join("%s (deg %d)" % (g.name(h), g.degree(h)) for h in hubs))
    leaves = [v for v in g.vertices if g.degree(v) == 1]
    print("Terminals (degree 1): " + ", ".join(g.name(v) for v in leaves))


def cmd_connectivity(g):
    hr("CONNECTIVITY")
    comps = connected_components(g)
    print("Connected? %s   (number of components = %d)" % (is_connected(g), len(comps)))
    order, closure = warshall_closure(g)
    reachable_pairs = sum(sum(r) for r in closure)
    n = len(order)
    print("Warshall transitive closure: %d of %d ordered pairs reachable"
          % (reachable_pairs, n * n))
    cuts, bridges = articulation_points_and_bridges(g)
    print("\nCut vertices (closing one splits the network): %d" % len(cuts))
    for c, ncomp, stranded, rest in cut_vertex_report(g):
        cut_off = ", ".join(g.name(x) for comp in rest for x in comp)
        print("  - %-24s -> %d pieces, %2d stop(s) cut off: %s" % (g.name(c), ncomp, stranded, cut_off))
    print("\nBridges (closing one road segment splits the network): %d" % len(bridges))
    for u, v in bridges:
        print("  - %s -- %s" % (g.name(u), g.name(v)))
    stats = eccentricity_stats(g)
    print("\nRadius   = %.2f km  (centre: %s)" % (stats["radius"], ", ".join(g.name(c) for c in stats["centre"])))
    print("Diameter = %.2f km  (periphery: %s)" % (stats["diameter"], ", ".join(g.name(c) for c in stats["periphery"])))


def cmd_path(g, a, b, save_fig=False):
    sa, sb = g.find_stop(a), g.find_stop(b)
    for raw, sid in ((a, sa), (b, sb)):
        if sid is None:
            print("Unknown or ambiguous stop: %r. Try one of: %s" % (raw, ", ".join(sorted(g.stops))))
            return
    hr("SHORTEST ROUTES: %s  ->  %s" % (g.name(sa), g.name(sb)))
    path, km = shortest_path(g, sa, sb)
    if not path:
        print("No path: the two stops are in different components.")
        return
    print("[1] Shortest distance (Dijkstra): %.2f km, %d stops" % (km, len(path) - 1))
    print("    " + names(g, path))
    hops_path, hops = bfs_fewest_stops(g, sa, sb)
    print("[2] Fewest stops (BFS): %d stops, %.2f km" % (hops, path_length_km(g, hops_path)))
    print("    " + names(g, hops_path))
    legs, transfers = fewest_transfers(g, sa, sb)
    print("[3] Fewest bus changes: %d transfer(s)" % transfers)
    for rid, stops in legs:
        print("    Take %s (%s): %s -> %s  [%d stops]"
              % (rid, g.routes[rid].name, g.name(stops[0]), g.name(stops[-1]), len(stops) - 1))
    if save_fig:
        from support.visualize import plot_path
        out = plot_path(g, path, os.path.join(FIG_DIR, "path_%s_%s.png" % (sa, sb)),
                        "Shortest path %s -> %s (%.1f km)" % (g.name(sa), g.name(sb), km))
        print("Figure saved: %s" % os.path.relpath(out, HERE))


def cmd_mst(g, save_fig=False):
    hr("MINIMUM SPANNING TREE")
    k_edges, k_total = kruskal(g)
    p_edges, p_total = prim(g)
    print("Kruskal: %d edges, %.2f km   valid spanning tree: %s"
          % (len(k_edges), k_total, is_spanning_tree(g, k_edges)))
    print("Prim   : %d edges, %.2f km   valid spanning tree: %s"
          % (len(p_edges), p_total, is_spanning_tree(g, p_edges)))
    full = g.total_length_km()
    print("Whole network: %.2f km -> MST keeps %.1f%% of road length (%d of %d segments)"
          % (full, 100.0 * k_total / full, len(k_edges), g.size()))
    print("Redundant segments (cycle edges) not in MST: %d = |E| - |V| + 1 (cyclomatic number)"
          % (g.size() - len(k_edges)))
    longest = sorted(k_edges, key=lambda e: -e[2])[:3]
    print("Longest MST links: " + "; ".join("%s-%s %.2f km" % (g.name(u), g.name(v), w) for u, v, w in longest))
    if save_fig:
        from support.visualize import plot_mst
        out = plot_mst(g, k_edges, os.path.join(FIG_DIR, "mst.png"))
        print("Figure saved: %s" % os.path.relpath(out, HERE))


def cmd_close(g, stop):
    sid = g.find_stop(stop)
    if sid is None:
        print("Unknown or ambiguous stop: %r" % stop)
        return
    hr("WHAT IF %s IS CLOSED?" % g.name(sid).upper())
    comps = removal_impact(g, sid)
    if len(comps) == 1:
        print("Network stays connected (%d stops). %s is not a cut vertex." % (len(comps[0]), g.name(sid)))
    else:
        print("Network splits into %d components:" % len(comps))
        print("  [%d stops] main network" % len(comps[0]))
        for c in comps[1:]:
            print("  [%d stops] cut off: %s" % (len(c), ", ".join(g.name(x) for x in c)))


def cmd_figures(g):
    from support.visualize import plot_critical, plot_degree_histogram, plot_mst, plot_network, plot_path
    hr("SAVING FIGURES")
    outs = [plot_network(g, os.path.join(FIG_DIR, "network.png"))]
    k_edges, _ = kruskal(g)
    outs.append(plot_mst(g, k_edges, os.path.join(FIG_DIR, "mst.png")))
    path, km = shortest_path(g, "MR10", "BSD")
    outs.append(plot_path(g, path, os.path.join(FIG_DIR, "path_MR10_BSD.png"),
                          "Shortest path Mirpur 10 -> Bashundhara (NSU) (%.1f km)" % km))
    cuts, bridges = articulation_points_and_bridges(g)
    outs.append(plot_critical(g, cuts, bridges, os.path.join(FIG_DIR, "critical.png")))
    outs.append(plot_degree_histogram(g, os.path.join(FIG_DIR, "degree_hist.png")))
    for o in outs:
        print("  " + os.path.relpath(o, HERE))


def cmd_demo(g):
    cmd_summary(g)
    cmd_connectivity(g)
    cmd_path(g, "Mirpur 10", "Bashundhara")
    cmd_mst(g)
    cmd_close(g, "Jatrabari")


def interactive(g):
    menu = """
Dhaka Bus Network - CSE 173 Group 10
  1) Graph summary            5) What if a stop is closed?
  2) Connectivity analysis    6) List all stops
  3) Shortest route A -> B    7) Save figures
  4) Minimum spanning tree    0) Exit"""
    while True:
        print(menu)
        try:
            choice = input("Choose: ").strip()
        except EOFError:
            return
        if choice == "1":
            cmd_summary(g)
        elif choice == "2":
            cmd_connectivity(g)
        elif choice == "3":
            cmd_path(g, input("From stop: "), input("To stop: "), save_fig=True)
        elif choice == "4":
            cmd_mst(g, save_fig=True)
        elif choice == "5":
            cmd_close(g, input("Stop to close: "))
        elif choice == "6":
            for sid in sorted(g.stops, key=lambda s: g.name(s)):
                print("  %-5s %s (degree %d)" % (sid, g.name(sid), g.degree(sid)))
        elif choice == "7":
            cmd_figures(g)
        elif choice == "0":
            return
        else:
            print("Please enter a number from the menu.")


def main(argv=None):
    p = argparse.ArgumentParser(description="Dhaka bus network graph analysis (CSE 173, Group 10)")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("summary")
    sub.add_parser("connectivity")
    pp = sub.add_parser("path")
    pp.add_argument("source")
    pp.add_argument("target")
    pp.add_argument("--plot", action="store_true", help="save a figure of the path")
    pm = sub.add_parser("mst")
    pm.add_argument("--plot", action="store_true")
    pc = sub.add_parser("close")
    pc.add_argument("stop")
    sub.add_parser("figures")
    sub.add_parser("demo")
    args = p.parse_args(argv)

    g = load_graph()
    if args.cmd is None:
        interactive(g)
    elif args.cmd == "summary":
        cmd_summary(g)
    elif args.cmd == "connectivity":
        cmd_connectivity(g)
    elif args.cmd == "path":
        cmd_path(g, args.source, args.target, save_fig=args.plot)
    elif args.cmd == "mst":
        cmd_mst(g, save_fig=args.plot)
    elif args.cmd == "close":
        cmd_close(g, args.stop)
    elif args.cmd == "figures":
        cmd_figures(g)
    elif args.cmd == "demo":
        cmd_demo(g)
    return 0


if __name__ == "__main__":
    sys.exit(main())
