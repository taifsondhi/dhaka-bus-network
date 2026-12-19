/*
 * connectivity.c - is the network connected, and where can it break?
 */
#include <stdlib.h>
#include <string.h>

#include "connectivity.h"

int bfs_order(const Graph *g, int src, int *order)
{
    int seen[MAX_STOPS] = {0};
    int head = 0, tail = 0;
    if (!is_open(g, src)) return 0;
    seen[src] = 1;
    order[tail++] = src;                  /* order[] doubles as the queue */
    while (head < tail) {
        int u = order[head++];
        for (int k = 0; k < g->deg[u]; k++) {
            int v = g->nbr[u][k];
            if (!seen[v] && has_edge(g, u, v)) {
                seen[v] = 1;
                order[tail++] = v;
            }
        }
    }
    return tail;
}

int dfs_order(const Graph *g, int src, int *order)
{
    int seen[MAX_STOPS] = {0};
    int stack[MAX_STOPS * MAX_STOPS];
    int top = 0, cnt = 0;
    if (!is_open(g, src)) return 0;
    stack[top++] = src;
    while (top > 0) {
        int u = stack[--top];
        if (seen[u]) continue;
        seen[u] = 1;
        order[cnt++] = u;
        for (int k = g->deg[u] - 1; k >= 0; k--) {   /* reverse so the smallest pops first */
            int v = g->nbr[u][k];
            if (!seen[v] && has_edge(g, u, v)) stack[top++] = v;
        }
    }
    return cnt;
}

int components(const Graph *g, int *comp, int *size)
{
    int order[MAX_STOPS];
    int raw[MAX_STOPS], rawsize[MAX_STOPS], nc = 0;
    for (int v = 0; v < g->n; v++) raw[v] = -1;
    for (int s = 0; s < g->n; s++) {
        if (raw[s] != -1 || !is_open(g, s)) continue;
        int cnt = bfs_order(g, s, order);
        for (int i = 0; i < cnt; i++) raw[order[i]] = nc;
        rawsize[nc++] = cnt;
    }
    /* renumber so that component 0 is the largest (ties: first found) */
    int rank[MAX_STOPS], used[MAX_STOPS] = {0};
    for (int r = 0; r < nc; r++) {
        int best = -1;
        for (int c = 0; c < nc; c++)
            if (!used[c] && (best < 0 || rawsize[c] > rawsize[best])) best = c;
        used[best] = 1;
        rank[best] = r;
        if (size) size[r] = rawsize[best];
    }
    for (int v = 0; v < g->n; v++) comp[v] = raw[v] < 0 ? -1 : rank[raw[v]];
    return nc;
}

int is_connected(const Graph *g)
{
    int comp[MAX_STOPS];
    return components(g, comp, NULL) <= 1;
}

int warshall(const Graph *g, unsigned char R[MAX_STOPS][MAX_STOPS])
{
    int n = g->n;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++)
            R[i][j] = (unsigned char)has_edge(g, i, j);
    /* after round k: R[i][j] = 1 iff some path i..j uses only stops 0..k inside */
    for (int k = 0; k < n; k++)
        for (int i = 0; i < n; i++)
            if (R[i][k])
                for (int j = 0; j < n; j++)
                    if (R[k][j]) R[i][j] = 1;
    int ones = 0;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) ones += R[i][j];
    return ones;
}

/* ------------------------------------------------------------- Tarjan */
typedef struct {
    const Graph *g;
    int disc[MAX_STOPS], low[MAX_STOPS], parent[MAX_STOPS];
    int timer;
    int *is_cut;
    Edge *bridges;
    int nbridges;
} TarjanState;

static void tarjan_visit(TarjanState *st, int u)
{
    const Graph *g = st->g;
    int children = 0;
    st->disc[u] = st->low[u] = st->timer++;
    for (int k = 0; k < g->deg[u]; k++) {
        int v = g->nbr[u][k];
        if (!has_edge(g, u, v)) continue;
        if (st->disc[v] == -1) {                     /* tree edge */
            st->parent[v] = u;
            children++;
            tarjan_visit(st, v);
            if (st->low[v] < st->low[u]) st->low[u] = st->low[v];
            /* nothing under v can climb above u without passing through u */
            if (st->parent[u] != -1 && st->low[v] >= st->disc[u]) st->is_cut[u] = 1;
            /* nothing under v can even reach u by another way */
            if (st->low[v] > st->disc[u]) {
                Edge *e = &st->bridges[st->nbridges++];
                e->u = u < v ? u : v;
                e->v = u < v ? v : u;
                e->w = g->w[u][v];
            }
        } else if (v != st->parent[u]) {             /* back edge */
            if (st->disc[v] < st->low[u]) st->low[u] = st->disc[v];
        }
    }
    if (st->parent[u] == -1 && children >= 2) st->is_cut[u] = 1;   /* root rule */
}

static int cmp_edge_uv(const void *a, const void *b)
{
    const Edge *x = a, *y = b;
    if (x->u != y->u) return x->u - y->u;
    return x->v - y->v;
}

int cut_vertices_and_bridges(const Graph *g, int *is_cut, Edge *bridges, int *nbridges)
{
    TarjanState *st = malloc(sizeof(TarjanState));
    st->g = g;
    st->timer = 0;
    st->is_cut = is_cut;
    st->bridges = bridges;
    st->nbridges = 0;
    for (int v = 0; v < g->n; v++) {
        st->disc[v] = -1;
        st->parent[v] = -1;
        is_cut[v] = 0;
    }
    for (int v = 0; v < g->n; v++)
        if (is_open(g, v) && st->disc[v] == -1) tarjan_visit(st, v);
    *nbridges = st->nbridges;
    qsort(bridges, *nbridges, sizeof(Edge), cmp_edge_uv);
    free(st);
    int c = 0;
    for (int v = 0; v < g->n; v++) c += is_cut[v];
    return c;
}

int close_stop(const Graph *g, int v, int *stranded, int *nstranded)
{
    Graph *h = graph_copy(g);
    int comp[MAX_STOPS];
    h->closed[v] = 1;
    int nc = components(h, comp, NULL);
    *nstranded = 0;
    for (int u = 0; u < g->n; u++)
        if (comp[u] > 0) stranded[(*nstranded)++] = u;
    graph_free(h);
    return nc;
}
