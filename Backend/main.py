"""main.py - the web server. Run from the project root:   python -m uvicorn backend.main:app --reload"""
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .graph import ROOT
from .route_service import RouteService, RouteError

service = RouteService()                       # loads the graph and places once, when the server starts
for w in service.warnings():
    print("WARNING:", w)

app = FastAPI(title="CampusPath")


class RouteRequest(BaseModel):
    source_id: str | None = None            # a place id ...
    source_lat: float | None = None         # ... or a GPS / fake position
    source_lon: float | None = None
    destination_ids: list[str]


@app.post("/api/route")
def api_route(req: RouteRequest):
    point = None
    if req.source_lat is not None and req.source_lon is not None:
        point = (req.source_lat, req.source_lon)
    elif not req.source_id:
        raise HTTPException(status_code=400, detail="Choose a start place or turn on your location.")
    try:
        return service.route(req.source_id, req.destination_ids, source_point=point)
    except RouteError as e:
        raise HTTPException(status_code=e.status, detail=e.message)      # the page shows this text


@app.get("/api/health")
def health():
    return {"status": "ok", "nodes": service.graph.num_nodes(), "places": len(service.places)}


# the same server also hands out the web page and the map data, so there is only one address to open
app.mount("/map_data", StaticFiles(directory=ROOT / "map_data"), name="map_data")
app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="frontend")
