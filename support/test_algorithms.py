"""Cross-check our from-scratch algorithms against NetworkX.

Run:  python -m pytest support/
"""

import os
import sys

import networkx as nx
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from support.connectivity import (articulation_points_and_bridges, connected_components,  # noqa: E402
                                  is_connected, warshall_closure)
from support.graph import BusGraph, Stop, load_graph  # noqa: E402
from support.shortest_path import (bfs_fewest_stops, eccentricity_stats, fewest_transfers,  # noqa: E402
                                   shortest_path)
from support.spanning_tree import is_spanning_tree, kruskal, prim  # noqa: E402


@pytest.fixture(scope="module")
def g():
    return load_graph()


@pytest.fixture(scope="module")
def nxg(g):
    h = nx.Graph()
    h.add_nodes_from(g.vertices)
    for u, v, w in g.edges():
        h.add_edge(u, v, weight=w)
    return h


def test_handshake_lemma(g):
    assert sum(g.degree_sequence()) == 2 * g.size()


def test_connected(g, nxg):
    assert is_connected(g) == nx.is_connected(nxg)
    assert len(connected_components(g)) == nx.number_connected_components(nxg)


def test_warshall_matches_components(g):
    order, w = warshall_closure(g)
    comp_of = {}
    for i, comp in enumerate(connected_components(g)):
        for v in comp:
            comp_of[v] = i
    for i, u in enumerate(order):
        for j, v in enumerate(order):
            if u != v:
                assert w[i][j] == (1 if comp_of[u] == comp_of[v] else 0)


def test_cut_vertices_and_bridges(g, nxg):
    cuts, bridges = articulation_points_and_bridges(g)
    assert set(cuts) == set(nx.articulation_points(nxg))
    assert set(bridges) == set(tuple(sorted(e)) for e in nx.bridges(nxg))


def test_dijkstra_all_pairs_sample(g, nxg):
    verts = g.vertices
    for s in verts[::7]:
        expected = nx.single_source_dijkstra_path_length(nxg, s)
        for t in verts[::5]:
            _, km = shortest_path(g, s, t)
            assert km == pytest.approx(expected[t], abs=1e-6)


def test_bfs_hops(g, nxg):
    for s, t in [("MR10", "BSD"), ("GBT", "SGB"), ("TNG", "SDG"), ("MPR", "BNS")]:
        _, hops = bfs_fewest_stops(g, s, t)
        assert hops == nx.shortest_path_length(nxg, s, t)


def test_mst_weight(g, nxg):
    expected = sum(d["weight"] for _, _, d in nx.minimum_spanning_edges(nxg, data=True))
    k_edges, k_total = kruskal(g)
    p_edges, p_total = prim(g)
    assert k_total == pytest.approx(expected, abs=1e-6)
    assert p_total == pytest.approx(expected, abs=1e-6)
    assert is_spanning_tree(g, k_edges)
    assert is_spanning_tree(g, p_edges)


def test_diameter(g, nxg):
    stats = eccentricity_stats(g)
    ecc = nx.eccentricity(nxg, weight="weight")
    assert stats["diameter"] == pytest.approx(max(ecc.values()), abs=1e-3)
    assert stats["radius"] == pytest.approx(min(ecc.values()), abs=1e-3)


def test_transfers_direct_route(g):
    legs, transfers = fewest_transfers(g, "ABD", "SDG")  # both on R01
    assert transfers == 0
    assert legs[0][1][0] == "ABD" and legs[-1][1][-1] == "SDG"


def test_transfers_legs_are_contiguous(g):
    legs, transfers = fewest_transfers(g, "PLB", "SGB")
    assert transfers == len(legs) - 1
    for (_, a), (_, b) in zip(legs, legs[1:]):
        assert a[-1] == b[0]  # change bus at the same stop
    for rid, stops in legs:
        route = g.routes[rid].stops
        for x, y in zip(stops, stops[1:]):
            assert abs(route.index(x) - route.index(y)) == 1


def test_disconnected_toy_graph():
    t = BusGraph()
    for sid, lat in [("A", 0), ("B", 0.01), ("C", 0.02), ("D", 1.0)]:
        t.add_stop(Stop(sid, sid, lat, 0))
    t.add_edge("A", "B", 1.0)
    t.add_edge("B", "C", 2.0)
    assert not is_connected(t)
    assert connected_components(t) == [["A", "B", "C"], ["D"]]
    cuts, bridges = articulation_points_and_bridges(t)
    assert cuts == ["B"]
    assert bridges == [("A", "B"), ("B", "C")]
    path, km = shortest_path(t, "A", "D")
    assert path == [] and km == float("inf")
    edges, total = kruskal(t)
    assert len(edges) == 2 and total == 3.0  # spanning forest
