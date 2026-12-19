/*
 * ==========================================================================
 *  DHAKA BUS NETWORK AS A GRAPH
 *  CSE 173 (Discrete Mathematics), Section 4, Group 5 - North South University
 *  M.A Taif Sondhi (2211630042), Ananna Afrin Borsa (2312514042),
 *  Arjun Bordhan (2412974643), Farhan Labib (2323799647)
 * ==========================================================================
 *  Dhaka's bus routes are modelled as an undirected weighted graph:
 *  stops are vertices, road segments between consecutive stops are edges,
 *  and the weight of an edge is the estimated road distance in km.
 *
 *  The program answers three questions:
 *    1. Connectivity   - is every stop reachable, and which stop or road,
 *                        if closed, would cut the city in two?
 *    2. Shortest paths - fewest km, fewest stops, or fewest bus changes
 *    3. Spanning tree  - the shortest set of roads that keeps every stop
 *                        connected (Kruskal and Prim)
 *
 *  Build:  gcc -std=c99 -Wall -Wextra -O2 -o busnet main.c support/[all].c -lm
 *          (the full command is in README.md)
 *  Run:    ./busnet                       interactive menu
 *          ./busnet summary               graph statistics
 *          ./busnet connectivity          components, cut vertices, bridges
 *          ./busnet path <from> <to>      best routes  (add --trace to see Dijkstra work)
 *          ./busnet mst                   minimum spanning tree (add --trace for Kruskal)
 *          ./busnet close <stop>          what if one stop is closed?
 *          ./busnet stops                 list every stop
 *          ./busnet dot [dir]             Graphviz pictures of the network
 *          ./busnet glossary              definitions of every term used
 *          ./busnet --demo                run everything once
 *          ./busnet --test                built-in test suite
 *          add --no-color for plain output, --data <dir> for another dataset
 * ==========================================================================
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "support/connectivity.h"
#include "support/export.h"
#include "support/graph.h"
#include "support/shortest_path.h"
#include "support/spanning_tree.h"
#include "support/tests.h"
#include "support/ui.h"

static char nb1[NAME_LEN], nb2[NAME_LEN];

static void print_path(const Graph *g, const int *path, int len)
{
    printf("    ");
    for (int i = 0; i < len; i++) printf("%s%s", i ? " -> " : "", g->stops[path[i]].name);
    printf("\n");
}

static int resolve(const Graph *g, const char *text)
{
    int v = find_stop(g, text);
    if (v < 0) {
        printf("%s  Unknown or ambiguous stop: \"%s\".%s Use a stop code or more of the name.\n"
               "  Type './busnet stops' to see them all.\n", C_RED, text, C_RST);
    }
    return v;
}

/* ================================================================ views */
static void cmd_summary(const Graph *g)
{
    int n = g->n, m = edge_count(g), degsum = 0, odd = 0;
    heading("GRAPH SUMMARY");
    for (int v = 0; v < n; v++) {
        degsum += g->deg[v];
        odd += g->deg[v] % 2;
    }
    printf("Stops (vertices)      |V| = %d\n", n);
    printf("Road segments (edges) |E| = %d\n", m);
    printf("Bus routes                = %d\n", g->nroutes);
    printf("Total network length      = %.1f km\n", total_length(g));
    printf("Density 2|E|/(|V|(|V|-1)) = %.3f\n", 2.0 * m / (n * (n - 1.0)));
    printf("Handshake lemma: sum of degrees = %d = 2|E| = %d  -> %s%s%s\n", degsum, 2 * m,
           degsum == 2 * m ? C_GRN : C_RED, degsum == 2 * m ? "OK" : "FAIL", C_RST);
    printf("Odd-degree stops: %d (an even number, as the handshake lemma predicts)\n", odd);
    printf("Euler circuit possible? %s (needs every degree even)\n", odd ? "no" : "yes");

    printf("Degree sequence: [");
    int used[MAX_STOPS] = {0}, order[MAX_STOPS];
    for (int i = 0; i < n; i++) {
        int best = -1;
        for (int v = 0; v < n; v++)
            if (!used[v] && (best < 0 || g->deg[v] > g->deg[best])) best = v;
        used[best] = 1;
        order[i] = best;
        printf("%s%d", i ? ", " : "", g->deg[best]);
    }
    printf("]\nTop hubs: ");
    for (int i = 0; i < 5; i++)
        printf("%s%s (deg %d)", i ? ", " : "", g->stops[order[i]].name, g->deg[order[i]]);
    printf("\nTerminals (degree 1): ");
    int first = 1;
    for (int v = 0; v < n; v++)
        if (g->deg[v] == 1) {
            printf("%s%s", first ? "" : ", ", g->stops[v].name);
            first = 0;
        }
    printf("\n");
}

