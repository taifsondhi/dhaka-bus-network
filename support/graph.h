/*
 * graph.h - the Dhaka bus network as a graph G = (V, E, w)
 *
 *   V = bus stops
 *   E = {u, v} whenever some route visits u and v one after the other
 *   w = estimated road distance in km (haversine distance x detour factor)
 *
 * We keep both an adjacency matrix (w[u][v], handy for Warshall and
 * Floyd-Warshall) and a sorted neighbour list (nbr[u][..], handy for BFS/DFS).
 */
#ifndef GRAPH_H
#define GRAPH_H

#define MAX_STOPS      128
#define MAX_ROUTES      64      /* must stay <= 64: routes on an edge are a 64-bit mask */
#define MAX_ROUTE_LEN   48
#define ID_LEN           8
#define NAME_LEN        48
#define ROUTE_NAME_LEN  96

#define ROAD_DETOUR_FACTOR 1.3
#define EARTH_RADIUS_KM    6371.0088
#define INF                1e18

typedef struct {
    char   id[ID_LEN];
    char   name[NAME_LEN];
    char   area[NAME_LEN];
    double lat, lon;
} Stop;

typedef struct {
    char id[ID_LEN];
    char name[ROUTE_NAME_LEN];
    int  len;
    int  stops[MAX_ROUTE_LEN];  /* stop indices in travel order */
} Route;

typedef struct {
    int u, v;      /* u < v */
    double w;
} Edge;

typedef struct {
    int    n;                               /* |V| */
    Stop   stops[MAX_STOPS];
    int    nroutes;
    Route  routes[MAX_ROUTES];
    double w[MAX_STOPS][MAX_STOPS];         /* 0 means "no edge" */
    unsigned long long on_route[MAX_STOPS][MAX_STOPS];  /* bit r set: route r uses edge */
    int    deg[MAX_STOPS];
    int    nbr[MAX_STOPS][MAX_STOPS];       /* neighbours, ascending index order */
    int    closed[MAX_STOPS];               /* 1 = stop closed ("what if" analysis) */
} Graph;

Graph *graph_new(void);
void   graph_free(Graph *g);
Graph *graph_copy(const Graph *g);

/* Loads <dir>/stops.csv and <dir>/routes.csv. Returns 0 on success. */
int    graph_load(Graph *g, const char *dir, char *err, int errlen);

double haversine_km(double lat1, double lon1, double lat2, double lon2);
double stop_distance(const Graph *g, int u, int v);
void   add_edge(Graph *g, int u, int v, double w, int route);

int    has_edge(const Graph *g, int u, int v);
int    is_open(const Graph *g, int v);
int    edge_count(const Graph *g);
int    list_edges(const Graph *g, Edge *out);        /* sorted by (u, v) */
double total_length(const Graph *g);
int    stop_index(const Graph *g, const char *id);   /* exact id, -1 if none */
int    find_stop(const Graph *g, const char *text);  /* id or (part of) name */
const char *short_name(const Graph *g, int v, char *buf, int buflen);  /* drops "( ... )" */

#endif
