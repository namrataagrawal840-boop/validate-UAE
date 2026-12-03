"""Nearby competition search, with the map services replaced by recorded-style responses."""
from app import nearby as NB

OSM = {"elements": [
    {"type": "node", "id": 1, "lat": 25.0700, "lon": 55.1420, "tags": {"name": "Kcal Healthy Kitchen", "amenity": "restaurant", "cuisine": "healthy"}},
    {"type": "node", "id": 2, "lat": 25.0690, "lon": 55.1400, "tags": {"name": "Salad Box", "amenity": "fast_food", "cuisine": "salad"}},
    {"type": "way", "id": 3, "center": {"lat": 25.0800, "lon": 55.1500}, "tags": {"name": "Carrefour Market", "shop": "supermarket"}},
    {"type": "node", "id": 4, "lat": 25.0701, "lon": 55.1421, "tags": {"name": "Kcal Healthy Kitchen", "amenity": "restaurant"}},   # duplicate
    {"type": "node", "id": 5, "lat": 25.0702, "lon": 55.1402, "tags": {"amenity": "restaurant"}},                                   # no name: skipped
    {"type": "node", "id": 6, "lat": 25.3000, "lon": 55.4000, "tags": {"name": "Far Away Diner", "amenity": "restaurant"}}]}       # outside radius


class Resp:
    def __init__(self, js): self.js = js
    def raise_for_status(self): pass
    def json(self): return self.js


class Session:
    def __init__(self): self.calls = []
    def get(self, url, **kw):
        self.calls.append(url); return Resp([{"lat": "25.0697", "lon": "55.1415", "display_name": "Jumeirah Lake Towers, Dubai"}])
    def post(self, url, **kw):
        self.calls.append(url)
        if "googleapis" in url:
            return Resp({"places": [{"displayName": {"text": "Kcal Healthy Kitchen"}, "location": {"latitude": 25.07, "longitude": 55.142}, "rating": 4.5, "userRatingCount": 812,
                                     "types": ["restaurant"], "googleMapsUri": "https://maps.google.com/?cid=1"}]})
        return Resp(OSM)


def test_osm_search_sorts_direct_and_indirect():
    res = NB.search("JLT", "Dubai", "kitchen", "Healthy lunch boxes and salad meal plans for office workers", 3, session=Session(), google_key="")
    names = [p["name"] for p in res["places"]]
    assert names[:2] == ["Kcal Healthy Kitchen", "Salad Box"] or set(names[:2]) == {"Kcal Healthy Kitchen", "Salad Box"}
    assert "Far Away Diner" not in names and len(names) == 3
    kinds = {p["name"]: p["kind"] for p in res["places"]}
    assert kinds["Kcal Healthy Kitchen"] == "direct" and kinds["Salad Box"] == "direct" and kinds["Carrefour Market"] == "indirect"
    s = NB.summary(res)
    assert s["direct"] == 2 and s["indirect"] == 1 and s["nearest_direct"] < .5 and s["avg_rating"] is None
    rec = NB.evidence_record(res, s)
    assert rec["ev_type"] == "observation" and rec["area"] == "competition" and "openstreetmap.org" in rec["source_url"]


def test_google_adds_ratings_and_wins_duplicates():
    sess = Session()
    res = NB.search("JLT", "Dubai", "kitchen", "healthy salad lunch", 3, session=sess, google_key="k")
    k = [p for p in res["places"] if p["name"] == "Kcal Healthy Kitchen"]
    assert len(k) == 1 and k[0]["reviews"] == 812 and k[0]["source"] == "Google Places"
    assert res["sources"] == ["OpenStreetMap", "Google Places"] and NB.summary(res)["avg_rating"] == 4.5


def test_query_and_keywords():
    kw = NB.keywords("Healthy lunch boxes for office workers in Dubai")
    assert "lunch" in kw and "healthy" in kw and "dubai" not in kw
    q = NB.overpass_query(25, 55, 2000, "fitness", ["yoga"])
    assert '"leisure"="fitness_centre"' in q and 'name"~"yoga",i' in q and "around:2000" in q
