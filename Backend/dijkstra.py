
try:
    from .priority_queue import MinHeap       # when started as part of the app (uvicorn backend.main:app)
except ImportError:
    from priority_queue import MinHeap        # when this file is run on its own

INF = float("inf")


def dijkstra(graph, source, target=None):
    """Returns (dist, prev).
    dist[v] = shortest distance from source to v, prev[v] = node before v on that path.
    If a target is given the search stops as soon as the target is settled."""
    dist = {source: 0.0}
    prev = {}
    settled = set()
    heap = MinHeap()
    heap.push(0.0, source)

    while not heap.is_empty():
        d, u = heap.pop()
        if u in settled:                      # an older, longer entry for a node we already finished
            continue
        settled.add(u)
        if u == target:
            break
        for v, w in graph.neighbors(u):
            nd = d + w
            if nd < dist.get(v, INF):         # found a shorter way to v
                dist[v] = nd
                prev[v] = u
                heap.push(nd, v)
    return dist, prev


def shortest_path(graph, source, target):
    """Returns (distance_m, [node ids from source to target]) or None if there is no route."""
    for n in (source, target):
        if n not in graph.adj:
            raise ValueError(f"node {n} is not in the graph")
    dist, prev = dijkstra(graph, source, target)
    if target not in dist:
        return None
    path = [target]
    while path[-1] != source:                 # walk backwards through prev
        path.append(prev[path[-1]])
    path.reverse()
    return dist[target], path


# ---------------------------------------------------------------- self test
if __name__ == "__main__":
    import random
    try:
        from .graph import Graph, load_graph
    except ImportError:
        from graph import Graph, load_graph

    # 1. the example from the project guide:  A-B 100, B-D 250, A-C 180, C-D 90  -> best is A,C,D = 270
    g = Graph()
    for i, name in enumerate("ABCDE"):
        g.add_node(name, 0.0, float(i))
    for u, v, w in [("A", "B", 100), ("B", "D", 250), ("A", "C", 180), ("C", "D", 90)]:
        g.add_edge(u, v, w, None)
        g.add_edge(v, u, w, None)
    assert shortest_path(g, "A", "D") == (270, ["A", "C", "D"])
    print("guide example A->D = 270 m via A,C,D: OK")
    assert shortest_path(g, "A", "A") == (0.0, ["A"])
    print("source = destination: OK")
    assert shortest_path(g, "A", "E") is None                 # E has no roads
    print("no route returns None: OK")
    try:
        shortest_path(g, "A", "Z")
    except ValueError:
        print("unknown node raises an error: OK")

    # 2. compare with networkx on the real campus graph (networkx is used ONLY to check our answers)
    import networkx as nx
    real = load_graph()
    ref = nx.Graph()
    for u, nbs in real.adj.items():
        for v, w in nbs:
            ref.add_edge(u, v, weight=w)
    main = list(real.components()[0])
    random.seed(1)
    for _ in range(300):
        a, b = random.sample(main, 2)
        ours, path = shortest_path(real, a, b)
        theirs = nx.dijkstra_path_length(ref, a, b, weight="weight")
        assert abs(ours - theirs) < 1e-6, (a, b, ours, theirs)
        assert abs(sum(dict(real.adj[u])[v] for u, v in zip(path, path[1:])) - ours) < 1e-6
    print("300 random routes on the campus graph match networkx: OK")
