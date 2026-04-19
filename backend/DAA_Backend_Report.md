# DAA Backend Report: IARS Mumbai Routing (Python)

## 1. Project Context
This backend models emergency routing as a weighted graph problem and exposes APIs for:
- Graph queries (`/graph/*`)
- Shortest-path routing (`/route/dijkstra`, `/route/astar`, `/route/floyd-warshall`, `/route/compare`)
- Nearest reachable hospital (`/hospitals/nearest`)
- Dispatch lifecycle (`/dispatch`, `/dispatch/history`, `/dispatch/{id}/status`)
- Live updates through Socket.IO events (`dispatch:created`, `dispatch:status_updated`, `route:compare_result`).

## 2. Graph Abstraction
We represent Mumbai locations as graph `G = (V, E)`:
- `V`: hospitals + incident/station locations
- `E`: bidirectional weighted road links
- Routing weight: `distanceMeters`
- ETA metric: `baseTravelTimeSeconds`

### 2.1 Symbol Encoding Used in This Report
Hospitals are shown as blue alphabet symbols and incident locations as green numbers.

#### Hospitals
| Symbol | Node ID | Location |
| --- | --- | --- |
| <span style='color:#1f77b4'><b>A</b></span> | 1 | KEM Hospital, Parel |
| <span style='color:#1f77b4'><b>B</b></span> | 2 | Sion Hospital |
| <span style='color:#1f77b4'><b>C</b></span> | 3 | Nair Hospital |
| <span style='color:#1f77b4'><b>D</b></span> | 4 | Lilavati Hospital |
| <span style='color:#1f77b4'><b>E</b></span> | 5 | Cooper Hospital |

#### Incident Locations (Stations)
| Symbol | Node ID | Location |
| --- | --- | --- |
| <span style='color:#2ca02c'><b>1</b></span> | 6 | CSMT Station |
| <span style='color:#2ca02c'><b>2</b></span> | 7 | Dadar Station |
| <span style='color:#2ca02c'><b>3</b></span> | 8 | Bandra Station |
| <span style='color:#2ca02c'><b>4</b></span> | 9 | Andheri Station |
| <span style='color:#2ca02c'><b>5</b></span> | 10 | Kurla Station |
| <span style='color:#2ca02c'><b>6</b></span> | 11 | Parel Ambulance Depot |
| <span style='color:#2ca02c'><b>7</b></span> | 12 | Andheri Ambulance Depot |
| <span style='color:#2ca02c'><b>8</b></span> | 13 | Juhu Circle |
| <span style='color:#2ca02c'><b>9</b></span> | 14 | Mumbai Airport Terminal 1 |
| <span style='color:#2ca02c'><b>10</b></span> | 15 | BKC Jio World Drive |
| <span style='color:#2ca02c'><b>11</b></span> | 16 | Dharavi 90 Feet Road |
| <span style='color:#2ca02c'><b>12</b></span> | 17 | Shivaji Park |
| <span style='color:#2ca02c'><b>13</b></span> | 18 | Siddhivinayak Temple |
| <span style='color:#2ca02c'><b>14</b></span> | 19 | Haji Ali Dargah |
| <span style='color:#2ca02c'><b>15</b></span> | 20 | Byculla Zoo |

## 3. Graph Visualization
### 3.1 Node/Edge Layout (Requested Styling)
- Incident locations: green circles
- Hospitals: blue squares
- Example source `Mumbai Airport Terminal 1` is highlighted with an orange ring
- Example destination `Lilavati Hospital` is highlighted with a red ring

![Graph](/Users/codex0/Desktop/daa IARS Project/iars-single-file/backend/report_assets/graph_colored.png)

### 3.2 Adjacency Matrix (Direct Edge Weights)
![Adjacency Matrix](/Users/codex0/Desktop/daa IARS Project/iars-single-file/backend/report_assets/adjacency_matrix.png)

