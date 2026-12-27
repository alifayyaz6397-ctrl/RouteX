import math
from collections import deque
from pathlib import Path

import networkx as nx  

ROOT = Path(__file__).resolve().parent.parent
print(ROOT)
DEFAULT_GRAPHML = ROOT / "map_data" / "uet_roads.graphml"


def haversine_m(lat1, lon1, lat2, lon2):
    """Distance in metres between two latitude/longitude points."""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def parse_linestring(wkt):
    """'LINESTRING (lon lat, lon lat, ...)' -> [(lat, lon), ...]   (note the order swap)."""
    inner = wkt[wkt.index("(") + 1: wkt.rindex(")")]
    points = []
    for pair in inner.split(","):
        lon, lat = pair.split()
        points.append((float(lat), float(lon)))
    return points


class Graph:
    def __init__(self):
        self.adj = {}        # node_id -> list of (neighbour_id, length_m)      <- the adjacency list
        self.coords = {}     # node_id -> (lat, lon)
        self.shape = {}      # (u, v)  -> [(lat, lon), ...] curve of that road piece, from u to v

    # ---------- building ----------
    def add_node(self, node_id, lat, lon):
        self.coords[node_id] = (lat, lon)
        self.adj.setdefault(node_id, [])

    def add_edge(self, u, v, length, shape):
        """Adds u->v. Keeps only the shortest piece if two roads join the same pair of nodes."""
        if length < 0:
            raise ValueError(f"negative road length {length} on edge {u}->{v}")
        for i, (nb, w) in enumerate(self.adj[u]):
            if nb == v:
                if length < w:
                    self.adj[u][i] = (v, length)
                    self.shape[(u, v)] = shape
                return
        self.adj[u].append((v, length))
        self.shape[(u, v)] = shape

    # ---------- simple queries ----------
    def neighbors(self, node_id):
        return self.adj[node_id]

    def num_nodes(self):
        return len(self.adj)

    def num_edges(self):
        """Number of directed arcs (a two-way road piece counts as 2)."""
        return sum(len(n) for n in self.adj.values())

    def edge_shape(self, u, v):
        return self.shape[(u, v)]

    # ---------- connected pieces (BFS, written by hand) ----------
    def components(self):
        """List of sets of node ids, biggest first. Nodes in different sets can never be routed to each other."""
        seen, result = set(), []
        for start in self.adj:
            if start in seen:
                continue
            comp, queue = {start}, deque([start])
            seen.add(start)
            while queue:
                cur = queue.popleft()
                for nb, _ in self.adj[cur]:
                    if nb not in seen:
                        seen.add(nb)
                        comp.add(nb)
                        queue.append(nb)
            result.append(comp)
        result.sort(key=len, reverse=True)
        return result

    # ---------- snapping a place to the network ----------
    def nearest_node(self, lat, lon, allowed=None):
        """(node_id, distance_m) of the closest node. `allowed` = optional set of node ids to search in."""
        best, best_d = None, float("inf")
        for node_id, (nlat, nlon) in self.coords.items():
            if allowed is not None and node_id not in allowed:
                continue
            d = haversine_m(lat, lon, nlat, nlon)
            if d < best_d:
                best, best_d = node_id, d
        return best, best_d


def load_graph(path=DEFAULT_GRAPHML):
    """Reads the OSMnx .graphml and returns a two-way (walking) Graph."""
    raw = nx.read_graphml(path)
    g = Graph()

    for node_id, d in raw.nodes(data=True):
        g.add_node(int(node_id), float(d["y"]), float(d["x"]))        # y = latitude, x = longitude

    for u, v, d in raw.edges(data=True):
        u, v = int(u), int(v)
        if u == v:
            continue                                                  # a road piece that starts and ends at the same node is useless for routing
        a, b = g.coords[u], g.coords[v]
        length = float(d["length"]) if "length" in d else haversine_m(*a, *b)
        shape = parse_linestring(d["geometry"]) if "geometry" in d else [a, b]
        # make sure the curve really runs from u to v (flip if it was stored the other way round)
        if haversine_m(*shape[0], *a) > haversine_m(*shape[-1], *a):
            shape = shape[::-1]
        g.add_edge(u, v, length, shape)
        g.add_edge(v, u, length, shape[::-1])                         # walking: every road piece works in both directions
    return g


# ---------------------------------------------------------------- self test
if __name__ == "__main__":
    g = load_graph()
    print(f"nodes: {g.num_nodes()}   directed edges: {g.num_edges()}")

    weights = [w for nbs in g.adj.values() for _, w in nbs]
    print(f"edge length  min {min(weights):.1f} m   max {max(weights):.1f} m   total {sum(weights) / 2:.0f} m of road")
    assert min(weights) >= 0, "negative weight found"

    for u, nbs in g.adj.items():                                       # every u->v must have a matching v->u
        for v, w in nbs:
            assert any(n == u and abs(x - w) < 1e-6 for n, x in g.adj[v]), f"{u}->{v} has no way back"
    print("all edges are two-way: OK")

    first = next(iter(g.adj))
    print(f"\nnode {first} at {g.coords[first]} has neighbours:")
    for nb, w in g.neighbors(first):
        print(f"   -> {nb}   {w:.1f} m   (curve has {len(g.edge_shape(first, nb))} points)")

    comps = g.components()
    print(f"\nconnected pieces: {len(comps)}")
    for i, c in enumerate(comps, 1):
        lats = [g.coords[n][0] for n in c]
        lons = [g.coords[n][1] for n in c]
        print(f"   piece {i}: {len(c):3d} nodes   lat {min(lats):.5f}..{max(lats):.5f}   lon {min(lons):.5f}..{max(lons):.5f}")

    node, dist = g.nearest_node(31.5793, 74.3572)
    print(f"\nnearest node to (31.5793, 74.3572): {node}, {dist:.1f} m away")