static void cmd_connectivity(const Graph *g)
{
    static unsigned char R[MAX_STOPS][MAX_STOPS];
    int comp[MAX_STOPS], is_cut[MAX_STOPS], nbr;
    Edge bridges[MAX_STOPS];
    heading("CONNECTIVITY");
    int nc = components(g, comp, NULL);
    printf("Connected? %s%s%s   (number of components = %d)\n", nc == 1 ? C_GRN : C_RED,
           nc == 1 ? "yes" : "no", C_RST, nc);
    int ones = warshall(g, R);
    printf("Warshall transitive closure: %d of %d ordered pairs reachable\n", ones, g->n * g->n);

    int ncut = cut_vertices_and_bridges(g, is_cut, bridges, &nbr);
    printf("\nCut vertices (closing one splits the network): %d\n", ncut);
    /* most damaging closure first */
    static int str[MAX_STOPS][MAX_STOPS];
    int ns[MAX_STOPS], pieces[MAX_STOPS], printed[MAX_STOPS] = {0};
    for (int v = 0; v < g->n; v++)
        if (is_cut[v]) pieces[v] = close_stop(g, v, str[v], &ns[v]);
    for (int k = 0; k < ncut; k++) {
        int v = -1;
        for (int u = 0; u < g->n; u++)
            if (is_cut[u] && !printed[u] && (v < 0 || ns[u] > ns[v])) v = u;
        printed[v] = 1;
        printf("  %s-%s %-24s -> %d pieces, %2d stop(s) cut off: ", C_RED, C_RST, g->stops[v].name, pieces[v], ns[v]);
        for (int i = 0; i < ns[v]; i++) printf("%s%s", i ? ", " : "", g->stops[str[v][i]].name);
        printf("\n");
    }
    printf("\nBridges (closing one road segment splits the network): %d\n", nbr);
    for (int i = 0; i < nbr; i++)
        printf("  %s-%s %s -- %s\n", C_YEL, C_RST, g->stops[bridges[i].u].name, g->stops[bridges[i].v].name);

    DistanceStats s;
    distance_stats(g, &s);
    printf("\nRadius   = %.2f km  (centre: ", s.radius);
    for (int i = 0; i < s.ncentre; i++) printf("%s%s", i ? ", " : "", g->stops[s.centre[i]].name);
    printf(")\nDiameter = %.2f km  (periphery: ", s.diameter);
    for (int i = 0; i < s.nperiphery; i++) printf("%s%s", i ? ", " : "", g->stops[s.periphery[i]].name);
    printf(")\n");
}

