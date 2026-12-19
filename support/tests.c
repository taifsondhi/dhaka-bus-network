/*
 * tests.c - every fast algorithm is checked against a slow, obviously
 * correct method (brute force) or against a second, independent algorithm.
 */
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "connectivity.h"
#include "shortest_path.h"
#include "spanning_tree.h"
#include "tests.h"
#include "ui.h"

static int passed, total, quiet_mode;

static void check(const char *name, int ok, const char *detail)
{
    total++;
    if (ok) passed++;
    if (!quiet_mode)
        printf("  %s%s%s  %s%s%s\n", ok ? C_GRN : C_RED, ok ? "[PASS]" : "[FAIL]", C_RST, name,
               detail && *detail ? "  - " : "", detail ? detail : "");
}

/* a tiny graph built by hand: stops A..F placed on a line */
static Graph *toy(const char *ids, const int (*edges)[2], const double *w, int m)
{
    Graph *g = graph_new();
    g->n = (int)strlen(ids);
    for (int i = 0; i < g->n; i++) {
        g->stops[i].id[0] = ids[i];
        g->stops[i].id[1] = '\0';
        snprintf(g->stops[i].name, NAME_LEN, "Stop %c", ids[i]);
        g->stops[i].lat = 23.7 + 0.01 * i;
        g->stops[i].lon = 90.4;
    }
    for (int i = 0; i < m; i++) add_edge(g, edges[i][0], edges[i][1], w[i], -1);
    return g;
}

/* brute force: does closing v (or deleting edge u-v) split the network? */
static int splits_without_vertex(const Graph *g, int v)
{
    int comp[MAX_STOPS];
    int before = components(g, comp, NULL);
    Graph *h = graph_copy(g);
    h->closed[v] = 1;
    int after = components(h, comp, NULL);
    graph_free(h);
    return after > before;
}

static int splits_without_edge(const Graph *g, int u, int v)
{
    int comp[MAX_STOPS];
    int before = components(g, comp, NULL);
    Graph *h = graph_copy(g);
    h->w[u][v] = h->w[v][u] = 0;
    int after = components(h, comp, NULL);
    graph_free(h);
    return after > before;
}

/* largest edge weight on the tree path u..v (DFS inside the tree) */
static double max_on_tree_path(const Edge *t, int m, int n, int u, int v)
{
    int stack[MAX_STOPS], from[MAX_STOPS];
    double best[MAX_STOPS];
    for (int i = 0; i < n; i++) from[i] = -2;
    int top = 0;
    stack[top++] = u;
    from[u] = -1;
    best[u] = 0;
    while (top) {
        int x = stack[--top];
        if (x == v) return best[x];
        for (int i = 0; i < m; i++) {
            int y = t[i].u == x ? t[i].v : (t[i].v == x ? t[i].u : -1);
            if (y >= 0 && from[y] == -2) {
                from[y] = x;
                best[y] = best[x] > t[i].w ? best[x] : t[i].w;
                stack[top++] = y;
            }
        }
    }
    return INF;
}

