/*
 * shortest_path.c
 */
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "shortest_path.h"

/* Dijkstra with a plain array: each round settles the closest unsettled stop.
 * That choice is final because no edge weight is negative, so any other way
 * to reach it would leave the settled set and could only get longer.
 * O(n^2), which is fine (and simple) for a city-sized graph. */
void dijkstra(const Graph *g, int src, double *dist, int *prev, FILE *trace)
{
    int done[MAX_STOPS] = {0};
    char nb[NAME_LEN], pb[NAME_LEN];
    for (int v = 0; v < g->n; v++) {
        dist[v] = INF;
        prev[v] = -1;
    }
    dist[src] = 0;
    for (int step = 1; step <= g->n; step++) {
        int u = -1;
        for (int v = 0; v < g->n; v++)
            if (!done[v] && is_open(g, v) && dist[v] < INF && (u < 0 || dist[v] < dist[u])) u = v;
        if (u < 0) break;                              /* the rest is unreachable */
        done[u] = 1;
        if (trace)
            fprintf(trace, "  step %2d  settle %-20s d = %6.2f km   via %s\n", step,
                    short_name(g, u, nb, NAME_LEN), dist[u],
                    prev[u] < 0 ? "(start)" : short_name(g, prev[u], pb, NAME_LEN));
        for (int k = 0; k < g->deg[u]; k++) {
            int v = g->nbr[u][k];
            if (done[v] || !has_edge(g, u, v)) continue;
            double nd = dist[u] + g->w[u][v];
            if (nd < dist[v] - 1e-12) {                /* relax edge (u, v) */
                dist[v] = nd;
                prev[v] = u;
            }
        }
    }
}

static int build_path(const int *prev, int src, int dst, int *path)
{
    int tmp[MAX_STOPS], n = 0;
    for (int v = dst; v != -1; v = prev[v]) tmp[n++] = v;
    if (tmp[n - 1] != src) return 0;
    for (int i = 0; i < n; i++) path[i] = tmp[n - 1 - i];
    return n;
}

double shortest_path(const Graph *g, int src, int dst, int *path, int *len)
{
    double dist[MAX_STOPS];
    int prev[MAX_STOPS];
    dijkstra(g, src, dist, prev, NULL);
    if (dist[dst] >= INF) {
        *len = 0;
        return INF;
    }
    *len = build_path(prev, src, dst, path);
    return round(dist[dst] * 1000.0) / 1000.0;
}

int bfs_path(const Graph *g, int src, int dst, int *path, int *len)
{
    int prev[MAX_STOPS], seen[MAX_STOPS] = {0}, queue[MAX_STOPS];
    int head = 0, tail = 0;
    for (int v = 0; v < g->n; v++) prev[v] = -1;
    seen[src] = 1;
    queue[tail++] = src;
    while (head < tail) {
        int u = queue[head++];
        if (u == dst) break;
        for (int k = 0; k < g->deg[u]; k++) {
            int v = g->nbr[u][k];
            if (!seen[v] && has_edge(g, u, v)) {
                seen[v] = 1;
                prev[v] = u;
                queue[tail++] = v;
            }
        }
    }
    if (!seen[dst]) {
        *len = 0;
        return -1;
    }
    *len = build_path(prev, src, dst, path);
    return *len - 1;
}

double path_km(const Graph *g, const int *path, int len)
{
    double s = 0;
    for (int i = 0; i + 1 < len; i++) s += g->w[path[i]][path[i + 1]];
    return round(s * 1000.0) / 1000.0;
}

/* ------------------------------------------------------ fewest transfers
 * A transfer happens AT a stop, so the plain stop graph cannot count them.
 * We search a bigger "state graph" whose states are (stop, route I am on):
 *   ride to the next/previous stop of my route  costs (0 transfers, 1 stop)
 *   change to another route at this stop         costs (1 transfer, 0 stops)
 * Costs are compared transfers first, then stops, and Dijkstra does the rest.
 */
#define MAX_STATES (MAX_ROUTES * MAX_ROUTE_LEN)

typedef struct { int stop, route; } State;

static int better(int t1, int h1, int t2, int h2)
{
    return t1 < t2 || (t1 == t2 && h1 < h2);
}

