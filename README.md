<div align="center">

# Dhaka Bus Network as a Graph

*Dhaka's bus routes form a graph whether anyone draws it or not.*

![Language](https://img.shields.io/badge/language-C99-00599C?style=flat-square&logo=c&logoColor=white)
![Tests](https://img.shields.io/badge/self--tests-16%2F16%20passing-2ea44f?style=flat-square)
![Course](https://img.shields.io/badge/CSE%20173-Discrete%20Mathematics-6f42c1?style=flat-square)
![University](https://img.shields.io/badge/North%20South%20University-Group%205-0B5ED7?style=flat-square)

**CSE 173 (Discrete Mathematics) · Section 4 · Group 5 · North South University**

| Member | Student ID |
|---|---|
| M.A Taif Sondhi | 2211630042 |
| Ananna Afrin Borsa | 2312514042 |
| Arjun Bordhan | 2412974643 |
| Farhan Labib | 2323799647 |

</div>

---

## The problem

> Dhaka's bus routes form a graph whether anyone draws it or not. Model the network and compute its connectivity, shortest paths and a spanning tree. *(assigned problem #10)*

Dhaka has no official bus map. People find out which bus to take by asking around. We wrote 18 bus routes down as a graph:

- every **bus stop** is a **vertex** (63)
- two stops are joined by an **edge** when some bus goes straight from one to the other (94)
- the **weight** of an edge is the road distance in km, estimated as the GPS straight-line (haversine) distance × 1.3

![The modelled network](others/figures/network.png)

## What the program answers

| Question | Graph idea | Algorithm (written from scratch in C) |
|---|---|---|
| Can I get from A to B at all? | connectivity, components | BFS, DFS, Warshall's transitive closure |
| Which stop or road, if closed, cuts the city in two? | cut vertices, bridges | Tarjan's low-link DFS |
| What is the best way from A to B? | shortest paths | Dijkstra (fewest km), BFS (fewest stops), Dijkstra on a (stop, route) state graph (fewest bus changes) |
| How far apart are the ends of the network? | eccentricity, radius, diameter | Floyd–Warshall |
| What is the shortest set of roads that keeps every stop connected? | minimum spanning tree | Kruskal (with union–find) and Prim |

## Results

- **Connected:** Warshall's closure marks all 3969 ordered pairs of stops as reachable.
- **Weak points:** 5 cut vertices and 4 bridges. Closing **Airport** cuts off 5 northern stops (Uttara and Tongi).
- **Mirpur 10 → NSU (Bashundhara):** 11.46 km over 5 stops. With the fewest bus changes it takes **1 change**: R07 to Airport, then R01.
- **Bus changes overall:** any stop can be reached from any other with **at most 2 changes**, and 40.1% of pairs need none.
- **Minimum spanning tree:** 88.27 km keeps every stop connected. That is only **50.8%** of the network. The other 32 segments are redundant links (|E| − |V| + 1).

| Shortest path | Minimum spanning tree | Critical stops |
|---|---|---|
| ![](others/figures/path_MR10_BSD.png) | ![](others/figures/mst.png) | ![](others/figures/critical.png) |

## Quick start

You only need a C compiler.

```bash
git clone https://github.com/taifsondhi/dhaka-bus-network.git
cd dhaka-bus-network
gcc -std=c99 -Wall -Wextra -O2 -o busnet main.c support/*.c -lm
./busnet
```

On Windows, MinGW works with the same command; then run `busnet.exe`.

### Commands

```text
./busnet                              interactive menu
./busnet summary                      |V|, |E|, degrees, handshake lemma
./busnet connectivity                 components, cut vertices, bridges, radius, diameter
./busnet path "Mirpur 10" Bashundhara three kinds of shortest route
./busnet path Gabtoli Motijheel --trace     ...and watch Dijkstra work step by step
./busnet mst                          Kruskal and Prim
./busnet mst --trace                  Kruskal accepting / rejecting every edge
./busnet close Airport                what happens if a stop is closed?
./busnet stops                        list every stop and its code
./busnet dot pictures                 write Graphviz files into ./pictures
./busnet glossary                     every term explained
./busnet --demo                       run everything once
./busnet --test                       16 built-in self-tests
```

Add `--no-color` if your terminal shows strange characters. You can type a stop by its code (`MR10`) or by any part of its name that matches only one stop (`bashun`).

<details>
<summary><b>The menu</b></summary>

```text
Dhaka Bus Network - CSE 173 Group 5    (63 stops, 18 routes)
  1) Graph summary              6) List all stops
  2) Connectivity analysis      7) Dijkstra step by step
  3) Shortest route A -> B      8) Kruskal step by step
  4) Minimum spanning tree      9) Export Graphviz pictures
  5) What if a stop is closed? 10) Glossary
  0) Exit
```

</details>

<details>
<summary><b>Sample run: Mirpur 10 to NSU</b></summary>

```text
======================================================================
 SHORTEST ROUTES: Mirpur 10  ->  Bashundhara (NSU Gate)
======================================================================
[1] Shortest distance (Dijkstra): 11.46 km, 5 stops
    Mirpur 10 -> Mirpur 14 -> Kochukhet -> Kakoli -> Kuril Bishwa Road -> Bashundhara (NSU Gate)
[2] Fewest stops (BFS): 5 stops, 11.46 km
    Mirpur 10 -> Mirpur 14 -> Kochukhet -> Kakoli -> Kuril Bishwa Road -> Bashundhara (NSU Gate)
[3] Fewest bus changes: 1 transfer(s)
    Take R07 (Gabtoli - Abdullahpur (via Mirpur)): Mirpur 10 -> Airport  [3 stops]
    Take R01 (Abdullahpur - Sadarghat (via Rampura)): Airport -> Bashundhara (NSU Gate)  [3 stops]
```

</details>

<details>
<summary><b>Sample trace: Dijkstra from Mirpur 10</b></summary>

```text
  step  1  settle Mirpur 10            d =   0.00 km   via (start)
  step  2  settle Mirpur 2             d =   1.21 km   via Mirpur 10
  step  3  settle Kazipara             d =   1.40 km   via Mirpur 10
  step  4  settle Mirpur 11            d =   1.62 km   via Mirpur 10
  step  5  settle Mirpur 1             d =   2.47 km   via Mirpur 2
```

The distances never go down from one step to the next. That is why Dijkstra is correct: once a stop is settled, no later path can reach it more cheaply.

</details>

## The maths, briefly

| Idea | Where it shows up |
|---|---|
| **Handshake lemma**: Σ deg(v) = 2\|E\| | an automatic data check: 188 = 2 × 94. There are 28 odd-degree stops, so there is no Euler circuit |
| **Transitive closure** R\* = R ∪ R² ∪ … | Warshall: `R[i][j] = R[i][j] \|\| (R[i][k] && R[k][j])`, with *k* as the outer loop |
| **Cut vertex / bridge** | Tarjan: child *c* of *u* with `low[c] >= disc[u]` makes *u* a cut vertex; `low[c] > disc[u]` makes *u–c* a bridge |
| **Dijkstra** | settle the closest unsettled stop, then relax its edges. It needs weights ≥ 0 |
| **Tree**: *n* vertices have *n* − 1 edges | the MST has 62 edges for 63 stops |
| **Cut property** | why Kruskal and Prim both give a minimum tree |
| **Cyclomatic number** \|E\| − \|V\| + 1 | Kruskal rejects exactly 32 edges, one for each cycle |

## How we know it's right

`./busnet --test` checks each fast algorithm against a slow, obviously correct method or a second algorithm:

```text
  [PASS]  Handshake lemma  - sum of degrees 188 = 2|E| = 188
  [PASS]  Warshall closure agrees with BFS components
  [PASS]  Tarjan cut vertices = brute force (close every stop)
  [PASS]  Tarjan bridges = brute force (delete every edge)
  [PASS]  Dijkstra = Floyd-Warshall for all pairs
  [PASS]  BFS fewest stops = unweighted Floyd-Warshall
  [PASS]  Kruskal and Prim give spanning trees of equal weight
  [PASS]  MST cycle property: no outside edge beats the tree path
  [PASS]  Kruskal rejects exactly the cyclomatic number of edges
  [PASS]  Transfer plans are unbroken rides on real routes
  [PASS]  Hand-worked example: A->E = 11 via C, B, D; MST = 11
  [PASS]  Disconnected graph: 2 components, B is a cut vertex, D unreachable
  ...
  16 of 16 tests passed
```

## Repository structure

```text
main.c                  menu, commands, --demo / --test / --trace
README.md
requirements.txt        what you need to build and run it
data/
  stops.csv             63 stops: code, name, latitude, longitude, area
  routes.csv            18 routes: the stops of each route, in order
support/
  graph.c / .h          the graph: CSV loader, haversine weights, stop lookup
  connectivity.c / .h   BFS, DFS, components, Warshall, Tarjan, closing a stop
  shortest_path.c / .h  Dijkstra, BFS, fewest transfers, Floyd-Warshall, radius/diameter
  spanning_tree.c / .h  union-find, Kruskal, Prim, spanning-tree check
  tests.c / .h          the 16 self-tests
  ui.c / .h             colours and safe keyboard input
  export.c / .h         Graphviz .dot pictures and the results file for the report
  group_info.json       course and member details used on the slides and reports
  report/               LaTeX sources of both reports (IEEE format)
  docs/                 scripts that build the slides, reports and video from ./busnet's output
others/
  final_presentation.pptx
  final_report.pdf      8 pages, IEEE double-column
  update_presentation.pptx
  update_report.pdf     2 pages, IEEE double-column
  demo_video.mp4        one-minute demo run
  figures/              pictures used in the reports and slides
```

<details>
<summary><b>Rebuilding the documents</b></summary>

The slides, reports and video are built from the program's own output (`./busnet results`), so they always match the code. You need Python 3 with `matplotlib` and `python-pptx`, plus Graphviz, Tectonic and ffmpeg.

```bash
python3 support/docs/results.py        # builds ./busnet and renders the figures
python3 support/docs/make_report.py    # both PDFs
python3 support/docs/make_slides.py    # both PPTX files
python3 support/docs/make_video.py     # demo video
```

</details>

## About the data

There is no official machine-readable dataset of Dhaka's bus routes, so we made `data/` ourselves.

- **Stops** are major, well-known stops. Their coordinates are approximate, within a few hundred metres.
- **Routes** are 18 representative corridors based on common services, such as Abdullahpur–Sadarghat via Rampura and Pallabi–Motijheel via Farmgate. They are simplified to major stops.

The results describe this model. To make it bigger, add rows to the two CSV files and run the program again; no code needs to change.

## Future work

- [ ] Travel time instead of distance, using real traffic or GPS data
- [ ] One-way roads and flyovers (a directed graph)
- [ ] The MRT line as a second layer
- [ ] Several best trips at once (fewest km *and* fewest changes)

## References

1. K. H. Rosen, *Discrete Mathematics and Its Applications*, 8th ed., McGraw-Hill, 2019.
2. T. H. Cormen et al., *Introduction to Algorithms*, 4th ed., MIT Press, 2022.
3. B. W. Kernighan and D. M. Ritchie, *The C Programming Language*, 2nd ed., Prentice Hall, 1988.
4. E. W. Dijkstra, "A note on two problems in connexion with graphs," *Numerische Mathematik*, 1959.
5. J. B. Kruskal, "On the shortest spanning subtree of a graph…," *Proc. AMS*, 1956.
6. R. C. Prim, "Shortest connection networks and some generalizations," *Bell Syst. Tech. J.*, 1957.
7. R. E. Tarjan, "Depth-first search and linear graph algorithms," *SIAM J. Comput.*, 1972.
8. S. Warshall, "A theorem on Boolean matrices," *J. ACM*, 1962.
9. Graphviz, graph drawing tools, https://graphviz.org
10. AI tool: Claude (Anthropic), used for help with code and documentation, as the course manual asks us to cite.
