/*
 * tests.h - built-in self tests  (./busnet --test)
 */
#ifndef TESTS_H
#define TESTS_H

#include "graph.h"

/* Runs every check on g (and on small hand-made graphs). Prints a line per
 * test unless quiet. Returns the number passed; *total gets the count. */
int run_tests(const Graph *g, int quiet, int *total);

#endif