### 3.3 Adjacency List (Backend Representation)
```text
A -> C(3970m), 1(6503m), 2(2250m), 6(817m), 12(3275m), 13(2386m), 14(3875m), 15(2629m)
B -> D(3386m), 2(3513m), 3(2338m), 5(3464m), 9(4792m), 10(1922m), 11(449m), 12(3497m)
C -> A(3970m), 1(3516m), 14(2019m), 15(1536m)
D -> B(3386m), 3(1207m), 8(6192m), 9(5679m), 11(3199m), 12(2779m)
E -> 4(1251m), 7(2013m), 8(1278m), 9(4066m)
1 -> A(6503m), C(3516m), 14(5502m), 15(4012m)
2 -> A(2250m), B(3513m), 6(1452m), 11(3079m), 12(1687m), 13(1853m)
3 -> B(2338m), D(1207m), 8(6060m), 9(4714m), 10(2851m), 11(2256m), 12(3077m)
4 -> E(1251m), 7(969m), 8(2528m), 9(3908m)
5 -> B(3464m), 9(2358m), 10(1745m), 11(3912m)
6 -> A(817m), 2(1452m), 12(2514m), 13(1803m), 15(3429m)
7 -> E(2013m), 4(969m), 8(3230m), 9(3247m)
8 -> D(6192m), E(1278m), 3(6060m), 4(2528m), 7(3230m), 9(4570m), 10(6413m)
9 -> B(4792m), D(5679m), E(4066m), 3(4714m), 4(3908m), 5(2358m), 7(3247m), 8(4570m), 10(2914m), 11(5177m)
10 -> B(1922m), 3(2851m), 5(1745m), 8(6413m), 9(2914m), 11(2342m)
11 -> B(449m), D(3199m), 2(3079m), 3(2256m), 5(3912m), 9(5177m), 10(2342m), 12(3064m)
12 -> A(3275m), B(3497m), D(2779m), 2(1687m), 3(3077m), 6(2514m), 11(3064m), 13(1260m)
13 -> A(2386m), 2(1853m), 6(1803m), 12(1260m)
14 -> A(3875m), C(2019m), 1(5502m), 15(2655m)
15 -> A(2629m), C(1536m), 1(4012m), 6(3429m), 14(2655m)
```

## 4. Core DAA Theory

### 4.1 Dijkstra (Single-Source Shortest Path, Non-negative Weights)
Relaxation relation:
```text
dist[v] = min(dist[v], dist[u] + w(u, v))
```
with greedy extraction of the smallest unsettled `dist`.

- Time complexity in this implementation: `O(V^2 + E)` (list-sort frontier).
- With binary heap: `O((V+E) log V)`.

### 4.2 A* (Heuristic-Guided Best-First)
```text
f(n) = g(n) + h(n)
```
where:
- `g(n)`: known source-to-n cost
- `h(n)`: estimated remaining cost (Haversine straight-line distance)

A* keeps Dijkstra-like relaxation, but expands nodes by minimum `f`.

### 4.3 Floyd-Warshall (All-Pairs Dynamic Programming)
DP recurrence:
```text
D_k[i][j] = min(D_(k-1)[i][j], D_(k-1)[i][k] + D_(k-1)[k][j])
```

- Precompute: `O(V^3)`
- Query after precompute: `O(path_length)` for path reconstruction.

## 5. Worked Example (Requested): Mumbai Airport Terminal 1 to Lilavati Hospital

- Source: `Mumbai Airport Terminal 1` = symbol **9**
- Destination: `Lilavati Hospital` = symbol **D**
- Final path from all three algorithms: **9 -> D**
- Total distance: **5679 m**
- ETA (base): **568 s**

This pair has a direct edge (`9 -> D`), so all algorithms return the same shortest distance.

### 5.1 Dijkstra Step-by-Step (Greedy Relaxation)
| Step | Selected Node | Finalized Dist (m) | Key Relaxations | Best Frontier Candidate |
| --- | --- | --- | --- | --- |
| 1 | 9 | 0 | B=4792, D=5679, E=4066, 3=4714, ... | 5:2358 |
| 2 | 5 | 2358 | - | 10:2914 |
| 3 | 10 | 2914 | - | 7:3247 |
| 4 | 7 | 3247 | - | 4:3908 |
| 5 | 4 | 3908 | - | E:4066 |
| 6 | E | 4066 | - | 8:4570 |
| 7 | 8 | 4570 | - | 3:4714 |
| 8 | 3 | 4714 | 12=7791 | B:4792 |
| 9 | B | 4792 | 2=8305 | 11:5177 |
| 10 | 11 | 5177 | 2=8256 | D:5679 |
| 11 | D | 5679 | - | 12:7791 |