static void cmd_path(const Graph *g, int a, int b, int trace)
{
    int path[MAX_STOPS], len;
    char title[160];
    snprintf(title, sizeof title, "SHORTEST ROUTES: %s  ->  %s", g->stops[a].name, g->stops[b].name);
    heading(title);
    if (trace) {
        double dist[MAX_STOPS];
        int prev[MAX_STOPS];
        printf("%sDijkstra, step by step (each step settles the closest unsettled stop):%s\n", C_CYN, C_RST);
        dijkstra(g, a, dist, prev, stdout);
        printf("\n");
    }
    double km = shortest_path(g, a, b, path, &len);
    if (len == 0) {
        printf("No path: the two stops are in different components.\n");
        return;
    }
    printf("%s[1]%s Shortest distance (Dijkstra): %.2f km, %d stops\n", C_BLD, C_RST, km, len - 1);
    print_path(g, path, len);
    int hops = bfs_path(g, a, b, path, &len);
    printf("%s[2]%s Fewest stops (BFS): %d stops, %.2f km\n", C_BLD, C_RST, hops, path_km(g, path, len));
    print_path(g, path, len);
    TripPlan plan;
    fewest_transfers(g, a, b, &plan);
    printf("%s[3]%s Fewest bus changes: %d transfer(s)\n", C_BLD, C_RST, plan.transfers);
    for (int i = 0; i < plan.nlegs; i++) {
        const Leg *L = &plan.legs[i];
        printf("    Take %s (%s): %s -> %s  [%d stops]\n", g->routes[L->route].id, g->routes[L->route].name,
               g->stops[L->stops[0]].name, g->stops[L->stops[L->len - 1]].name, L->len - 1);
    }
}

static void cmd_mst(const Graph *g, int trace)
{
    Edge kt[MAX_STOPS], pt[MAX_STOPS];
    int km, pm, rejected;
    heading("MINIMUM SPANNING TREE");
    if (trace) printf("%sKruskal, edge by edge (lightest first):%s\n", C_CYN, C_RST);
    double kw = kruskal(g, kt, &km, &rejected, trace ? stdout : NULL);
    if (trace) printf("\n");
    double pw = prim(g, 0, pt, &pm);
    printf("Kruskal: %d edges, %.2f km   valid spanning tree: %s\n", km, kw, is_spanning_tree(g, kt, km) ? "yes" : "NO");
    printf("Prim   : %d edges, %.2f km   valid spanning tree: %s\n", pm, pw, is_spanning_tree(g, pt, pm) ? "yes" : "NO");
    double full = total_length(g);
    printf("Whole network: %.2f km -> MST keeps %.1f%% of road length (%d of %d segments)\n", full,
           100.0 * kw / full, km, edge_count(g));
    printf("Redundant segments (cycle edges) not in MST: %d = |E| - |V| + 1 (cyclomatic number)\n", rejected);
    /* three longest tree links */
    int used[MAX_STOPS] = {0};
    printf("Longest MST links: ");
    for (int k = 0; k < 3 && k < km; k++) {
        int best = -1;
        for (int i = 0; i < km; i++)
            if (!used[i] && (best < 0 || kt[i].w > kt[best].w)) best = i;
        used[best] = 1;
        printf("%s%s-%s %.2f km", k ? "; " : "", short_name(g, kt[best].u, nb1, NAME_LEN),
               short_name(g, kt[best].v, nb2, NAME_LEN), kt[best].w);
    }
    printf("\n");
}

static void cmd_close(const Graph *g, int v)
{
    char title[120];
    int str[MAX_STOPS], ns;
    snprintf(title, sizeof title, "WHAT IF %s IS CLOSED?", g->stops[v].name);
    for (char *p = title; *p; p++)
        if (*p >= 'a' && *p <= 'z') *p = (char)(*p - 32);
    heading(title);
    int pieces = close_stop(g, v, str, &ns);
    if (pieces <= 1) {
        printf("Network stays connected (%d stops). %s is not a cut vertex.\n", g->n - 1, g->stops[v].name);
        return;
    }
    printf("Network splits into %d components:\n", pieces);
    printf("  [%d stops] main network\n", g->n - 1 - ns);
    printf("  %s[%d stops] cut off:%s ", C_RED, ns, C_RST);
    for (int i = 0; i < ns; i++) printf("%s%s", i ? ", " : "", g->stops[str[i]].name);
    printf("\n");
}

static void cmd_stops(const Graph *g)
{
    heading("ALL STOPS");
    for (int v = 0; v < g->n; v++)
        printf("  %-5s %-26s degree %d\n", g->stops[v].id, g->stops[v].name, g->deg[v]);
}

