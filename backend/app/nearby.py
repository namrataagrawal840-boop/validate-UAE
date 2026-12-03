"""Nearby competition: real businesses around the chosen location, sorted into direct and indirect competitors.

Two sources, both real listings (never invented):
  * OpenStreetMap (free, no key): places mapped by the community, found through the Overpass API; the area is
    located with Nominatim. Coverage in the UAE is good for cafés, restaurants, gyms, schools and shops, but small
    or new businesses can be missing, and there are no ratings.
  * Google Places (optional, GOOGLE_PLACES_API_KEY): adds ratings, review counts and price levels, and finds
    businesses OpenStreetMap misses. Billed by Google per search.

Direct = sells the same kind of thing (the category's own place type, or its name or cuisine matches your idea's
keywords). Indirect = another way to meet the same need (e.g. a supermarket's ready meals vs a meal-prep kitchen).
"""
import datetime as dt
import math
import os
import re

import requests

UA = {"User-Agent": "ValidateUAE/1.0 (business idea validation; contact via app)"}
NOMINATIM = "https://nominatim.openstreetmap.org/search"
OVERPASS = "https://overpass-api.de/api/interpreter"
PLACES = "https://places.googleapis.com/v1/places:searchText"

# OpenStreetMap tags per business type: (key, value, kind)
TAGS = {
    "cafe": [("amenity", "cafe", "direct"), ("shop", "coffee", "direct"), ("shop", "bakery", "indirect"), ("amenity", "fast_food", "indirect"), ("amenity", "restaurant", "indirect")],
    "kitchen": [("amenity", "restaurant", "indirect"), ("amenity", "fast_food", "indirect"), ("shop", "deli", "indirect"), ("amenity", "cafe", "indirect"),
                ("shop", "supermarket", "indirect"), ("shop", "convenience", "indirect")],
    "retail": [("shop", "clothes", "indirect"), ("shop", "gift", "indirect"), ("shop", "department_store", "indirect"), ("shop", "mall", "indirect"),
               ("shop", "variety_store", "indirect"), ("shop", "cosmetics", "indirect"), ("shop", "shoes", "indirect")],
    "ecommerce": [("shop", "mall", "indirect"), ("shop", "department_store", "indirect"), ("shop", "supermarket", "indirect")],
    "app": [],
    "services": [("shop", "hairdresser", "indirect"), ("shop", "beauty", "indirect"), ("shop", "laundry", "indirect"), ("shop", "dry_cleaning", "indirect"),
                ("craft", "*", "indirect"), ("office", "*", "indirect")],
    "education": [("amenity", "language_school", "direct"), ("amenity", "training", "direct"), ("amenity", "music_school", "direct"), ("amenity", "driving_school", "indirect"),
                  ("amenity", "school", "indirect"), ("amenity", "college", "indirect"), ("amenity", "kindergarten", "indirect"), ("office", "educational_institution", "direct")],
    "fitness": [("leisure", "fitness_centre", "direct"), ("leisure", "sports_centre", "direct"), ("sport", "yoga", "direct"), ("sport", "fitness", "direct"),
                ("leisure", "swimming_pool", "indirect"), ("amenity", "dojo", "indirect"), ("shop", "sports", "indirect")],
}
STOP = set("the and for with from that this your our their into about near based offer offering service services business company online people customers "
           "customer dubai abu dhabi sharjah ajman uae emirates month monthly daily plan plans quality best local small new".split())


def keywords(text, limit=6):
    """Distinctive words from the idea, used to spot direct competitors by name or cuisine."""
    words = [w for w in re.findall(r"[a-zA-Z]{4,}", (text or "").lower()) if w not in STOP]
    seen = []
    for w in words:
        if w not in seen: seen.append(w)
    return seen[:limit]


