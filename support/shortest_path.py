"""Shortest-path algorithms on the bus graph.

* dijkstra            : minimum total distance (km), non-negative weights
* bfs_fewest_stops    : minimum number of hops (unweighted shortest path)
* fewest_transfers    : minimum number of bus changes, using a layered
                        "stop x route" state graph and 0-1 BFS
* floyd_warshall      : all-pairs distances (used for eccentricity / diameter)
"""

import heapq
from collections import deque

INF = float("inf")


def reconstruct(prev, source, target):
    if target != source and target not in prev:
        return []
    path = [target]
    while path[-1] != source:
        path.append(prev[path[-1]])
    path.reverse()
    return path


def dijkstra(g, source, target=None):
    """Single-source shortest distances.

    Invariant: when u is popped from the heap, dist[u] is final, because all
    edge weights are non-negative (any other path to u would have to leave the
    settled set through an edge of weight >= 0, so it cannot be shorter).

    Returns (dist, prev). If target is given, stops early once it is settled.
    """
    dist = {source: 0.0}
    prev = {}
    settled = set()
    heap = [(0.0, source)]
    while heap:
        d, u = heapq.heappop(heap)
        if u in settled:
            continue
        settled.add(u)
        if u == target:
            break
        for v, w in g.adj[u].items():
            nd = d + w
            if nd < dist.get(v, INF) - 1e-12:
                dist[v] = nd
                prev[v] = u
                heapq.heappush(heap, (nd, v))
    return dist, prev


def shortest_path(g, source, target):
    """(path, total_km) for the minimum-distance path, or ([], inf)."""
    dist, prev = dijkstra(g, source, target)
    if target not in dist:
        return [], INF
    return reconstruct(prev, source, target), round(dist[target], 3)


def bfs_fewest_stops(g, source, target):
    """(path, hops) for a path with the fewest edges, or ([], inf)."""
    prev = {}
    seen = {source}
    q = deque([source])
    while q:
        u = q.popleft()
        if u == target:
            break
        for v in sorted(g.adj[u]):
            if v not in seen:
                seen.add(v)
                prev[v] = u
                q.append(v)
    if target not in seen:
        return [], INF
    path = reconstruct(prev, source, target)
    return path, len(path) - 1


def path_length_km(g, path):
    return round(sum(g.adj[a][b] for a, b in zip(path, path[1:])), 3)


def fewest_transfers(g, source, target):
    """Minimise the number of bus changes, then the number of stops.

    State = (stop, route currently on). Moving along the current route costs
    (0 transfers, 1 stop); switching to another route at the same stop costs
    (1 transfer, 0 stops). Lexicographic costs are compared as tuples, so a
    Dijkstra over tuple costs gives the optimum.

    Returns (legs, transfers) where legs = [(route_id, [stops...]), ...].
    """
    routes_at = {}
    for rid, r in g.routes.items():
        for s in r.stops:
            routes_at.setdefault(s, set()).add(rid)
    if source not in routes_at or target not in routes_at:
        return [], INF

    neighbours_on_route = {}
    for rid, r in g.routes.items():
        for a, b in zip(r.stops, r.stops[1:]):
            neighbours_on_route.setdefault((a, rid), []).append(b)
            neighbours_on_route.setdefault((b, rid), []).append(a)

    start_cost = (0, 0)
    best = {}
    prev = {}
    heap = []
    for rid in sorted(routes_at[source]):
        st = (source, rid)
        best[st] = start_cost
        heapq.heappush(heap, (start_cost, st))

    goal = None
    while heap:
        cost, (stop, rid) = heapq.heappop(heap)
        if cost > best.get((stop, rid), (INF, INF)):
            continue
        if stop == target:
            goal = (stop, rid)
            break
        transfers, hops = cost
        moves = []
        for nxt in neighbours_on_route.get((stop, rid), ()):
            moves.append(((transfers, hops + 1), (nxt, rid)))
        for other in routes_at[stop]:
            if other != rid:
                moves.append(((transfers + 1, hops), (stop, other)))
        for ncost, nst in moves:
            if ncost < best.get(nst, (INF, INF)):
                best[nst] = ncost
                prev[nst] = (stop, rid)
                heapq.heappush(heap, (ncost, nst))

    if goal is None:
        return [], INF

    states = [goal]
    while states[-1] in prev:
        states.append(prev[states[-1]])
    states.reverse()

    legs = []
    for stop, rid in states:
        if legs and legs[-1][0] == rid:
            if legs[-1][1][-1] != stop:
                legs[-1][1].append(stop)
        else:
            legs.append((rid, [stop]))
    legs = [(rid, stops) for rid, stops in legs if len(stops) > 1]
    return legs, best[goal][0]


def floyd_warshall(g):
    """All-pairs shortest distances. Returns (order, dist matrix)."""
    order = g.vertices
    idx = {v: i for i, v in enumerate(order)}
    n = len(order)
    d = [[INF] * n for _ in range(n)]
    for i in range(n):
        d[i][i] = 0.0
    for u, v, w in g.edges():
        d[idx[u]][idx[v]] = d[idx[v]][idx[u]] = w
    for k in range(n):
        dk = d[k]
        for i in range(n):
            dik = d[i][k]
            if dik == INF:
                continue
            di = d[i]
            for j in range(n):
                nd = dik + dk[j]
                if nd < di[j]:
                    di[j] = nd
    return order, d


def eccentricity_stats(g):
    """Eccentricity of each stop, plus radius, diameter, centre and periphery."""
    order, d = floyd_warshall(g)
    ecc = {}
    for i, u in enumerate(order):
        ecc[u] = max(d[i])
    radius = min(ecc.values())
    diameter = max(ecc.values())
    centre = sorted(u for u, e in ecc.items() if e == radius)
    periphery = sorted(u for u, e in ecc.items() if e == diameter)
    return {
        "eccentricity": ecc,
        "radius": round(radius, 3),
        "diameter": round(diameter, 3),
        "centre": centre,
        "periphery": periphery,
    }
