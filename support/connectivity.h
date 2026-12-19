/*
 * connectivity.h - BFS/DFS, components, Warshall closure, cut vertices, bridges
 */
#ifndef CONNECTIVITY_H
#define CONNECTIVITY_H

#include "graph.h"

/* BFS from src over open stops; fills order[], returns how many were reached. */
int  bfs_order(const Graph *g, int src, int *order);
int  dfs_order(const Graph *g, int src, int *order);

/* comp[v] = component number (largest component is 0); closed stops get -1.
 * size[c] = number of stops in component c. Returns the number of components. */
int  components(const Graph *g, int *comp, int *size);
int  is_connected(const Graph *g);

/* Transitive closure of the adjacency relation (Warshall). R[i][j] = 1 iff a
 * path of length >= 1 joins i and j. Returns the number of 1-entries. */
int  warshall(const Graph *g, unsigned char R[MAX_STOPS][MAX_STOPS]);

/* Tarjan's low-link DFS. is_cut[v] = 1 for cut vertices; bridges listed with
 * u < v. Returns the number of cut vertices; *nbridges gets the bridge count. */
int  cut_vertices_and_bridges(const Graph *g, int *is_cut, Edge *bridges, int *nbridges);

/* Close stop v and report the pieces: returns the number of components;
 * stranded[] gets the stops outside the largest piece. */
int  close_stop(const Graph *g, int v, int *stranded, int *nstranded);

#endif
