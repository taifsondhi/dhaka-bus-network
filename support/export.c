/*
 * export.c - Graphviz DOT files and the results file used by the documents
 */
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "connectivity.h"
#include "export.h"
#include "shortest_path.h"
#include "spanning_tree.h"

static const char *ROUTE_COLOURS[] = {
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b",
    "#e377c2", "#7f7f7f", "#bcbd22", "#17becf", "#393b79", "#637939",
    "#8c6d31", "#843c39", "#7b4173", "#3182bd", "#e6550d", "#31a354",
};
#define NCOLOURS ((int)(sizeof ROUTE_COLOURS / sizeof ROUTE_COLOURS[0]))

/* the stops that get a text label on the pictures */
static const char *LABELS[] = {
    "ABD", "APT", "KUR", "BSD", "BAD", "RMP", "MTJ", "GLS", "SDG", "JTB", "SGB",
    "FMG", "SHB", "MHK", "MR10", "MR1", "GBT", "MPR", "AZP", "TNG", "PLB", "MR14",
    "BNS", "KMP", "AGR", "MGB", NULL,
};

static int labelled(const Graph *g, int v)
{
    for (int i = 0; LABELS[i]; i++)
        if (strcmp(g->stops[v].id, LABELS[i]) == 0) return 1;
    return 0;
}

/* lat/lon -> drawing points; x is squeezed by cos(latitude) so the map keeps its shape */
static void project(const Graph *g, int v, double *x, double *y)
{
    double minlat = 90, minlon = 180;
    for (int i = 0; i < g->n; i++) {
        if (g->stops[i].lat < minlat) minlat = g->stops[i].lat;
        if (g->stops[i].lon < minlon) minlon = g->stops[i].lon;
    }
    const double k = 4200.0;
    *x = (g->stops[v].lon - minlon) * k * 0.915 + 40;
    *y = (g->stops[v].lat - minlat) * k + 40;
}

static FILE *dot_open(const char *dir, const char *name, const char *title)
{
    char path[512];
    snprintf(path, sizeof path, "%s/%s", dir, name);
    FILE *f = fopen(path, "w");
    if (!f) return NULL;
    fprintf(f, "graph G {\n  graph [label=\"%s\", labelloc=t, fontsize=22, fontname=\"Helvetica\", "
               "splines=false, outputorder=edgesfirst, bgcolor=white, pad=0.3];\n", title);
    fprintf(f, "  node [shape=circle, width=0.09, height=0.09, fixedsize=true, style=filled, "
               "fillcolor=\"#333333\", color=\"#333333\", label=\"\", fontname=\"Helvetica-Bold\", fontsize=15];\n");
    fprintf(f, "  edge [color=\"#c8c8c8\", penwidth=1.4];\n");
    return f;
}

static void dot_nodes(FILE *f, const Graph *g, const int *highlight, const char *hcolour)
{
    char nb[NAME_LEN];
    for (int v = 0; v < g->n; v++) {
        double x, y;
        project(g, v, &x, &y);
        fprintf(f, "  %s [pos=\"%.1f,%.1f!\"", g->stops[v].id, x, y);
        if (labelled(g, v) || (highlight && highlight[v]))
            fprintf(f, ", xlabel=\"%s\"", short_name(g, v, nb, NAME_LEN));
        if (highlight && highlight[v])
            fprintf(f, ", width=0.16, height=0.16, fillcolor=\"%s\", color=\"%s\"", hcolour, hcolour);
        fprintf(f, "];\n");
    }
}

/* every edge exactly once: highlighted ones in colour, the rest in grey
 * (writing an edge twice makes Graphviz bend the second copy) */
static void dot_edges(FILE *f, const Graph *g, unsigned char hl[MAX_STOPS][MAX_STOPS],
                      const char *base, const char *colour, int width)
{
    for (int u = 0; u < g->n; u++)
        for (int v = u + 1; v < g->n; v++) {
            if (!has_edge(g, u, v)) continue;
            if (hl[u][v])
                fprintf(f, "  %s -- %s [color=\"%s\", penwidth=%d];\n", g->stops[u].id, g->stops[v].id, colour, width);
            else
                fprintf(f, "  %s -- %s [color=\"%s\"];\n", g->stops[u].id, g->stops[v].id, base);
        }
}

