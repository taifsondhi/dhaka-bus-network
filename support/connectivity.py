"""Connectivity analysis.

* BFS / DFS traversal and connected components
* Reachability as the transitive closure of the adjacency relation (Warshall)
* Cut vertices (articulation points) and bridges (Tarjan, low-link values)
* Robustness: what happens when a stop or road segment is closed
"""

from collections import deque


def bfs_order(g, source):
    """Vertices in breadth-first order from source."""
    seen = {source}
    order = []
    q = deque([source])
    while q:
        u = q.popleft()
        order.append(u)
        for v in sorted(g.adj[u]):
            if v not in seen:
                seen.add(v)
                q.append(v)
    return order


def dfs_order(g, source):
    """Vertices in depth-first (pre-)order from source, iterative."""
    seen = set()
    order = []
    stack = [source]
    while stack:
        u = stack.pop()
        if u in seen:
            continue
        seen.add(u)
        order.append(u)
        for v in sorted(g.adj[u], reverse=True):
            if v not in seen:
                stack.append(v)
    return order


def connected_components(g):
    """List of components (each a sorted list of vertices), largest first."""
    seen = set()
    comps = []
    for s in g.vertices:
        if s in seen:
            continue
        comp = bfs_order(g, s)
        seen.update(comp)
        comps.append(sorted(comp))
    comps.sort(key=lambda c: (-len(c), c))
    return comps


def is_connected(g):
    if g.order() == 0:
        return True
    return len(bfs_order(g, g.vertices[0])) == g.order()


def warshall_closure(g):
    """Transitive closure R* of the adjacency relation R using Warshall's algorithm.

    R*[i][j] = 1 iff there is a path of length >= 1 from i to j.
    Returns (vertex order, closure matrix). O(n^3), fine for n ~ 60.
    """
    order, m = g.adjacency_matrix()
    n = len(order)
    w = [row[:] for row in m]
    for k in range(n):
        wk = w[k]
        for i in range(n):
            if w[i][k]:
                wi = w[i]
                for j in range(n):
                    if wk[j]:
                        wi[j] = 1
    return order, w


def articulation_points_and_bridges(g):
    """Tarjan's DFS low-link algorithm.

    A vertex u is a cut vertex if removing it increases the number of
    components; an edge is a bridge if removing it does the same.

      disc[u] : DFS discovery time
      low[u]  : smallest discovery time reachable from u's subtree using
                at most one back edge
      * root is a cut vertex  <=> it has >= 2 DFS children
      * non-root u is a cut vertex <=> some child c has low[c] >= disc[u]
      * tree edge (u, c) is a bridge <=> low[c] > disc[u]
    """
    disc, low, parent = {}, {}, {}
    cut, bridges = set(), set()
    timer = [0]

    for root in g.vertices:
        if root in disc:
            continue
        parent[root] = None
        disc[root] = low[root] = timer[0]
        timer[0] += 1
        children_of_root = 0
        # iterative DFS: stack of (vertex, iterator over neighbours)
        stack = [(root, iter(sorted(g.adj[root])))]
        while stack:
            u, it = stack[-1]
            advanced = False
            for v in it:
                if v not in disc:
                    parent[v] = u
                    disc[v] = low[v] = timer[0]
                    timer[0] += 1
                    if u == root:
                        children_of_root += 1
                    stack.append((v, iter(sorted(g.adj[v]))))
                    advanced = True
                    break
                elif v != parent[u]:
                    low[u] = min(low[u], disc[v])
            if advanced:
                continue
            stack.pop()
            p = parent[u]
            if p is not None:
                low[p] = min(low[p], low[u])
                if low[u] > disc[p]:
                    bridges.add(tuple(sorted((p, u))))
                if parent[p] is not None and low[u] >= disc[p]:
                    cut.add(p)
        if children_of_root >= 2:
            cut.add(root)
    return sorted(cut), sorted(bridges)


def removal_impact(g, stop_id):
    """Components that remain after closing one stop (vertex deletion G - v)."""
    h = g.copy_without(removed_stops=[stop_id])
    return connected_components(h)


def cut_vertex_report(g):
    """For each cut vertex: how many stops get cut off from the main network."""
    cuts, _ = articulation_points_and_bridges(g)
    report = []
    for c in cuts:
        comps = removal_impact(g, c)
        stranded = sum(len(x) for x in comps[1:])
        report.append((c, len(comps), stranded, comps[1:]))
    report.sort(key=lambda r: (-r[2], r[0]))
    return report