int run_tests(const Graph *g, int quiet, int *out_total)
{
    static double D[MAX_STOPS][MAX_STOPS], H[MAX_STOPS][MAX_STOPS];
    static unsigned char R[MAX_STOPS][MAX_STOPS];
    char msg[200];
    int n = g->n, m = edge_count(g);
    passed = total = 0;
    quiet_mode = quiet;

    /* 1 */
    int degsum = 0;
    for (int v = 0; v < n; v++) degsum += g->deg[v];
    snprintf(msg, sizeof msg, "sum of degrees %d = 2|E| = %d", degsum, 2 * m);
    check("Handshake lemma", degsum == 2 * m, msg);

    /* 2 */
    int simple = 1;
    for (int v = 0; v < n; v++) {
        if (g->w[v][v] != 0) simple = 0;
        for (int u = 0; u < n; u++)
            if (g->w[u][v] != g->w[v][u] || g->w[u][v] < 0) simple = 0;
    }
    check("Simple undirected graph (no loops, symmetric, w >= 0)", simple, "");

    /* 3 */
    int comp[MAX_STOPS], ones = warshall(g, R), nc = components(g, comp, NULL), agree = 1;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++)
            if (i != j && R[i][j] != (comp[i] == comp[j])) agree = 0;
    snprintf(msg, sizeof msg, "%d components, %d of %d pairs reachable", nc, ones, n * n);
    check("Warshall closure agrees with BFS components", agree, msg);

    /* 4, 5 */
    int is_cut[MAX_STOPS], nb, ok = 1;
    Edge br[MAX_STOPS];
    int ncut = cut_vertices_and_bridges(g, is_cut, br, &nb);
    for (int v = 0; v < n; v++)
        if (is_cut[v] != splits_without_vertex(g, v)) ok = 0;
    snprintf(msg, sizeof msg, "%d cut vertices", ncut);
    check("Tarjan cut vertices = brute force (close every stop)", ok, msg);
    ok = 1;
    int brute_bridges = 0;
    for (int u = 0; u < n; u++)
        for (int v = u + 1; v < n; v++)
            if (has_edge(g, u, v) && splits_without_edge(g, u, v)) {
                brute_bridges++;
                int found = 0;
                for (int i = 0; i < nb; i++)
                    if (br[i].u == u && br[i].v == v) found = 1;
                if (!found) ok = 0;
            }
    snprintf(msg, sizeof msg, "%d bridges", nb);
    check("Tarjan bridges = brute force (delete every edge)", ok && brute_bridges == nb, msg);

    /* 6 */
    floyd_warshall(g, D);
    ok = 1;
    for (int s = 0; s < n; s++) {
        double dist[MAX_STOPS];
        int prev[MAX_STOPS];
        dijkstra(g, s, dist, prev, NULL);
        for (int t = 0; t < n; t++)
            if (fabs(dist[t] - D[s][t]) > 1e-6) ok = 0;
    }
    check("Dijkstra = Floyd-Warshall for all pairs", ok, "two different algorithms, same distances");

    /* 7 */
    ok = 1;
    int path[MAX_STOPS], len;
    for (int s = 0; s < n && ok; s++)
        for (int t = 0; t < n; t++) {
            double km = shortest_path(g, s, t, path, &len);
            if (len < 1 || path[0] != s || path[len - 1] != t) ok = 0;
            for (int i = 0; i + 1 < len; i++)
                if (!has_edge(g, path[i], path[i + 1])) ok = 0;
            if (fabs(path_km(g, path, len) - km) > 1e-6) ok = 0;
        }
    check("Every Dijkstra path uses real edges and adds up", ok, "");

    /* 8: BFS hop counts vs Floyd-Warshall with every weight = 1 */
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) H[i][j] = i == j ? 0 : (has_edge(g, i, j) ? 1 : INF);
    for (int k = 0; k < n; k++)
        for (int i = 0; i < n; i++)
            for (int j = 0; j < n; j++)
                if (H[i][k] + H[k][j] < H[i][j]) H[i][j] = H[i][k] + H[k][j];
    ok = 1;
    for (int s = 0; s < n; s++)
        for (int t = 0; t < n; t++)
            if (bfs_path(g, s, t, path, &len) != (int)H[s][t]) ok = 0;
    check("BFS fewest stops = unweighted Floyd-Warshall", ok, "");

    /* 9, 10, 11 */
    Edge kt[MAX_STOPS], pt[MAX_STOPS];
    int km_, pm_, rejected;
    double kw = kruskal(g, kt, &km_, &rejected, NULL), pw = prim(g, 0, pt, &pm_);
    snprintf(msg, sizeof msg, "Kruskal %.2f km, Prim %.2f km", kw, pw);
    check("Kruskal and Prim give spanning trees of equal weight",
          fabs(kw - pw) < 1e-6 && is_spanning_tree(g, kt, km_) && is_spanning_tree(g, pt, pm_), msg);
    ok = 1;
    for (int u = 0; u < n; u++)
        for (int v = u + 1; v < n; v++) {
            if (!has_edge(g, u, v)) continue;
            int in_tree = 0;
            for (int i = 0; i < km_; i++)
                if (kt[i].u == u && kt[i].v == v) in_tree = 1;
            if (!in_tree && g->w[u][v] < max_on_tree_path(kt, km_, n, u, v) - 1e-9) ok = 0;
        }
    check("MST cycle property: no outside edge beats the tree path", ok,
          "proves the tree is minimum, not just spanning");
    snprintf(msg, sizeof msg, "%d rejected = |E| - |V| + 1 = %d", rejected, m - n + nc);
    check("Kruskal rejects exactly the cyclomatic number of edges", rejected == m - n + nc, msg);

    /* 12, 13 */
    TripPlan plan;
    int abd = stop_index(g, "ABD"), sdg = stop_index(g, "SDG");
    if (abd >= 0 && sdg >= 0) {
        fewest_transfers(g, abd, sdg, &plan);
        check("Same-route trip needs 0 transfers (Abdullahpur -> Sadarghat)", plan.transfers == 0, "");
    }
    ok = 1;
    for (int s = 0; s < n; s += 3)
        for (int t = 1; t < n; t += 4) {
            if (s == t) continue;
            fewest_transfers(g, s, t, &plan);
            if (plan.transfers != plan.nlegs - 1) ok = 0;
            if (plan.nlegs == 0 || plan.legs[0].stops[0] != s ||
                plan.legs[plan.nlegs - 1].stops[plan.legs[plan.nlegs - 1].len - 1] != t) ok = 0;
            for (int l = 0; l < plan.nlegs; l++) {
                const Leg *L = &plan.legs[l];
                const Route *r = &g->routes[L->route];
                if (l > 0 && plan.legs[l - 1].stops[plan.legs[l - 1].len - 1] != L->stops[0]) ok = 0;
                for (int i = 0; i + 1 < L->len; i++) {      /* consecutive on the real route */
                    int adj = 0;
                    for (int k = 0; k + 1 < r->len; k++)
                        if ((r->stops[k] == L->stops[i] && r->stops[k + 1] == L->stops[i + 1]) ||
                            (r->stops[k + 1] == L->stops[i] && r->stops[k] == L->stops[i + 1])) adj = 1;
                    if (!adj) ok = 0;
                }
            }
        }
    check("Transfer plans are unbroken rides on real routes", ok, "");

    /* 14: hand-checked small graph
     *   A-B 4, A-C 1, C-B 2, B-D 5, C-D 8, D-E 3      shortest A->E = 1+2+5+3 = 11 */
    {
        static const int e[][2] = {{0, 1}, {0, 2}, {2, 1}, {1, 3}, {2, 3}, {3, 4}};
        static const double w[] = {4, 1, 2, 5, 8, 3};
        Graph *t = toy("ABCDE", e, w, 6);
        double d = shortest_path(t, 0, 4, path, &len);
        Edge tr[MAX_STOPS];
        int tm;
        double mst = kruskal(t, tr, &tm, NULL, NULL);
        int good = fabs(d - 11) < 1e-9 && len == 5 && path[1] == 2 && path[2] == 1 && fabs(mst - 11) < 1e-9;
        check("Hand-worked example: A->E = 11 via C, B, D; MST = 11", good, "");
        graph_free(t);
    }

    /* 15: disconnected graph */
    {
        static const int e[][2] = {{0, 1}, {1, 2}};
        static const double w[] = {1, 2};
        Graph *t = toy("ABCD", e, w, 2);
        int c[MAX_STOPS], cut[MAX_STOPS], tnb;
        Edge tb[MAX_STOPS], tr[MAX_STOPS];
        int tm;
        int good = components(t, c, NULL) == 2 && !is_connected(t);
        good = good && cut_vertices_and_bridges(t, cut, tb, &tnb) == 1 && cut[1] && tnb == 2;
        good = good && shortest_path(t, 0, 3, path, &len) >= INF && len == 0;
        good = good && fabs(kruskal(t, tr, &tm, NULL, NULL) - 3) < 1e-9 && tm == 2;  /* forest */
        check("Disconnected graph: 2 components, B is a cut vertex, D unreachable", good, "");
        graph_free(t);
    }

    /* 16 */
    int a = find_stop(g, "mirpur 10"), b = find_stop(g, "bashun"), c = find_stop(g, "MR10");
    check("Stop lookup by name, part of a name, or id", a >= 0 && a == c && b >= 0 &&
          find_stop(g, "mirpur") == -1, "\"mirpur\" alone is ambiguous, so it is refused");

    if (!quiet)
        printf("\n  %s%d of %d tests passed%s\n", passed == total ? C_GRN : C_RED, passed, total, C_RST);
    *out_total = total;
    return passed;
}
