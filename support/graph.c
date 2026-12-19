/*
 * graph.c - building the graph from the two CSV files
 */
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "graph.h"

#define PI 3.14159265358979323846

Graph *graph_new(void)
{
    Graph *g = calloc(1, sizeof(Graph));
    if (!g) {
        fprintf(stderr, "Out of memory\n");
        exit(1);
    }
    return g;
}

void graph_free(Graph *g) { free(g); }

Graph *graph_copy(const Graph *g)
{
    Graph *h = graph_new();
    memcpy(h, g, sizeof(Graph));
    return h;
}

double haversine_km(double lat1, double lon1, double lat2, double lon2)
{
    double p1 = lat1 * PI / 180.0, p2 = lat2 * PI / 180.0;
    double dp = (lat2 - lat1) * PI / 180.0;
    double dl = (lon2 - lon1) * PI / 180.0;
    double a = sin(dp / 2) * sin(dp / 2) + cos(p1) * cos(p2) * sin(dl / 2) * sin(dl / 2);
    return 2.0 * EARTH_RADIUS_KM * asin(sqrt(a));
}

/* road distance estimate, rounded to metres */
double stop_distance(const Graph *g, int u, int v)
{
    const Stop *a = &g->stops[u], *b = &g->stops[v];
    double km = haversine_km(a->lat, a->lon, b->lat, b->lon) * ROAD_DETOUR_FACTOR;
    return round(km * 1000.0) / 1000.0;
}

static void insert_sorted(int *list, int *len, int x)
{
    int i = *len;
    while (i > 0 && list[i - 1] > x) {
        list[i] = list[i - 1];
        i--;
    }
    list[i] = x;
    (*len)++;
}

void add_edge(Graph *g, int u, int v, double w, int route)
{
    if (u == v) return;                       /* simple graph: no loops */
    if (g->w[u][v] == 0) {                    /* new edge */
        insert_sorted(g->nbr[u], &g->deg[u], v);
        insert_sorted(g->nbr[v], &g->deg[v], u);
    }
    g->w[u][v] = g->w[v][u] = w;
    if (route >= 0) {
        g->on_route[u][v] |= 1ULL << route;
        g->on_route[v][u] |= 1ULL << route;
    }
}

int has_edge(const Graph *g, int u, int v)
{
    return g->w[u][v] > 0 && !g->closed[u] && !g->closed[v];
}

int is_open(const Graph *g, int v) { return !g->closed[v]; }

int edge_count(const Graph *g)
{
    int m = 0;
    for (int u = 0; u < g->n; u++)
        for (int v = u + 1; v < g->n; v++)
            if (has_edge(g, u, v)) m++;
    return m;
}

int list_edges(const Graph *g, Edge *out)
{
    int m = 0;
    for (int u = 0; u < g->n; u++)
        for (int v = u + 1; v < g->n; v++)
            if (has_edge(g, u, v)) {
                out[m].u = u;
                out[m].v = v;
                out[m].w = g->w[u][v];
                m++;
            }
    return m;
}

double total_length(const Graph *g)
{
    double s = 0;
    for (int u = 0; u < g->n; u++)
        for (int v = u + 1; v < g->n; v++)
            if (has_edge(g, u, v)) s += g->w[u][v];
    return s;
}

int stop_index(const Graph *g, const char *id)
{
    for (int i = 0; i < g->n; i++)
        if (strcmp(g->stops[i].id, id) == 0) return i;
    return -1;
}

/* ---------------------------------------------------------------- strings */
static void trim(char *s)
{
    char *p = s;
    while (*p && isspace((unsigned char)*p)) p++;
    memmove(s, p, strlen(p) + 1);
    size_t n = strlen(s);
    while (n > 0 && isspace((unsigned char)s[n - 1])) s[--n] = '\0';
}

static void lower(const char *in, char *out, int len)
{
    int i = 0;
    for (; in[i] && i < len - 1; i++) out[i] = (char)tolower((unsigned char)in[i]);
    out[i] = '\0';
}

/* Accepts a stop id ("MR10"), a full name ("Mirpur 10"), or a part of a name
 * that matches exactly one stop ("bashun"). Case does not matter. */
int find_stop(const Graph *g, const char *text)
{
    char t[NAME_LEN], name[NAME_LEN], id[ID_LEN];
    char tmp[NAME_LEN];
    strncpy(tmp, text, NAME_LEN - 1);
    tmp[NAME_LEN - 1] = '\0';
    trim(tmp);
    lower(tmp, t, NAME_LEN);
    if (t[0] == '\0') return -1;

    for (int i = 0; i < g->n; i++) {
        lower(g->stops[i].id, id, ID_LEN);
        if (strcmp(id, t) == 0) return i;
    }
    for (int i = 0; i < g->n; i++) {
        lower(g->stops[i].name, name, NAME_LEN);
        if (strcmp(name, t) == 0) return i;
    }
    int found = -1, count = 0;
    for (int i = 0; i < g->n; i++) {
        lower(g->stops[i].name, name, NAME_LEN);
        if (strncmp(name, t, strlen(t)) == 0) { found = i; count++; }
    }
    if (count == 1) return found;
    found = -1;
    count = 0;
    for (int i = 0; i < g->n; i++) {
        lower(g->stops[i].name, name, NAME_LEN);
        if (strstr(name, t)) { found = i; count++; }
    }
    return count == 1 ? found : -1;
}

