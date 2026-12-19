/*
 * spanning_tree.h - minimum spanning tree (Kruskal, Prim)
 *
 * A spanning tree joins all n stops with exactly n - 1 edges and no cycle.
 * The minimum one is the shortest "backbone" that keeps every stop reachable.
 */
#ifndef SPANNING_TREE_H
#define SPANNING_TREE_H

#include <stdio.h>
#include "graph.h"

typedef struct {
    int parent[MAX_STOPS];
    int rank[MAX_STOPS];
} DisjointSet;

void   ds_init(DisjointSet *ds, int n);
int    ds_find(DisjointSet *ds, int x);
int    ds_union(DisjointSet *ds, int a, int b);   /* 0 if already in one set */

/* Both return the total weight; tree[] gets the chosen edges, *m their count.
 * kruskal() also reports how many edges it rejected because of a cycle. */
double kruskal(const Graph *g, Edge *tree, int *m, int *rejected, FILE *trace);
double prim(const Graph *g, int root, Edge *tree, int *m);

/* n - 1 edges, no cycle, one piece */
int    is_spanning_tree(const Graph *g, const Edge *tree, int m);

#endif