def distance_km(a, b, c, d):
    r = 6371.0; p1, p2 = math.radians(a), math.radians(c); dp, dl = math.radians(c - a), math.radians(d - b)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def geocode(area, emirate=None, session=requests):
    q = ", ".join(x for x in (area, None if emirate in (None, "All UAE") else emirate, "United Arab Emirates") if x)
    r = session.get(NOMINATIM, params=dict(q=q, format="json", limit=1, countrycodes="ae"), headers=UA, timeout=20)
    r.raise_for_status(); js = r.json()
    if not js: raise ValueError(f"Couldn't find “{area}” on the map. Try a neighbourhood and emirate, e.g. “JLT, Dubai”.")
    return float(js[0]["lat"]), float(js[0]["lon"]), js[0].get("display_name", q)


def overpass_query(lat, lon, radius_m, business_type, kws):
    parts = []
    for k, v, _ in TAGS.get(business_type, []):
        sel = f'["{k}"]' if v == "*" else f'["{k}"="{v}"]'
        parts += [f"node{sel}(around:{radius_m},{lat},{lon});", f"way{sel}(around:{radius_m},{lat},{lon});"]
    if kws:
        rx = "|".join(re.escape(k) for k in kws)
        parts += [f'node["name"~"{rx}",i](around:{radius_m},{lat},{lon});', f'way["name"~"{rx}",i](around:{radius_m},{lat},{lon});']
    return f"[out:json][timeout:25];({''.join(parts)});out center tags 300;"


def classify(tags, name, business_type, kws):
    text = " ".join([name or "", tags.get("cuisine", ""), tags.get("description", ""), tags.get("shop", ""), tags.get("amenity", ""), tags.get("leisure", ""), tags.get("sport", "")]).lower()
    if any(k in text for k in kws): return "direct", "name or cuisine matches your idea"
    for k, v, kind in TAGS.get(business_type, []):
        if k in tags and (v == "*" or tags[k] == v):
            return kind, f"{k.replace('_', ' ')}: {tags[k].replace('_', ' ')}"
    return "indirect", "matched your keywords loosely"


def from_osm(elements, lat, lon, business_type, kws):
    out, seen = [], set()
    for e in elements:
        t = e.get("tags") or {}; name = t.get("name:en") or t.get("name")
        if not name: continue
        la = e.get("lat") or (e.get("center") or {}).get("lat"); lo = e.get("lon") or (e.get("center") or {}).get("lon")
        if la is None: continue
        key = (name.lower(), round(la, 3), round(lo, 3))
        if key in seen: continue
        seen.add(key)
        kind, why = classify(t, name, business_type, kws)
        addr = ", ".join(x for x in (t.get("addr:street"), t.get("addr:suburb") or t.get("addr:city")) if x)
        out.append(dict(name=name, kind=kind, why=why, lat=la, lon=lo, distance_km=distance_km(lat, lon, la, lo), address=addr, website=t.get("website") or t.get("contact:website") or "",
                        rating=None, reviews=None, price_level=None, source="OpenStreetMap", url=f"https://www.openstreetmap.org/{e.get('type', 'node')}/{e.get('id')}"))
    return out


def from_google(places, lat, lon, business_type, kws):
    out = []
    for p in places:
        name = (p.get("displayName") or {}).get("text"); loc = p.get("location") or {}
        if not name or "latitude" not in loc: continue
        types = p.get("types") or []
        text = (name + " " + " ".join(types)).lower()
        kind = "direct" if any(k in text for k in kws) else "indirect"
        out.append(dict(name=name, kind=kind, why="name or type matches your idea" if kind == "direct" else "found for your search", lat=loc["latitude"], lon=loc["longitude"],
                        distance_km=distance_km(lat, lon, loc["latitude"], loc["longitude"]), address=p.get("formattedAddress", ""), website=p.get("websiteUri", ""),
                        rating=p.get("rating"), reviews=p.get("userRatingCount"), price_level=p.get("priceLevel"), source="Google Places", url=p.get("googleMapsUri", "")))
    return out