const char *short_name(const Graph *g, int v, char *buf, int buflen)
{
    strncpy(buf, g->stops[v].name, buflen - 1);
    buf[buflen - 1] = '\0';
    char *p = strstr(buf, " (");
    if (p) *p = '\0';
    return buf;
}

/* ------------------------------------------------------------------ CSV */
/* Splits a line on commas (our files have no quoted fields). */
static int split_csv(char *line, char **fields, int maxf)
{
    int n = 0;
    char *p = line;
    while (n < maxf) {
        fields[n++] = p;
        char *c = strchr(p, ',');
        if (!c) break;
        *c = '\0';
        p = c + 1;
    }
    for (int i = 0; i < n; i++) trim(fields[i]);
    return n;
}

static int cmp_stop_id(const void *a, const void *b)
{
    return strcmp(((const Stop *)a)->id, ((const Stop *)b)->id);
}

static FILE *open_in(const char *dir, const char *file, char *err, int errlen)
{
    char path[512];
    snprintf(path, sizeof path, "%s/%s", dir, file);
    FILE *f = fopen(path, "r");
    if (!f) snprintf(err, errlen, "cannot open %s", path);
    return f;
}

int graph_load(Graph *g, const char *dir, char *err, int errlen)
{
    char line[1024];
    char *f[8];
    memset(g, 0, sizeof(Graph));

    /* --- stops --- */
    FILE *fp = open_in(dir, "stops.csv", err, errlen);
    if (!fp) return -1;
    int lineno = 0;
    while (fgets(line, sizeof line, fp)) {
        lineno++;
        if (lineno == 1) continue;                     /* header */
        trim(line);
        if (line[0] == '\0') continue;
        int nf = split_csv(line, f, 8);
        if (nf < 4) {
            snprintf(err, errlen, "stops.csv line %d: expected id,name,lat,lon,area", lineno);
            fclose(fp);
            return -1;
        }
        if (g->n == MAX_STOPS) {
            snprintf(err, errlen, "too many stops (max %d)", MAX_STOPS);
            fclose(fp);
            return -1;
        }
        Stop *s = &g->stops[g->n++];
        snprintf(s->id, ID_LEN, "%s", f[0]);
        snprintf(s->name, NAME_LEN, "%s", f[1]);
        s->lat = atof(f[2]);
        s->lon = atof(f[3]);
        snprintf(s->area, NAME_LEN, "%s", nf > 4 ? f[4] : "");
    }
    fclose(fp);
    /* keep stops sorted by id so every run lists them in the same order */
    qsort(g->stops, g->n, sizeof(Stop), cmp_stop_id);
    for (int i = 1; i < g->n; i++)
        if (strcmp(g->stops[i - 1].id, g->stops[i].id) == 0) {
            snprintf(err, errlen, "duplicate stop id %s", g->stops[i].id);
            return -1;
        }

    /* --- routes --- */
    fp = open_in(dir, "routes.csv", err, errlen);
    if (!fp) return -1;
    lineno = 0;
    while (fgets(line, sizeof line, fp)) {
        lineno++;
        if (lineno == 1) continue;
        trim(line);
        if (line[0] == '\0') continue;
        int nf = split_csv(line, f, 3);
        if (nf < 3) {
            snprintf(err, errlen, "routes.csv line %d: expected route_id,route_name,stops", lineno);
            fclose(fp);
            return -1;
        }
        if (g->nroutes == MAX_ROUTES) {
            snprintf(err, errlen, "too many routes (max %d)", MAX_ROUTES);
            fclose(fp);
            return -1;
        }
        Route *r = &g->routes[g->nroutes];
        snprintf(r->id, ID_LEN, "%s", f[0]);
        snprintf(r->name, ROUTE_NAME_LEN, "%s", f[1]);
        r->len = 0;
        char *tok = strtok(f[2], ";");
        while (tok) {
            trim(tok);
            if (*tok) {
                int idx = stop_index(g, tok);
                if (idx < 0) {
                    snprintf(err, errlen, "route %s uses unknown stop %s", r->id, tok);
                    fclose(fp);
                    return -1;
                }
                if (r->len == MAX_ROUTE_LEN) {
                    snprintf(err, errlen, "route %s is too long", r->id);
                    fclose(fp);
                    return -1;
                }
                r->stops[r->len++] = idx;
            }
            tok = strtok(NULL, ";");
        }
        for (int i = 0; i + 1 < r->len; i++) {
            int u = r->stops[i], v = r->stops[i + 1];
            add_edge(g, u, v, stop_distance(g, u, v), g->nroutes);
        }
        g->nroutes++;
    }
    fclose(fp);
    return 0;
}