static void cmd_dot(const Graph *g, const char *dir)
{
    heading("GRAPHVIZ EXPORT");
    int a = stop_index(g, "MR10"), b = stop_index(g, "BSD");
    if (a < 0 || b < 0) { a = 0; b = g->n - 1; }
    int files = export_dot(g, dir, a, b);
    printf("Wrote %d files to %s/: network.dot, path.dot, mst.dot, critical.dot\n", files, dir);
    printf("Draw one with:  neato -n2 -Tpng %s/network.dot -o network.png\n", dir);
}

static void cmd_glossary(void)
{
    heading("GLOSSARY");
    const char *terms[][2] = {
        {"Graph G = (V, E)", "a set of vertices V and a set of edges E joining pairs of them"},
        {"Vertex", "here: a bus stop"},
        {"Edge", "here: a road segment some bus drives between two consecutive stops"},
        {"Weight w(u,v)", "estimated road km = haversine distance x 1.3"},
        {"Degree", "number of edges at a vertex (how many stops are one ride away)"},
        {"Handshake lemma", "sum of all degrees = 2|E|, so the number of odd-degree vertices is even"},
        {"Path", "a sequence of distinct vertices, each joined to the next by an edge"},
        {"Connected", "every pair of vertices is joined by some path"},
        {"Component", "a largest connected piece of the graph"},
        {"Transitive closure", "R* = R u R^2 u ... ; 'u can reach v'. Warshall computes it in O(n^3)"},
        {"Cut vertex", "a vertex whose removal increases the number of components"},
        {"Bridge", "an edge whose removal increases the number of components"},
        {"Dijkstra", "shortest paths when no weight is negative; settles the closest stop each step"},
        {"BFS", "breadth-first search; visits stops in order of hop count"},
        {"Eccentricity", "distance from a vertex to the vertex farthest from it"},
        {"Radius / diameter", "smallest / largest eccentricity"},
        {"Tree", "a connected graph with no cycle; n vertices means n - 1 edges"},
        {"Spanning tree", "a tree that contains every vertex of the graph"},
        {"MST", "minimum spanning tree: the spanning tree with the least total weight"},
        {"Cut property", "the lightest edge crossing any cut belongs to some MST"},
        {"Union-find", "data structure that tells if two vertices are already in one tree"},
        {"Cyclomatic number", "|E| - |V| + 1: edges outside a spanning tree, one cycle each"},
    };
    for (size_t i = 0; i < sizeof terms / sizeof terms[0]; i++)
        printf("  %s%-20s%s %s\n", C_BLD, terms[i][0], C_RST, terms[i][1]);
}

static void cmd_demo(const Graph *g)
{
    cmd_summary(g);
    cmd_connectivity(g);
    cmd_path(g, stop_index(g, "MR10"), stop_index(g, "BSD"), 0);
    cmd_mst(g, 0);
    cmd_close(g, stop_index(g, "JTB"));
}

/* ================================================================ menu */
static void menu(const Graph *g)
{
    char a[NAME_LEN], b[NAME_LEN];
    for (;;) {
        printf("\n%sDhaka Bus Network - CSE 173 Group 5%s    (%d stops, %d routes)\n", C_BLD, C_RST, g->n, g->nroutes);
        printf("  1) Graph summary              6) List all stops\n");
        printf("  2) Connectivity analysis      7) Dijkstra step by step\n");
        printf("  3) Shortest route A -> B      8) Kruskal step by step\n");
        printf("  4) Minimum spanning tree      9) Export Graphviz pictures\n");
        printf("  5) What if a stop is closed? 10) Glossary\n");
        printf("  0) Exit\n");
        int choice;
        if (!read_int("Choose: ", 0, 10, &choice)) return;
        int x, y;
        switch (choice) {
        case 0: return;
        case 1: cmd_summary(g); break;
        case 2: cmd_connectivity(g); break;
        case 3:
        case 7:
            if (!read_line("From stop: ", a, sizeof a) || !read_line("To stop: ", b, sizeof b)) return;
            if ((x = resolve(g, a)) >= 0 && (y = resolve(g, b)) >= 0) cmd_path(g, x, y, choice == 7);
            break;
        case 4: cmd_mst(g, 0); break;
        case 8: cmd_mst(g, 1); break;
        case 5:
            if (!read_line("Stop to close: ", a, sizeof a)) return;
            if ((x = resolve(g, a)) >= 0) cmd_close(g, x);
            break;
        case 6: cmd_stops(g); break;
        case 9: cmd_dot(g, "."); break;
        case 10: cmd_glossary(); break;
        }
        pause_enter();
    }
}

