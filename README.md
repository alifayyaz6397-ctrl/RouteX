# CampusPath – map step
1. `pip install -r requirements.txt`
2. `python build_map.py`   (needs internet once; fills map_data/)
3. From the project ROOT run `python -m http.server 8000`, open http://localhost:8000/frontend/
   (the route button works after you add the FastAPI backend, which later serves these files itself)
4. Open map_data/locations.json and delete/rename/add places. Verify each coordinate.
