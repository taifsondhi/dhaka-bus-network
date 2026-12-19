"""Minimum spanning tree (MST) algorithms.

A spanning tree of a connected graph with n vertices has exactly n - 1 edges
and no cycle. The MST is the spanning tree of minimum total weight; here it is
the shortest set of road segments that still keeps every stop reachable, i.e.
the cheapest "backbone" the city must keep open.

Both algorithms rely on the cut property: for any partition (S, V - S), the
lightest edge crossing the cut belongs to some MST.
"""

import heapq


class DisjointSet(object):
    """Union-find with path compression and union by rank."""

    def __init__(self, items):
        self.parent = {x: x for x in items}
        self.rank = {x: 0 for x in items}

    def find(self, x):
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:  # path compression
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        return True


def kruskal(g):
    """Kruskal: scan edges by increasing weight, keep an edge iff it joins two
    different trees (does not create a cycle). Returns (edges, total_km).

    On a disconnected graph this returns a minimum spanning forest.
    """
    ds = DisjointSet(g.vertices)
    tree = []
    for u, v, w in sorted(g.edges(), key=lambda e: (e[2], e[0], e[1])):
        if ds.union(u, v):
            tree.append((u, v, w))
            if len(tree) == g.order() - 1:
                break
    return tree, round(sum(w for _, _, w in tree), 3)


def prim(g, root=None):
    """Prim: grow one tree from root, always adding the lightest edge that
    leaves the tree. Returns (edges, total_km) for root's component."""
    if g.order() == 0:
        return [], 0.0
    if root is None:
        root = g.vertices[0]
    in_tree = {root}
    tree = []
    heap = [(w, root, v) for v, w in g.adj[root].items()]
    heapq.heapify(heap)
    while heap:
        w, u, v = heapq.heappop(heap)
        if v in in_tree:
            continue
        in_tree.add(v)
        tree.append((min(u, v), max(u, v), w))
        for x, wx in g.adj[v].items():
            if x not in in_tree:
                heapq.heappush(heap, (wx, v, x))
    return tree, round(sum(w for _, _, w in tree), 3)


def is_spanning_tree(g, tree_edges):
    """Check the definition: n - 1 edges, acyclic, touches every vertex."""
    if len(tree_edges) != g.order() - 1:
        return False
    ds = DisjointSet(g.vertices)
    for u, v, _ in tree_edges:
        if not ds.union(u, v):
            return False  # cycle
    roots = {ds.find(v) for v in g.vertices}
    return len(roots) == 1
