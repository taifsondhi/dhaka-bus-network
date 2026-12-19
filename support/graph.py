"""Graph model of the Dhaka bus network.

The network is modelled as a simple, undirected, weighted graph G = (V, E):
  * V  = bus stops
  * E  = {u, v} whenever some route visits u and v consecutively
  * w(u, v) = estimated road distance in kilometres

Every algorithm in this project works on the adjacency-list representation
defined here. Nothing depends on an external graph library.
"""

import csv
import math
import os

# Straight-line (great-circle) distance underestimates real road distance.
# A detour factor of ~1.3 is a common rule of thumb for dense city grids.
ROAD_DETOUR_FACTOR = 1.3
EARTH_RADIUS_KM = 6371.0088

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between two (lat, lon) points in kilometres."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


class Stop(object):
    __slots__ = ("id", "name", "lat", "lon", "area")

    def __init__(self, stop_id, name, lat, lon, area=""):
        self.id = stop_id
        self.name = name
        self.lat = float(lat)
        self.lon = float(lon)
        self.area = area

    def __repr__(self):
        return "Stop(%s, %s)" % (self.id, self.name)


class Route(object):
    __slots__ = ("id", "name", "stops")

    def __init__(self, route_id, name, stops):
        self.id = route_id
        self.name = name
        self.stops = list(stops)

    def __repr__(self):
        return "Route(%s, %d stops)" % (self.id, len(self.stops))


class BusGraph(object):
    """Undirected weighted graph stored as an adjacency list.

    adj[u] = {v: weight_km, ...}
    edge_routes[frozenset({u, v})] = set of route ids that use edge {u, v}
    """

    def __init__(self):
        self.stops = {}          # id -> Stop
        self.routes = {}         # id -> Route
        self.adj = {}            # id -> {id: km}
        self.edge_routes = {}    # frozenset({u, v}) -> set(route ids)

    # ------------------------------------------------------------------ build
    def add_stop(self, stop):
        self.stops[stop.id] = stop
        self.adj.setdefault(stop.id, {})

    def add_edge(self, u, v, weight, route_id=None):
        if u == v:
            return  # a simple graph has no loops
        if u not in self.adj or v not in self.adj:
            raise KeyError("Unknown stop in edge (%s, %s)" % (u, v))
        self.adj[u][v] = weight
        self.adj[v][u] = weight
        key = frozenset((u, v))
        self.edge_routes.setdefault(key, set())
        if route_id is not None:
            self.edge_routes[key].add(route_id)

    def add_route(self, route):
        for sid in route.stops:
            if sid not in self.stops:
                raise KeyError("Route %s references unknown stop %s" % (route.id, sid))
        self.routes[route.id] = route
        for u, v in zip(route.stops, route.stops[1:]):
            self.add_edge(u, v, self.distance(u, v), route.id)

    def distance(self, u, v):
        a, b = self.stops[u], self.stops[v]
        return round(haversine_km(a.lat, a.lon, b.lat, b.lon) * ROAD_DETOUR_FACTOR, 3)

    def copy_without(self, removed_stops=(), removed_edges=()):
        """Return a new graph with some vertices and/or edges deleted."""
        removed_stops = set(removed_stops)
        removed_edges = set(frozenset(e) for e in removed_edges)
        g = BusGraph()
        for sid, s in self.stops.items():
            if sid not in removed_stops:
                g.add_stop(s)
        for key, routes in self.edge_routes.items():
            u, v = tuple(key)
            if u in removed_stops or v in removed_stops or key in removed_edges:
                continue
            g.adj[u][v] = self.adj[u][v]
            g.adj[v][u] = self.adj[v][u]
            g.edge_routes[key] = set(routes)
        g.routes = dict(self.routes)
        return g

    # ------------------------------------------------------------- queries
    @property
    def vertices(self):
        return sorted(self.adj)

    def edges(self):
        """List of (u, v, w) with u < v, each undirected edge listed once."""
        out = []
        for u in self.adj:
            for v, w in self.adj[u].items():
                if u < v:
                    out.append((u, v, w))
        return sorted(out)

    def order(self):
        return len(self.adj)

    def size(self):
        return sum(len(n) for n in self.adj.values()) // 2

    def degree(self, u):
        return len(self.adj[u])

    def degree_sequence(self):
        return sorted((self.degree(u) for u in self.adj), reverse=True)

    def total_length_km(self):
        return round(sum(w for _, _, w in self.edges()), 3)

    def adjacency_matrix(self):
        """Return (ordered vertex list, 0/1 adjacency matrix as list of lists)."""
        order = self.vertices
        index = {v: i for i, v in enumerate(order)}
        n = len(order)
        m = [[0] * n for _ in range(n)]
        for u in self.adj:
            for v in self.adj[u]:
                m[index[u]][index[v]] = 1
        return order, m

    def name(self, sid):
        return self.stops[sid].name

    def find_stop(self, text):
        """Resolve user input (id or case-insensitive name/prefix) to a stop id."""
        t = text.strip().lower()
        if not t:
            return None
        for sid in self.stops:
            if sid.lower() == t:
                return sid
        for sid, s in self.stops.items():
            if s.name.lower() == t:
                return sid
        matches = [sid for sid, s in self.stops.items() if s.name.lower().startswith(t)]
        if len(matches) == 1:
            return matches[0]
        matches = [sid for sid, s in self.stops.items() if t in s.name.lower()]
        if len(matches) == 1:
            return matches[0]
        return None

    def routes_on_edge(self, u, v):
        return sorted(self.edge_routes.get(frozenset((u, v)), ()))


def load_graph(data_dir=DATA_DIR):
    """Read data/stops.csv and data/routes.csv into a BusGraph."""
    g = BusGraph()
    with open(os.path.join(data_dir, "stops.csv"), newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            g.add_stop(Stop(row["stop_id"], row["name"], row["lat"], row["lon"], row.get("area", "")))
    with open(os.path.join(data_dir, "routes.csv"), newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            stops = [s.strip() for s in row["stops"].split(";") if s.strip()]
            g.add_route(Route(row["route_id"], row["route_name"], stops))
    return g
