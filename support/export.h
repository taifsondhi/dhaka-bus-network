/*
 * export.h - Graphviz pictures and a plain-text results file
 */
#ifndef EXPORT_H
#define EXPORT_H

#include "graph.h"

/* Writes network.dot, path.dot (src -> dst), mst.dot and critical.dot into
 * dir. Draw them with:  neato -n -Tpng network.dot -o network.png
 * Returns the number of files written. */
int export_dot(const Graph *g, const char *dir, int src, int dst);

/* Every number the report and slides use, one record per line, tab separated.
 * Writes to stdout. */
void export_results(const Graph *g, int tests_passed, int tests_total);

#endif