int fewest_transfers(const Graph *g, int src, int dst, TripPlan *plan)
{
    static State st[MAX_STATES];
    static int id_of[MAX_STOPS][MAX_ROUTES];
    static int tr[MAX_STATES], hops[MAX_STATES], prev[MAX_STATES], done[MAX_STATES];
    int ns = 0;

    memset(plan, 0, sizeof *plan);
    plan->transfers = -1;
    for (int v = 0; v < g->n; v++)
        for (int r = 0; r < g->nroutes; r++) id_of[v][r] = -1;
    /* states in (stop, route) order, so ties are broken the same way every run */
    for (int v = 0; v < g->n; v++)
        for (int r = 0; r < g->nroutes; r++)
            for (int i = 0; i < g->routes[r].len; i++)
                if (g->routes[r].stops[i] == v && is_open(g, v) && id_of[v][r] < 0) {
                    id_of[v][r] = ns;
                    st[ns].stop = v;
                    st[ns].route = r;
                    ns++;
                }
    for (int s = 0; s < ns; s++) {
        tr[s] = hops[s] = 1 << 29;
        prev[s] = -1;
        done[s] = 0;
    }
    for (int r = 0; r < g->nroutes; r++)
        if (id_of[src][r] >= 0) tr[id_of[src][r]] = hops[id_of[src][r]] = 0;

    int goal = -1;
    for (;;) {
        int u = -1;
        for (int s = 0; s < ns; s++)
            if (!done[s] && tr[s] < (1 << 29) && (u < 0 || better(tr[s], hops[s], tr[u], hops[u]))) u = s;
        if (u < 0) break;
        done[u] = 1;
        if (st[u].stop == dst) {
            goal = u;
            break;
        }
        const Route *R = &g->routes[st[u].route];
        /* ride along the current route (both directions) */
        for (int i = 0; i < R->len; i++) {
            if (R->stops[i] != st[u].stop) continue;
            int nb[2] = {i > 0 ? R->stops[i - 1] : -1, i + 1 < R->len ? R->stops[i + 1] : -1};
            for (int k = 0; k < 2; k++) {
                if (nb[k] < 0 || !is_open(g, nb[k])) continue;
                int v = id_of[nb[k]][st[u].route];
                if (!done[v] && better(tr[u], hops[u] + 1, tr[v], hops[v])) {
                    tr[v] = tr[u];
                    hops[v] = hops[u] + 1;
                    prev[v] = u;
                }
            }
        }
        /* change bus here */
        for (int r = 0; r < g->nroutes; r++) {
            int v = id_of[st[u].stop][r];
            if (v < 0 || v == u || done[v]) continue;
            if (better(tr[u] + 1, hops[u], tr[v], hops[v])) {
                tr[v] = tr[u] + 1;
                hops[v] = hops[u];
                prev[v] = u;
            }
        }
    }
    if (goal < 0) return -1;

    /* walk back through the states and cut the trip into legs */
    int chain[MAX_STATES], n = 0;
    for (int s = goal; s != -1; s = prev[s]) chain[n++] = s;
    for (int i = n - 1; i >= 0; i--) {
        State *x = &st[chain[i]];
        Leg *cur = plan->nlegs ? &plan->legs[plan->nlegs - 1] : NULL;
        if (cur && cur->route == x->route) {
            if (cur->stops[cur->len - 1] != x->stop) cur->stops[cur->len++] = x->stop;
        } else {
            cur = &plan->legs[plan->nlegs++];
            cur->route = x->route;
            cur->len = 0;
            cur->stops[cur->len++] = x->stop;
        }
    }
    /* drop "legs" where we only stood on a route without riding it */
    int k = 0;
    for (int i = 0; i < plan->nlegs; i++)
        if (plan->legs[i].len > 1) plan->legs[k++] = plan->legs[i];
    plan->nlegs = k;
    plan->transfers = tr[goal];
    return tr[goal];
}

/* ------------------------------------------------------ all pairs */
void floyd_warshall(const Graph *g, double D[MAX_STOPS][MAX_STOPS])
{
    int n = g->n;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++)
            D[i][j] = (i == j) ? 0 : (has_edge(g, i, j) ? g->w[i][j] : INF);
    for (int k = 0; k < n; k++)
        for (int i = 0; i < n; i++) {
            if (D[i][k] >= INF) continue;
            for (int j = 0; j < n; j++)
                if (D[i][k] + D[k][j] < D[i][j]) D[i][j] = D[i][k] + D[k][j];
        }
}

void distance_stats(const Graph *g, DistanceStats *s)
{
    static double D[MAX_STOPS][MAX_STOPS];
    floyd_warshall(g, D);
    double sum = 0;
    int pairs = 0;
    s->radius = INF;
    s->diameter = 0;
    for (int i = 0; i < g->n; i++) {
        if (!is_open(g, i)) continue;
        s->ecc[i] = 0;
        for (int j = 0; j < g->n; j++) {
            if (!is_open(g, j) || i == j) continue;
            if (D[i][j] > s->ecc[i]) s->ecc[i] = D[i][j];
            sum += D[i][j];
            pairs++;
        }
        if (s->ecc[i] < s->radius) s->radius = s->ecc[i];
        if (s->ecc[i] > s->diameter) s->diameter = s->ecc[i];
    }
    s->avg_km = pairs ? sum / pairs : 0;
    s->ncentre = s->nperiphery = 0;
    for (int i = 0; i < g->n; i++) {
        if (!is_open(g, i)) continue;
        if (fabs(s->ecc[i] - s->radius) < 1e-9) s->centre[s->ncentre++] = i;
        if (fabs(s->ecc[i] - s->diameter) < 1e-9) s->periphery[s->nperiphery++] = i;
    }
}
