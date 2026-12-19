/*
 * shortest_path.h - "what is the best way from A to B?"
 *
 *   dijkstra          fewest kilometres (non-negative weights)
 *   bfs_path          fewest stops (every edge counts as 1)
 *   fewest_transfers  fewest bus changes, then fewest stops
 *   floyd_warshall    all pairs at once (radius, diameter, averages)
 */
#ifndef SHORTEST_PATH_H
#define SHORTEST_PATH_H

#include <stdio.h>
#include "graph.h"

#define MAX_LEGS 16

typedef struct {
    int route;                    /* route index */
    int len;                      /* number of stops on this leg */
    int stops[MAX_ROUTE_LEN];
} Leg;

typedef struct {
    int nlegs;
    int transfers;                /* nlegs - 1, or -1 if unreachable */
    Leg legs[MAX_LEGS];
} TripPlan;

/* Single-source Dijkstra. dist[v] = INF if unreachable, prev[v] = -1 at the
 * source. If trace is not NULL every settled stop is printed to it. */
void   dijkstra(const Graph *g, int src, double *dist, int *prev, FILE *trace);

/* Path src -> dst. Return the length (km or hops); path/len get the stops.
 * Return INF / -1 when dst cannot be reached. */
double shortest_path(const Graph *g, int src, int dst, int *path, int *len);
int    bfs_path(const Graph *g, int src, int dst, int *path, int *len);
double path_km(const Graph *g, const int *path, int len);

int    fewest_transfers(const Graph *g, int src, int dst, TripPlan *plan);

void   floyd_warshall(const Graph *g, double D[MAX_STOPS][MAX_STOPS]);

typedef struct {
    double ecc[MAX_STOPS];
    double radius, diameter, avg_km;
    int    centre[MAX_STOPS], ncentre;
    int    periphery[MAX_STOPS], nperiphery;
} DistanceStats;

void   distance_stats(const Graph *g, DistanceStats *s);

#endif