Recursive-style view for iteration `t`:
```text
dist_(t+1)[v] = min(dist_t[v], min_{(u,v) in E and u in S_t}(dist_t[u] + w(u,v)))
```
where `S_t` is the settled set after step `t`.

Interpretation:
- Step 1 relaxes all direct neighbors of node `9`.
- Node `D` gets tentative distance `5679` immediately.
- Dijkstra still finalizes lower-cost frontier nodes first (`5`, `10`, `7`, ...), then settles `D` at step 11.

### 5.2 A* Step-by-Step (g+h Priority)
| Step | Selected | g(n) | h(n) | f(n) | Major Relaxations |
| --- | --- | --- | --- | --- | --- |
| 1 | 9 | 0 | 5678 | 5678 | B:g=4792,f=8178, D:g=5679,f=5679, E:g=4066,f=10998, 3:g=4714,f=5921, ... |
| 2 | D | 5679 | 0 | 5679 | - |

Recursive-style view for discovered nodes:
```text
g_(t+1)[v] = min(g_t[v], g_t[u] + w(u,v))
f_(t+1)[v] = g_(t+1)[v] + h(v)
```
with expansion of the node having minimum current `f`.

Interpretation:
- After expanding source `9`, destination `D` has `f=5679`.
- This is already the best frontier value, so A* reaches goal in 2 expansions.

### 5.3 Floyd-Warshall Pair Recurrence Trace for (9, D)
| k (Intermediate) | Prev D[9][D] | Candidate D[9][k]+D[k][D] | New D[9][D] | Updated? |
| --- | --- | --- | --- | --- |
| B | 5679 | 8178 | 5679 | No |
| D | 5679 | 5679 | 5679 | No |
| 3 | 5679 | 5921 | 5679 | No |
| 8 | 5679 | 10762 | 5679 | No |
| 9 | 5679 | 5679 | 5679 | No |
| 11 | 5679 | 8376 | 5679 | No |

Interpretation:
- Direct edge initializes `D[9][D] = 5679`.
- Tested intermediates produce larger candidate distances, so no improvement occurs.

## 6. Comparative Algorithm Insight for This Query
- Dijkstra: optimal but explores by global distance order.
- A*: optimal and significantly fewer expansions because the heuristic is informative.
- Floyd-Warshall: expensive setup, very fast repeated lookup.

## 7. Code-Level Explanation (Backend)

### 7.1 Data Modeling
- `NODE_SEED`, `EDGE_SEED` embed graph data in backend.
- Nodes store minimal fields (`id`, `label`, `latitude`, `longitude`, `nodeType`).
- Edges store essential route fields (`fromNodeId`, `toNodeId`, `distanceMeters`, `baseTravelTimeSeconds`, `isBidirectional`).

### 7.2 Graph Utilities
- `build_adjacency()` builds neighbor lists.
- `build_segment_map()` stores direct segment metrics.
- `path_details()` reconstructs path geometry and aggregates distance/ETA.

### 7.3 Algorithms
- `dijkstra()` implements shortest path via repeated relaxation.
- `astar()` adds Haversine heuristic to guide expansion.
- `ensure_floyd()` + `floyd_warshall()` implement all-pairs DP and path recovery.
- `run_route()` dispatches algorithm selection and optional history recording.

### 7.4 API Layer
- `/route/*` exposes algorithm endpoints.
- `/route/compare` runs all 3 and picks best by distance then execution time.
- `/hospitals/nearest` evaluates hospital candidates via route cost.
- `/dispatch/*` stores dispatch events and emits socket updates.

## 8. DAA-Focused Takeaways
1. Weighted graphs are the right abstraction for emergency routing.
2. Algorithm choice depends on workload:
   - Dijkstra: dependable baseline
   - A*: faster queries with good spatial heuristic
   - Floyd-Warshall: best for many repeated source-target queries
3. DP optimal substructure is explicit in Floyd-Warshall recurrence.
4. Heuristic quality directly affects A* practical speed.
5. Backend design cleanly maps theory to deployable APIs.