def search(area, emirate, business_type, idea_text, radius_km=3.0, extra_keywords=None, session=requests, google_key=None):
    """Find real businesses near `area`. Returns dict(center, places, sources, notes)."""
    kws = [k.strip().lower() for k in (extra_keywords or []) if k.strip()] or keywords(idea_text)
    lat, lon, label = geocode(area, emirate, session)
    places, sources, notes = [], [], []
    try:
        r = session.post(OVERPASS, data=dict(data=overpass_query(lat, lon, int(radius_km * 1000), business_type, kws)), headers=UA, timeout=40)
        r.raise_for_status()
        places += from_osm(r.json().get("elements", []), lat, lon, business_type, kws); sources.append("OpenStreetMap")
    except (requests.RequestException, ValueError) as e:
        notes.append(f"OpenStreetMap search failed ({type(e).__name__}); try again in a minute.")
    google_key = google_key if google_key is not None else os.getenv("GOOGLE_PLACES_API_KEY")
    if google_key:
        try:
            q = " ".join(kws[:3]) or business_type
            r = session.post(PLACES, json=dict(textQuery=f"{q} near {area}", maxResultCount=20,
                                               locationBias=dict(circle=dict(center=dict(latitude=lat, longitude=lon), radius=min(radius_km * 1000, 50000)))),
                             headers={"X-Goog-Api-Key": google_key, "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.location,places.rating,"
                                      "places.userRatingCount,places.priceLevel,places.types,places.websiteUri,places.googleMapsUri"}, timeout=30)
            r.raise_for_status()
            g = [p for p in from_google(r.json().get("places", []), lat, lon, business_type, kws) if p["distance_km"] <= radius_km * 1.2]
            names = {p["name"].lower() for p in g}
            places = g + [p for p in places if p["name"].lower() not in names]; sources.append("Google Places")
        except requests.RequestException as e:
            notes.append(f"Google Places search failed ({type(e).__name__}).")
    if business_type in ("app", "ecommerce"):
        notes.append("Your business sells online, so nearby shops are at most indirect competition; your main rivals are other websites and apps (see the Competition tab).")
    places = sorted([p for p in places if p["distance_km"] <= radius_km * 1.2], key=lambda p: (p["kind"] != "direct", p["distance_km"]))
    return dict(area=area, label=label, center=(lat, lon), radius_km=radius_km, keywords=kws, places=places, sources=sources, notes=notes,
                fetched_on=dt.date.today().isoformat())


def summary(res):
    if not res or not res.get("places"): return None
    P_ = res["places"]; d = [p for p in P_ if p["kind"] == "direct"]; i = [p for p in P_ if p["kind"] != "direct"]
    within = lambda xs, km: sum(1 for p in xs if p["distance_km"] <= km)
    area_km2 = math.pi * res["radius_km"] ** 2
    rated = [p for p in d if p.get("reviews")]
    return dict(direct=len(d), indirect=len(i), direct_1km=within(d, 1), indirect_1km=within(i, 1), nearest_direct=min((p["distance_km"] for p in d), default=None),
                nearest_direct_name=min(d, key=lambda p: p["distance_km"])["name"] if d else None, density=len(d) / area_km2,
                reviews_total=sum(p["reviews"] for p in rated), rated=len(rated), avg_rating=(sum(p["rating"] for p in rated) / len(rated)) if rated else None,
                level=("crowded" if len(d) / area_km2 > 1 else "busy" if len(d) / area_km2 > .3 else "open"))


def evidence_record(res, s):
    """One observation record for the ledger: counts of real, listed businesses (weight as observed market data)."""
    return dict(claim=f"{s['direct']} direct and {s['indirect']} indirect competitors within {res['radius_km']:g} km of {res['area']} ({' + '.join(res['sources'])})",
                area="competition", ev_type="observation", verification="partly", confidence="medium", geography="target", collected_on=res["fetched_on"],
                sample_size=len(res["places"]), source_url=res["places"][0]["url"] if res["places"] else "",
                description="Nearby competition search. " + "; ".join(f"{p['name']} ({p['kind']}, {p['distance_km']:.1f} km)" for p in res["places"][:15]),
                limitations="Map listings miss some small and new businesses and include some that have closed. Direct vs indirect is sorted automatically; check it.")
