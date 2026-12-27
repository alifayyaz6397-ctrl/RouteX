"""route_service.py - connects places to the graph and builds a full multi-stop route."""
import json

try:
    from .graph import ROOT, DEFAULT_GRAPHML, load_graph
    from .dijkstra import shortest_path
except ImportError:
    from graph import ROOT, DEFAULT_GRAPHML, load_graph
    from dijkstra import shortest_path

DEFAULT_LOCATIONS = ROOT / "map_data" / "locations.json"
WALK_SPEED_MPS = 1.4                 # about 5 km/h
ME_ID = "__me__"                     # id used for "my location" (GPS or fake) as the start of a route
MAX_ME_SNAP_M = 250                  # a start position further than this from any campus road is refused
FAR_SNAP_M = 100                     # warn when a place is further than this from the nearest road node


class RouteError(Exception):
    """A problem the user should see (unknown place, no route...). `status` is the HTTP code."""
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


class RouteService:
    def __init__(self, graphml=DEFAULT_GRAPHML, locations=DEFAULT_LOCATIONS):
        self.graph = load_graph(graphml)
        comps = self.graph.components()
        self.component_of = {n: i for i, c in enumerate(comps) for n in c}      # node -> which separate piece it is in
        self.places, self.snap = {}, {}                                         # snap: place_id -> (node_id, metres to that node)

        with open(locations, encoding="utf-8") as f:
            for p in json.load(f):                                              # icon images in the file are simply ignored
                pid = p["id"]
                self.places[pid] = {"id": pid, "name": p["name"], "lat": p["latitude"], "lon": p["longitude"]}
                self.snap[pid] = self.graph.nearest_node(p["latitude"], p["longitude"])

    # ---------- information for you while developing ----------
    def warnings(self):
        out = []
        for pid, (node, d) in self.snap.items():
            name = self.places[pid]["name"]
            if self.component_of[node] != 0:
                out.append(f"'{name}' snaps to a disconnected road piece (piece {self.component_of[node] + 1}) - it cannot be routed to the main campus")
            if d > FAR_SNAP_M:
                out.append(f"'{name}' is {d:.0f} m from the nearest road node")
        return out

    # ---------- the route ----------
    def _path_points(self, path):
        """Node ids -> [(lat, lon)...] following the real bends of each road piece."""
        g = self.graph
        pts = [g.coords[path[0]]]
        for u, v in zip(path, path[1:]):
            pts.extend(g.edge_shape(u, v)[1:])
        return pts

    def route(self, source_id, destination_ids, source_point=None):
        """source_point = (lat, lon) starts the route at a GPS position instead of at a named place."""
        if not destination_ids:
            raise RouteError("Choose at least one destination.", 400)
        places, snap = self.places, self.snap
        if source_point is not None:
            lat, lon = source_point
            node, d = self.graph.nearest_node(lat, lon)
            if d > MAX_ME_SNAP_M:
                raise RouteError(f"Your location is {d:.0f} m from the nearest campus road, so a route cannot start there.", 422)
            places = {**places, ME_ID: {"id": ME_ID, "name": "My location", "lat": lat, "lon": lon}}
            snap = {**snap, ME_ID: (node, d)}
            source_id = ME_ID
        stops = [source_id] + list(destination_ids)
        for sid in stops:
            if sid not in places:
                raise RouteError(f"Unknown place: {sid}", 404)

        coords, legs, total = [], [], 0.0
        stop_indices = [0]                                                      # position of each stop inside `coordinates`
        for a, b in zip(stops, stops[1:]):
            pa, pb = places[a], places[b]
            if a == b:
                legs.append({"from": a, "to": b, "distance_m": 0.0})
                pts = [(pa["lat"], pa["lon"])]
            else:
                (na, da), (nb, db) = snap[a], snap[b]
                found = shortest_path(self.graph, na, nb)
                if found is None:
                    raise RouteError(f"No walking route from '{pa['name']}' to '{pb['name']}': they are on road pieces that are not connected.", 422)
                dist, path = found
                dist += da + db                                                 # short straight walk between the place and its road node
                legs.append({"from": a, "to": b, "distance_m": round(dist, 1)})
                total += dist
                pts = [(pa["lat"], pa["lon"])] + self._path_points(path) + [(pb["lat"], pb["lon"])]
            coords.extend(pts if not coords else pts[1:])                       # the join point is already there
            stop_indices.append(len(coords) - 1)

        return {
            "source_id": source_id,
            "destination_ids": list(destination_ids),
            "total_distance_m": round(total, 1),
            "estimated_time_min": round(total / WALK_SPEED_MPS / 60, 1),
            "legs": legs,
            "stop_indices": stop_indices,                                       # coordinates[stop_indices[k]] is stop k (0 = the start)
            "coordinates": [[round(la, 6), round(lo, 6)] for la, lo in coords],     # [lat, lon] = Leaflet order
        }


# ---------------------------------------------------------------- self test
if __name__ == "__main__":
    s = RouteService()
    print(f"{len(s.places)} places loaded, {s.graph.num_nodes()} graph nodes")
    snaps = sorted(d for _, d in s.snap.values())
    print(f"distance from a place to its road node:  median {snaps[len(snaps) // 2]:.0f} m   max {snaps[-1]:.0f} m")
    warns = s.warnings()
    print(f"\n{len(warns)} warning(s):")
    for w in warns:
        print("   -", w)

    ok = [pid for pid, (n, _) in s.snap.items() if s.component_of[n] == 0]
    a, b, c = ok[0], ok[len(ok) // 2], ok[-1]
    r = s.route(a, [b, c])
    print(f"\nroute  {s.places[a]['name']}  ->  {s.places[b]['name']}  ->  {s.places[c]['name']}")
    for leg in r["legs"]:
        print(f"   leg {leg['from']} -> {leg['to']}: {leg['distance_m']} m")
    print(f"   total {r['total_distance_m']} m, about {r['estimated_time_min']} min, {len(r['coordinates'])} map points")
    assert r["total_distance_m"] > 0 and len(r["coordinates"]) > 2

    for label, args in [("no destination", (a, [])), ("unknown place", (a, ["nope"]))]:
        try:
            s.route(*args)
            raise SystemExit("expected an error for " + label)
        except RouteError as e:
            print(f"{label}: error '{e.message}' (HTTP {e.status}) - OK")
    for k, idx in enumerate(r["stop_indices"]):                                  # every stop must sit exactly on the line
        pid = [a, b, c][k]
        assert r["coordinates"][idx] == [round(s.places[pid]["lat"], 6), round(s.places[pid]["lon"], 6)]
    print("stop_indices point at the stops: OK")

    lat, lon = s.places[a]["lat"] + 0.0002, s.places[a]["lon"]                   # a GPS position ~20 m from the first place
    r2 = s.route(None, [b], source_point=(lat, lon))
    print(f"route from a GPS position: {r2['total_distance_m']} m, first leg starts at '{r2['legs'][0]['from']}' - OK")
    try:
        s.route(None, [b], source_point=(31.50, 74.30))                          # far outside the campus
    except RouteError as e:
        print(f"GPS position far away: error '{e.message}' (HTTP {e.status}) - OK")
    bad = [pid for pid in s.places if pid not in ok]
    if bad:
        try:
            s.route(a, [bad[0]])
        except RouteError as e:
            print(f"unreachable place: error '{e.message}' (HTTP {e.status}) - OK")
