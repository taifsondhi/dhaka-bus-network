/*
 * spanning_tree.c
 *
 * Both algorithms are correct because of the cut property: for any split of
 * the stops into two groups, the lightest edge crossing the split belongs to
 * some minimum spanning tree.
 */
#include <math.h>
#include <stdlib.h>

#include "spanning_tree.h"

void ds_init(DisjointSet *ds, int n)
{
    for (int i = 0; i < n; i++) {
        ds->parent[i] = i;
        ds->rank[i] = 0;
    }
}

int ds_find(DisjointSet *ds, int x)
{
    int root = x;
    while (ds->parent[root] != root) root = ds->parent[root];
    while (ds->parent[x] != root) {              /* path compression */
        int next = ds->parent[x];
        ds->parent[x] = root;
        x = next;
    }
    return root;
}

int ds_union(DisjointSet *ds, int a, int b)
{
    int ra = ds_find(ds, a), rb = ds_find(ds, b);
    if (ra == rb) return 0;
    if (ds->rank[ra] < ds->rank[rb]) {           /* union by rank */
        int t = ra;
        ra = rb;
        rb = t;
    }
    ds->parent[rb] = ra;
    if (ds->rank[ra] == ds->rank[rb]) ds->rank[ra]++;
    return 1;
}

static int cmp_edge_weight(const void *a, const void *b)
{
    const Edge *x = a, *y = b;
    if (x->w < y->w) return -1;
    if (x->w > y->w) return 1;
    if (x->u != y->u) return x->u - y->u;
    return x->v - y->v;
}

static int open_count(const Graph *g)
{
    int c = 0;
    for (int v = 0; v < g->n; v++) c += is_open(g, v);
    return c;
}

/* Kruskal: take edges from lightest to heaviest and keep an edge only if it
 * joins two different trees. On a disconnected graph this gives a minimum
 * spanning forest. */
double kruskal(const Graph *g, Edge *tree, int *m, int *rejected, FILE *trace)
{
    static Edge e[MAX_STOPS * MAX_STOPS / 2];
    char a[NAME_LEN], b[NAME_LEN];
    int ne = list_edges(g, e);
    DisjointSet ds;
    double total = 0;
    int target = open_count(g) - 1;

    qsort(e, ne, sizeof(Edge), cmp_edge_weight);
    ds_init(&ds, g->n);
    *m = 0;
    if (rejected) *rejected = 0;
    for (int i = 0; i < ne; i++) {
        int ok = ds_union(&ds, e[i].u, e[i].v);
        if (trace)
            fprintf(trace, "  %3d  %-18s -- %-18s %5.2f km   %s\n", i + 1,
                    short_name(g, e[i].u, a, NAME_LEN), short_name(g, e[i].v, b, NAME_LEN),
                    e[i].w, ok ? "accept" : "reject (would make a cycle)");
        if (ok) {
            tree[(*m)++] = e[i];
            total += e[i].w;
        } else if (rejected) {
            (*rejected)++;
        }
        if (*m == target && !trace && !rejected) break;
    }
    return round(total * 1000.0) / 1000.0;
}

/* Prim: grow one tree from root, always adding the cheapest edge that leaves
 * it. key[v] = cheapest known edge from the tree to v. O(n^2). */
double prim(const Graph *g, int root, Edge *tree, int *m)
{
    int in[MAX_STOPS] = {0}, from[MAX_STOPS];
    double key[MAX_STOPS], total = 0;
    for (int v = 0; v < g->n; v++) {
        key[v] = INF;
        from[v] = -1;
    }
    key[root] = 0;
    *m = 0;
    for (;;) {
        int u = -1;
        for (int v = 0; v < g->n; v++)
            if (!in[v] && is_open(g, v) && key[v] < INF && (u < 0 || key[v] < key[u])) u = v;
        if (u < 0) break;
        in[u] = 1;
        if (from[u] >= 0) {
            Edge *t = &tree[(*m)++];
            t->u = from[u] < u ? from[u] : u;
            t->v = from[u] < u ? u : from[u];
            t->w = g->w[u][from[u]];
            total += t->w;
        }
        for (int k = 0; k < g->deg[u]; k++) {
            int v = g->nbr[u][k];
            if (!in[v] && has_edge(g, u, v) && g->w[u][v] < key[v]) {
                key[v] = g->w[u][v];
                from[v] = u;
            }
        }
    }
    return round(total * 1000.0) / 1000.0;
}

int is_spanning_tree(const Graph *g, const Edge *tree, int m)
{
    DisjointSet ds;
    int n = open_count(g);
    if (m != n - 1) return 0;
    ds_init(&ds, g->n);
    for (int i = 0; i < m; i++) {
        if (!has_edge(g, tree[i].u, tree[i].v)) return 0;
        if (!ds_union(&ds, tree[i].u, tree[i].v)) return 0;   /* cycle */
    }
    int root = -1;
    for (int v = 0; v < g->n; v++) {
        if (!is_open(g, v)) continue;
        if (root < 0) root = ds_find(&ds, v);
        else if (ds_find(&ds, v) != root) return 0;
    }
    return 1;
}