/* ================================================================ main */
static int load(Graph *g, const char *dir, const char *argv0)
{
    char err[256], alt[512];
    if (graph_load(g, dir, err, sizeof err) == 0) return 0;
    /* also try the data folder next to the program itself */
    const char *slash = strrchr(argv0, '/');
    if (slash && strcmp(dir, "data") == 0) {
        snprintf(alt, sizeof alt, "%.*s/data", (int)(slash - argv0), argv0);
        if (graph_load(g, alt, err, sizeof err) == 0) return 0;
    }
    fprintf(stderr, "Could not load the bus data: %s\n", err);
    return -1;
}

int main(int argc, char *argv[])
{
    const char *data_dir = "data";
    const char *args[8];
    int nargs = 0, demo = 0, test = 0, trace = 0;

    if (!isatty(STDOUT_FILENO)) colors_off();
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--no-color") == 0) colors_off();
        else if (strcmp(argv[i], "--demo") == 0 || strcmp(argv[i], "demo") == 0) demo = 1;
        else if (strcmp(argv[i], "--test") == 0 || strcmp(argv[i], "test") == 0) test = 1;
        else if (strcmp(argv[i], "--trace") == 0) trace = 1;
        else if (strcmp(argv[i], "--data") == 0 && i + 1 < argc) data_dir = argv[++i];
        else if (strcmp(argv[i], "--help") == 0 || strcmp(argv[i], "-h") == 0) {
            printf("usage: %s [summary|connectivity|path A B|mst|close S|stops|dot [dir]|glossary]\n"
                   "          [--demo] [--test] [--trace] [--no-color] [--data DIR]\n", argv[0]);
            return 0;
        } else if (nargs < 8) args[nargs++] = argv[i];
    }

    Graph *g = graph_new();
    if (load(g, data_dir, argv[0]) != 0) return 1;
    int status = 0;

    if (test) {
        int total, ok;
        heading("SELF TESTS");
        ok = run_tests(g, 0, &total);
        status = ok == total ? 0 : 1;
    } else if (demo) {
        cmd_demo(g);
    } else if (nargs == 0) {
        menu(g);
    } else if (strcmp(args[0], "summary") == 0) {
        cmd_summary(g);
    } else if (strcmp(args[0], "connectivity") == 0) {
        cmd_connectivity(g);
    } else if (strcmp(args[0], "path") == 0 && nargs == 3) {
        int a = resolve(g, args[1]), b = resolve(g, args[2]);
        if (a >= 0 && b >= 0) cmd_path(g, a, b, trace);
        else status = 1;
    } else if (strcmp(args[0], "mst") == 0) {
        cmd_mst(g, trace);
    } else if (strcmp(args[0], "close") == 0 && nargs == 2) {
        int v = resolve(g, args[1]);
        if (v >= 0) cmd_close(g, v);
        else status = 1;
    } else if (strcmp(args[0], "stops") == 0) {
        cmd_stops(g);
    } else if (strcmp(args[0], "dot") == 0) {
        cmd_dot(g, nargs > 1 ? args[1] : ".");
    } else if (strcmp(args[0], "glossary") == 0) {
        cmd_glossary();
    } else if (strcmp(args[0], "results") == 0) {       /* used by support/docs to build the report */
        int total, ok = run_tests(g, 1, &total);
        export_results(g, ok, total);
    } else {
        fprintf(stderr, "Unknown command. Try: %s --help\n", argv[0]);
        status = 2;
    }
    graph_free(g);
    return status;
}