static void mark(unsigned char hl[MAX_STOPS][MAX_STOPS], int u, int v)
{
    hl[u][v] = hl[v][u] = 1;
}

int export_dot(const Graph *g, const char *dir, int src, int dst)
{
    static unsigned char hl[MAX_STOPS][MAX_STOPS];
    int files = 0;
    FILE *f;
    char title[160], a[NAME_LEN], b[NAME_LEN];

    /* 1. whole network, one coloured line per route on each edge */
    snprintf(title, sizeof title, "Dhaka bus network: %d stops, %d road segments, %d routes",
             g->n, edge_count(g), g->nroutes);
    if ((f = dot_open(dir, "network.dot", title))) {
        dot_nodes(f, g, NULL, NULL);
        for (int u = 0; u < g->n; u++)
            for (int v = u + 1; v < g->n; v++) {
                if (!has_edge(g, u, v)) continue;
                fprintf(f, "  %s -- %s [penwidth=1.6, color=\"", g->stops[u].id, g->stops[v].id);
                int first = 1;
                for (int r = 0; r < g->nroutes; r++)
                    if (g->on_route[u][v] & (1ULL << r)) {
                        fprintf(f, "%s%s", first ? "" : ":", ROUTE_COLOURS[r % NCOLOURS]);
                        first = 0;
                    }
                fprintf(f, "\"];\n");
            }
        fprintf(f, "}\n");
        fclose(f);
        files++;
    }

    /* 2. shortest path */
    int path[MAX_STOPS], len = 0, on[MAX_STOPS] = {0};
    double km = shortest_path(g, src, dst, path, &len);
    snprintf(title, sizeof title, "Shortest path %s -> %s (%.1f km)", short_name(g, src, a, NAME_LEN),
             short_name(g, dst, b, NAME_LEN), km);
    if (len > 0 && (f = dot_open(dir, "path.dot", title))) {
        for (int i = 0; i < len; i++) on[path[i]] = 1;
        dot_nodes(f, g, on, "#d62728");
        memset(hl, 0, sizeof hl);
        for (int i = 0; i + 1 < len; i++) mark(hl, path[i], path[i + 1]);
        dot_edges(f, g, hl, "#c8c8c8", "#d62728", 4);
        fprintf(f, "}\n");
        fclose(f);
        files++;
    }

    /* 3. minimum spanning tree */
    Edge tree[MAX_STOPS];
    int m = 0;
    double total = kruskal(g, tree, &m, NULL, NULL);
    snprintf(title, sizeof title, "Minimum spanning tree: %d edges, %.1f km", m, total);
    if ((f = dot_open(dir, "mst.dot", title))) {
        dot_nodes(f, g, NULL, NULL);
        memset(hl, 0, sizeof hl);
        for (int i = 0; i < m; i++) mark(hl, tree[i].u, tree[i].v);
        dot_edges(f, g, hl, "#e2e2e2", "#2ca02c", 3);
        fprintf(f, "}\n");
        fclose(f);
        files++;
    }

    /* 4. cut vertices and bridges */
    int is_cut[MAX_STOPS], nb;
    Edge bridges[MAX_STOPS];
    cut_vertices_and_bridges(g, is_cut, bridges, &nb);
    if ((f = dot_open(dir, "critical.dot", "Critical stops (cut vertices, red) and bridges (orange)"))) {
        dot_nodes(f, g, is_cut, "#d62728");
        memset(hl, 0, sizeof hl);
        for (int i = 0; i < nb; i++) mark(hl, bridges[i].u, bridges[i].v);
        dot_edges(f, g, hl, "#c8c8c8", "#ff7f0e", 4);
        fprintf(f, "}\n");
        fclose(f);
        files++;
    }
    return files;
}

/* ===================================================================
 * Results file: "TYPE<TAB>field<TAB>field..." - read by support/docs/
 * =================================================================== */
static void K(const char *key, const char *fmt, ...)
{
    va_list ap;
    printf("K\t%s\t", key);
    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
    printf("\n");
}

