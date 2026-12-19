# Dhaka Bus Network as a Graph

**CSE 173 (Discrete Mathematics), Section 10, Project Group 10, North South University**

| Member | Student ID |
|---|---|
| M.A Taif Sondhi | 2211630042 |
| Ananna Afrin Borsa | 2312514042 |

> *"Dhaka's bus routes form a graph whether anyone draws it or not. Model the network and compute its connectivity, shortest paths and a spanning tree."* (assigned problem #10)

![Dhaka bus network](others/figures/network.png)

## What it does

Dhaka's bus routes are written down here as an **undirected weighted graph**:

- **vertices** are bus stops (63)
- **edges** connect two stops that some route visits one after the other (94)
- **weights** are estimated road distances in km (haversine distance × 1.3 detour factor)

The project answers three questions about the network:

| Question | Graph concept | Algorithm (written from scratch) |
|---|---|---|
| Can I get from A to B at all? Where is the network fragile? | connectivity, components, cut vertices, bridges | BFS/DFS, Warshall's transitive closure, Tarjan's low-link DFS |
| What is the best way from A to B? | shortest paths | Dijkstra (fewest km), BFS (fewest stops), Dijkstra on a stop×route state graph (fewest bus changes), Floyd–Warshall (all pairs) |
| What is the cheapest backbone that keeps every stop connected? | minimum spanning tree | Kruskal (with union–find) and Prim |

## Key results

- The network is **connected**: Warshall's closure marks all 3969 ordered pairs as reachable.
- It has **5 cut vertices** and **4 bridges**. Closing **Airport** alone cuts off 5 northern stops (Uttara and Tongi).
- **Mirpur 10 → Bashundhara (NSU)**: 11.46 km over 5 stops, or 1 bus change (R07 then R01).
- Every pair of stops is reachable with **at most 2 bus changes**, and 40.1% of pairs need none.
- The **MST** keeps every stop connected using 88.27 km, which is **50.8%** of the network's road length. The other 32 segments are the redundant links (cyclomatic number |E| − |V| + 1).

| Shortest path | Minimum spanning tree | Critical stops |
|---|---|---|
| ![](others/figures/path_MR10_BSD.png) | ![](others/figures/mst.png) | ![](others/figures/critical.png) |

## How to run

You need Python 3.9 or newer.

```bash
pip install -r requirements.txt

python main.py                                  # interactive menu
python main.py summary                          # |V|, |E|, degrees, handshake lemma
python main.py connectivity                     # components, cut vertices, bridges, radius/diameter
python main.py path "Mirpur 10" Bashundhara     # shortest routes by km, stops and transfers
python main.py path Gabtoli Motijheel --plot    # also save a map of the path
python main.py mst --plot                       # Kruskal + Prim minimum spanning tree
python main.py close Airport                    # what happens if a stop is closed?
python main.py figures                          # regenerate every figure
python main.py demo                             # run everything once

python -m pytest support/                       # 11 tests, cross-checked against NetworkX
```

You can type a stop by its code (`MR10`) or by its name or part of it (`Mirpur 10`, `bashun`).

## Repository structure

```
main.py                 entry point: menu and command-line commands
README.md               this file
requirements.txt        matplotlib, networkx (tests only), pytest
data/
  stops.csv             63 stops: id, name, latitude, longitude, area
  routes.csv            18 routes: ordered list of stop ids
support/
  graph.py              BusGraph (adjacency list), CSV loader, haversine weights
  connectivity.py       BFS, DFS, components, Warshall closure, Tarjan cut vertices/bridges
  shortest_path.py      Dijkstra, BFS, fewest-transfers search, Floyd–Warshall, eccentricity
  spanning_tree.py      Kruskal + union–find, Prim, spanning-tree verifier
  visualize.py          map-style figures (matplotlib)
  test_algorithms.py    pytest suite: every algorithm checked against NetworkX
  group_info.json       course, section, group and member details used by the generators
  make_slides.py        builds both PPTX decks from live results
  make_video.py         builds the one-minute demo video
  report/               LaTeX sources (IEEE format) and the generator for both reports
others/
  final_presentation.pptx
  final_report.pdf      8 pages, IEEE double-column
  update_presentation.pptx
  update_report.pdf     2 pages, IEEE double-column
  demo_video.mp4        one-minute demo run
  figures/              PNG figures used in the reports and slides
```

To rebuild the documents after you change the data or the member details:

```bash
python main.py figures
python support/make_slides.py
python support/report/make_report.py all    # needs Tectonic (brew install tectonic)
python support/make_video.py                # needs ffmpeg
```

## About the data

There is no official machine-readable dataset of Dhaka's bus routes. We compiled `data/` for this project.

- **Stops** are major, well-known stops. Their coordinates are approximate, within a few hundred metres.
- **Routes** are 18 representative corridors based on commonly used services, such as Abdullahpur–Sadarghat via Rampura and Pallabi–Motijheel via Farmgate. They are simplified to their major stops and do not exactly copy any operator's timetable.

The results describe this model. Confirm them with complete data before using them for real planning. To extend the model, add rows to the two CSV files and re-run; nothing else needs to change.

## References

1. K. H. Rosen, *Discrete Mathematics and Its Applications*, 8th ed., McGraw-Hill, 2019.
2. T. H. Cormen et al., *Introduction to Algorithms*, 4th ed., MIT Press, 2022.
3. E. W. Dijkstra, "A note on two problems in connexion with graphs," *Numerische Mathematik*, 1959.
4. J. B. Kruskal, "On the shortest spanning subtree of a graph…," *Proc. AMS*, 1956.
5. R. C. Prim, "Shortest connection networks and some generalizations," *Bell Syst. Tech. J.*, 1957.
6. R. E. Tarjan, "Depth-first search and linear graph algorithms," *SIAM J. Comput.*, 1972.
7. S. Warshall, "A theorem on Boolean matrices," *J. ACM*, 1962.
8. A. Hagberg, D. Schult, P. Swart, "Exploring network structure… using NetworkX," SciPy 2008.
9. AI tool: Claude (Anthropic), used to help scaffold code and draft documentation. The group reviewed all of it.