static void print_ids(const Graph *g, const int *v, int n)
{
    for (int i = 0; i < n; i++) printf("%s%s", i ? ";" : "", g->stops[v[i]].id);
}

static double ms_since(clock_t t0, int reps)
{
    return (double)(clock() - t0) * 1000.0 / CLOCKS_PER_SEC / reps;
}

static const char *OD_PAIRS[][2] = {
    {"MR10", "BSD"}, {"GBT", "MTJ"}, {"MPR", "BNS"}, {"PLB", "SGB"},
    {"TNG", "SDG"}, {"AZP", "GL2"}, {"ASG", "KMP"}, {"MR1", "APT"},
};

void export_results(const Graph *g, int tests_passed, int tests_total)
{
    static double D[MAX_STOPS][MAX_STOPS], D2[MAX_STOPS][MAX_STOPS];
    static unsigned char R[MAX_STOPS][MAX_STOPS];
    static Edge edges[MAX_STOPS * MAX_STOPS / 2];
    int n = g->n, m = edge_count(g);
    int path[MAX_STOPS], len, comp[MAX_STOPS];

    /* ---- basic structure */
    int degsum = 0, maxdeg = 0, nodd = 0;
    for (int v = 0; v < n; v++) {
        degsum += g->deg[v];
        if (g->deg[v] > maxdeg) maxdeg = g->deg[v];
        nodd += g->deg[v] % 2;
    }
    int route_stops = 0;
    for (int r = 0; r < g->nroutes; r++) route_stops += g->routes[r].len;
    K("n", "%d", n);
    K("m", "%d", m);
    K("routes", "%d", g->nroutes);
    K("avg_route_len", "%.1f", (double)route_stops / g->nroutes);
    K("total_km", "%.1f", total_length(g));
    K("total_km_exact", "%.3f", total_length(g));
    K("density", "%.3f", 2.0 * m / (n * (n - 1.0)));
    K("degsum", "%d", degsum);
    K("avgdeg", "%.2f", (double)degsum / n);
    K("maxdeg", "%d", maxdeg);
    K("nodd", "%d", nodd);
    K("detour", "%.1f", ROAD_DETOUR_FACTOR);

    for (int v = 0; v < n; v++)
        printf("STOP\t%s\t%s\t%.4f\t%.4f\t%d\n", g->stops[v].id, g->stops[v].name, g->stops[v].lat,
               g->stops[v].lon, g->deg[v]);
    for (int r = 0; r < g->nroutes; r++) {
        const Route *rt = &g->routes[r];
        printf("ROUTE\t%s\t%s\t%d\t%.1f\t", rt->id, rt->name, rt->len, path_km(g, rt->stops, rt->len));
        print_ids(g, rt->stops, rt->len);
        printf("\n");
    }
    int ne = list_edges(g, edges);
    for (int i = 0; i < ne; i++) {
        printf("EDGE\t%s\t%s\t%.3f\t", g->stops[edges[i].u].id, g->stops[edges[i].v].id, edges[i].w);
        int first = 1;
        for (int r = 0; r < g->nroutes; r++)
            if (g->on_route[edges[i].u][edges[i].v] & (1ULL << r)) {
                printf("%s%s", first ? "" : ";", g->routes[r].id);
                first = 0;
            }
        printf("\n");
    }

    /* hubs: highest degree first, ties by id */
    int used[MAX_STOPS] = {0};
    printf("K\thubs\t");
    for (int h = 0; h < 6; h++) {
        int best = -1;
        for (int v = 0; v < n; v++)
            if (!used[v] && (best < 0 || g->deg[v] > g->deg[best])) best = v;
        used[best] = 1;
        printf("%s%s:%d", h ? ";" : "", g->stops[best].id, g->deg[best]);
    }
    printf("\nK\tleaves\t");
    int first = 1;
    for (int v = 0; v < n; v++)
        if (g->deg[v] == 1) {
            printf("%s%s", first ? "" : ";", g->stops[v].id);
            first = 0;
        }
    printf("\n");

    /* ---- connectivity */
    int nc = components(g, comp, NULL);
    K("ncomp", "%d", nc);
    K("reach", "%d", warshall(g, R));
    K("allpairs", "%d", n * n);
    int is_cut[MAX_STOPS], nb;
    Edge bridges[MAX_STOPS];
    int ncut = cut_vertices_and_bridges(g, is_cut, bridges, &nb);
    K("ncut", "%d", ncut);
    K("nbridges", "%d", nb);
    for (int i = 0; i < nb; i++) printf("BRIDGE\t%s\t%s\n", g->stops[bridges[i].u].id, g->stops[bridges[i].v].id);
    {   /* cut vertices, most damaging first */
        int lost[MAX_STOPS], order[MAX_STOPS], k = 0;
        int str[MAX_STOPS][MAX_STOPS], nstr[MAX_STOPS];
        for (int v = 0; v < n; v++)
            if (is_cut[v]) {
                close_stop(g, v, str[v], &nstr[v]);
                lost[v] = nstr[v];
                order[k++] = v;
            }
        for (int i = 0; i < k; i++)
            for (int j = i + 1; j < k; j++)
                if (lost[order[j]] > lost[order[i]]) {
                    int t = order[i];
                    order[i] = order[j];
                    order[j] = t;
                }
        for (int i = 0; i < k; i++) {
            int v = order[i];
            printf("CUT\t%s\t%d\t", g->stops[v].id, lost[v]);
            print_ids(g, str[v], nstr[v]);
            printf("\n");
        }
    }
    {   /* worst single closure (smallest main component) */
        int worst = -1, worst_lost = -1;
        int str[MAX_STOPS], ns;
        for (int v = 0; v < n; v++) {
            close_stop(g, v, str, &ns);
            if (ns > worst_lost) {
                worst_lost = ns;
                worst = v;
            }
        }
        K("worst_stop", "%s", g->stops[worst].id);
        K("worst_left", "%d", n - 1 - worst_lost);
        K("worst_lost", "%d", worst_lost);
    }
    const char *closes[] = {"APT", "JTB", "GLS"};
    for (int i = 0; i < 3; i++) {
        int v = stop_index(g, closes[i]), str[MAX_STOPS], ns;
        int pieces = close_stop(g, v, str, &ns);
        printf("CLOSE\t%s\t%d\t", closes[i], pieces);
        print_ids(g, str, ns);
        printf("\n");
    }

    /* ---- distances */
    DistanceStats ds;
    distance_stats(g, &ds);
    K("radius", "%.2f", ds.radius);
    K("diameter", "%.2f", ds.diameter);
    printf("K\tcentre\t");
    print_ids(g, ds.centre, ds.ncentre);
    printf("\nK\tperiphery\t");
    print_ids(g, ds.periphery, ds.nperiphery);
    printf("\n");
    K("avg_km", "%.2f", ds.avg_km);

    long hop_total = 0, pairs = 0;
    int hist[MAX_LEGS + 1] = {0}, maxtr = 0;
    TripPlan plan;
    for (int s = 0; s < n; s++)
        for (int t = 0; t < n; t++) {
            if (s == t) continue;
            hop_total += bfs_path(g, s, t, path, &len);
            int tr = fewest_transfers(g, s, t, &plan);
            hist[tr]++;
            if (tr > maxtr) maxtr = tr;
            pairs++;
        }
    K("avg_hops", "%.2f", (double)hop_total / pairs);
    K("max_transfers", "%d", maxtr);
    for (int k = 0; k <= maxtr; k++) printf("TRANSFER\t%d\t%d\t%.1f\n", k, hist[k], 100.0 * hist[k] / pairs);
    K("direct_pct", "%.1f", 100.0 * hist[0] / pairs);
    K("one_transfer_pct", "%.1f", 100.0 * hist[1] / pairs);

    /* the example trip, three ways */
    int a = stop_index(g, "MR10"), b = stop_index(g, "BSD");
    double km = shortest_path(g, a, b, path, &len);
    printf("PATH\tdijkstra\t%.2f\t", km);
    print_ids(g, path, len);
    printf("\n");
    int hops = bfs_path(g, a, b, path, &len);
    printf("PATH\tbfs\t%d\t%.2f\t", hops, path_km(g, path, len));
    print_ids(g, path, len);
    printf("\n");
    fewest_transfers(g, a, b, &plan);
    K("example_transfers", "%d", plan.transfers);
    for (int i = 0; i < plan.nlegs; i++) {
        printf("LEG\t%s\t", g->routes[plan.legs[i].route].id);
        print_ids(g, plan.legs[i].stops, plan.legs[i].len);
        printf("\n");
    }

    for (size_t i = 0; i < sizeof OD_PAIRS / sizeof OD_PAIRS[0]; i++) {
        int s = stop_index(g, OD_PAIRS[i][0]), t = stop_index(g, OD_PAIRS[i][1]);
        int dlen, blen, plen = 0;
        double dkm = shortest_path(g, s, t, path, &dlen);
        int bh = bfs_path(g, s, t, path, &blen);
        double bkm = path_km(g, path, blen);
        fewest_transfers(g, s, t, &plan);
        for (int l = 0; l < plan.nlegs; l++) plen += plan.legs[l].len - 1;
        printf("OD\t%s\t%s\t%.2f\t%d\t%d\t%.2f\t%d\t%d\n", OD_PAIRS[i][0], OD_PAIRS[i][1], dkm, dlen - 1, bh,
               bkm, plan.transfers, plen);
    }

    /* ---- spanning trees */
    Edge tree[MAX_STOPS], ptree[MAX_STOPS];
    int tm, pm, rejected;
    double kt = kruskal(g, tree, &tm, &rejected, NULL);
    double pt = prim(g, 0, ptree, &pm);
    K("mst_edges", "%d", tm);
    K("mst_km", "%.2f", kt);
    K("prim_km", "%.2f", pt);
    K("mst_pct", "%.1f", 100.0 * kt / total_length(g));
    K("mst_valid", "%s", is_spanning_tree(g, tree, tm) && is_spanning_tree(g, ptree, pm) ? "true" : "false");
    K("cyclomatic", "%d", m - n + nc);
    K("kruskal_rejected", "%d", rejected);
    for (int i = 0; i < tm; i++)
        printf("MST\tkruskal\t%s\t%s\t%.3f\n", g->stops[tree[i].u].id, g->stops[tree[i].v].id, tree[i].w);

    /* ---- traces for the report */
    {
        double dist[MAX_STOPS];
        int prev[MAX_STOPS], done[MAX_STOPS] = {0};
        dijkstra(g, a, dist, prev, NULL);
        for (int step = 1; step <= 12; step++) {     /* settle order = increasing distance */
            int u = -1;
            for (int v = 0; v < n; v++)
                if (!done[v] && (u < 0 || dist[v] < dist[u])) u = v;
            done[u] = 1;
            printf("DTRACE\t%d\t%s\t%.2f\t%s\n", step, g->stops[u].id, dist[u],
                   prev[u] < 0 ? "-" : g->stops[prev[u]].id);
        }
        static Edge e[MAX_STOPS * MAX_STOPS / 2];
        int cnt = list_edges(g, e);
        /* same order Kruskal uses */
        for (int i = 1; i < cnt; i++) {
            Edge x = e[i];
            int j = i - 1;
            while (j >= 0 && (e[j].w > x.w || (e[j].w == x.w && (e[j].u > x.u || (e[j].u == x.u && e[j].v > x.v))))) {
                e[j + 1] = e[j];
                j--;
            }
            e[j + 1] = x;
        }
        DisjointSet set;
        ds_init(&set, n);
        for (int i = 0; i < cnt; i++) {
            int ok = ds_union(&set, e[i].u, e[i].v);
            printf("KTRACE\t%d\t%s\t%s\t%.2f\t%d\n", i + 1, g->stops[e[i].u].id, g->stops[e[i].v].id, e[i].w, ok);
        }
    }

    /* ---- robustness: closing the busiest hub */
    {
        int hub = 0;
        for (int v = 0; v < n; v++)
            if (g->deg[v] > g->deg[hub]) hub = v;
        Graph *h = graph_copy(g);
        h->closed[hub] = 1;
        floyd_warshall(g, D);
        floyd_warshall(h, D2);
        int affected = 0;
        double sum = 0, mx = 0;
        for (int s = 0; s < n; s++)
            for (int t = 0; t < n; t++) {
                if (s == t || s == hub || t == hub) continue;
                if (D2[s][t] > D[s][t] + 1e-9) {
                    double pct = 100.0 * (D2[s][t] - D[s][t]) / D[s][t];
                    affected++;
                    sum += pct;
                    if (pct > mx) mx = pct;
                }
            }
        K("top_hub", "%s", g->stops[hub].id);
        K("top_hub_deg", "%d", g->deg[hub]);
        K("hub_pairs_affected", "%.1f", 100.0 * affected / ((n - 1.0) * (n - 2.0)));
        K("hub_avg_detour", "%.1f", affected ? sum / affected : 0.0);
        K("hub_max_detour", "%.1f", mx);
        graph_free(h);
    }

    /* ---- what if we add one Uttara - Pallabi link? */
    {
        Graph *aug = graph_copy(g);
        int u = stop_index(g, "HBD"), v = stop_index(g, "PLB");
        add_edge(aug, u, v, stop_distance(g, u, v), -1);
        int acut[MAX_STOPS], anb, worst = 0;
        Edge abr[MAX_STOPS];
        int ancut = cut_vertices_and_bridges(aug, acut, abr, &anb);
        printf("K\taug_cuts\t");
        first = 1;
        for (int x = 0; x < n; x++)
            if (acut[x]) {
                int str[MAX_STOPS], ns;
                close_stop(aug, x, str, &ns);
                if (ns > worst) worst = ns;
                printf("%s%s", first ? "" : ";", g->stops[x].id);
                first = 0;
            }
        printf("\n");
        K("aug_km", "%.2f", stop_distance(g, u, v));
        K("aug_ncut", "%d", ancut);
        K("aug_nbridges", "%d", anb);
        K("aug_worst_lost", "%d", worst);
        DistanceStats as;
        distance_stats(aug, &as);
        K("aug_avg_km", "%.2f", as.avg_km);
        K("aug_diameter", "%.2f", as.diameter);
        int p2[MAX_STOPS], l2;
        K("aug_before_km", "%.2f", shortest_path(g, u, stop_index(g, "MR10"), p2, &l2));
        K("aug_after_km", "%.2f", shortest_path(aug, u, stop_index(g, "MR10"), p2, &l2));
        graph_free(aug);
    }

    /* ---- timings (ms, averaged) */
    {
        clock_t t0;
        int reps = 2000, i, prev[MAX_STOPS];
        double dist[MAX_STOPS];
        Edge tr[MAX_STOPS];
        int tmm;
        t0 = clock(); for (i = 0; i < reps; i++) components(g, comp, NULL);
        printf("TIME\tbfs\t%.4f\n", ms_since(t0, reps));
        t0 = clock(); for (i = 0; i < 200; i++) warshall(g, R);
        printf("TIME\twarshall\t%.4f\n", ms_since(t0, 200));
        t0 = clock(); for (i = 0; i < reps; i++) cut_vertices_and_bridges(g, is_cut, bridges, &nb);
        printf("TIME\ttarjan\t%.4f\n", ms_since(t0, reps));
        t0 = clock(); for (i = 0; i < reps; i++) dijkstra(g, a, dist, prev, NULL);
        printf("TIME\tdijkstra\t%.4f\n", ms_since(t0, reps));
        t0 = clock(); for (i = 0; i < 200; i++) floyd_warshall(g, D);
        printf("TIME\tfloyd\t%.4f\n", ms_since(t0, 200));
        t0 = clock(); for (i = 0; i < 200; i++) fewest_transfers(g, stop_index(g, "PLB"), stop_index(g, "SGB"), &plan);
        printf("TIME\ttransfers\t%.4f\n", ms_since(t0, 200));
        t0 = clock(); for (i = 0; i < reps; i++) kruskal(g, tr, &tmm, NULL, NULL);
        printf("TIME\tkruskal\t%.4f\n", ms_since(t0, reps));
        t0 = clock(); for (i = 0; i < reps; i++) prim(g, 0, tr, &tmm);
        printf("TIME\tprim\t%.4f\n", ms_since(t0, reps));
    }
    K("tests_passed", "%d", tests_passed);
    K("tests_total", "%d", tests_total);
}
