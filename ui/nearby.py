"""Nearby competitors: real businesses around your location, direct and indirect, on a map."""
import copy
import math

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from app import nearby as NB
from app import store
from ui.common import ss, esc, kpi, section, soft, user_id, can_edit, refresh, chart

COL = {"direct": "#d9707d", "indirect": "#e0a44a"}


def page(r, state):
    st.header("Nearby competitors")
    st.markdown(soft("Real businesses around the place you plan to open, found on map listings: <b>OpenStreetMap</b> (free) and, when a key is set up, "
                     "<b>Google Places</b> (adds ratings and review counts). <b>Direct</b> competitors sell the same kind of thing; <b>indirect</b> ones meet the "
                     "same need another way. Nothing here is invented: every row links to its listing. Listings can miss small or new businesses, so walk the area too.",
                     "lavender"), unsafe_allow_html=True)
    nb = state.get("nearby") or {}
    it = r["intake"]
    if can_edit():
        with st.form("nearby"):
            a, b = st.columns([3, 1])
            area = a.text_input("Where will you open? (neighbourhood or address)", nb.get("area") or "", placeholder="e.g. JLT, Business Bay, Al Khalidiyah")
            radius = b.selectbox("Search radius", [1, 2, 3, 5, 10], [1, 2, 3, 5, 10].index(nb.get("radius_km", 3)) if nb.get("radius_km", 3) in [1, 2, 3, 5, 10] else 2,
                                 format_func=lambda k: f"{k} km")
            kws = st.text_input("Words that describe what you sell (to spot direct competitors by name or cuisine)",
                                ", ".join(nb.get("keywords") or NB.keywords(r["idea"]["brief"] + " " + (it.get("idea") or ""))))
            go_ = st.form_submit_button("Find nearby competitors", type="primary")
        if go_:
            if not area.strip():
                st.error("Enter a neighbourhood or address first.")
            else:
                try:
                    with st.spinner("Searching the map…"):
                        res = NB.search(area.strip(), it.get("emirate"), it["business_type"], r["idea"]["brief"], float(radius), [k for k in kws.split(",")])
                except (ValueError, requests.RequestException) as e:
                    st.error(f"Search failed: {e}")
                else:
                    s = copy.deepcopy(state); s["nearby"] = res
                    store.save_project(user_id(), ss.pid, state=s); ss.state = s
                    store.log(user_id(), ss.pid, "Nearby search", f"{len(res['places'])} places near {area}")
                    st.rerun()
    if not nb.get("places"):
        if nb: st.info("No businesses found there. Try a bigger radius, a different spelling, or simpler keywords.")
        for n in nb.get("notes") or []: st.caption(n)
        return

    sm = NB.summary(nb)
    st.markdown(f"<span class='muted'>Around <b>{esc(nb['label'])}</b> · within {nb['radius_km']:g} km · {' + '.join(nb['sources'])} · searched {esc(nb['fetched_on'])}</span>",
                unsafe_allow_html=True)
    k = st.columns(4)
    kpi(k[0], 0, "Direct competitors", str(sm["direct"]), f"{sm['direct_1km']} within 1 km")
    kpi(k[1], 1, "Nearest direct competitor", f"{sm['nearest_direct']:.1f} km" if sm["nearest_direct"] is not None else "None found", sm["nearest_direct_name"] or "")
    kpi(k[2], 2, "Indirect competitors", str(sm["indirect"]), f"{sm['indirect_1km']} within 1 km")
    kpi(k[3], 3, "How crowded", sm["level"].capitalize(), f"{sm['density']:.1f} direct per km²" + (f" · avg rating {sm['avg_rating']:.1f}★" if sm["avg_rating"] else ""))
    word = {"crowded": "Crowded: you need a clear reason for people to choose you over the places next door.",
            "busy": "Busy: competition is real but there is room for a well-positioned newcomer.",
            "open": "Open: few direct competitors nearby. Check why: low demand, or an unmet need?"}[sm["level"]]
    st.markdown(soft(word, "butter"), unsafe_allow_html=True)

    lat, lon = nb["center"]; P = nb["places"]
    fig = go.Figure()
    ring = [(lat + nb["radius_km"] / 111 * math.sin(t / 30 * math.pi), lon + nb["radius_km"] / (111 * math.cos(math.radians(lat))) * math.cos(t / 30 * math.pi)) for t in range(61)]
    fig.add_trace(go.Scattermap(lat=[a for a, _ in ring], lon=[b for _, b in ring], mode="lines", line=dict(color="#9aa1c7", width=1), name=f"{nb['radius_km']:g} km", hoverinfo="skip"))
    for kind in ("indirect", "direct"):
        g = [p for p in P if p["kind"] == kind]
        if g:
            fig.add_trace(go.Scattermap(lat=[p["lat"] for p in g], lon=[p["lon"] for p in g], mode="markers", name=kind.capitalize(), marker=dict(size=11 if kind == "direct" else 8, color=COL[kind]),
                                        text=[f"{p['name']}<br>{p['distance_km']:.1f} km · {p['why']}" + (f"<br>{p['rating']}★ ({p['reviews']} reviews)" if p.get("rating") else "") for p in g],
                                        hoverinfo="text"))
    fig.add_trace(go.Scattermap(lat=[lat], lon=[lon], mode="markers", marker=dict(size=16, color="#4f5bd5"), name="You", text=["Your location"], hoverinfo="text"))
    fig.update_layout(map=dict(style="open-street-map", center=dict(lat=lat, lon=lon), zoom=max(10, 14.5 - math.log2(max(nb["radius_km"], .5)) * 1.1)),
                      height=460, margin=dict(l=0, r=0, t=0, b=0), legend=dict(orientation="h", y=1.02, x=0))
    chart(fig)

    section("Every business found", "sky", "Change Direct/Indirect where the automatic sorting got it wrong, then save.")
    df = pd.DataFrame([{"Name": p["name"], "Type": p["kind"], "Distance (km)": round(p["distance_km"], 2), "Why": p["why"], "Address": p["address"],
                        "Rating": p.get("rating"), "Reviews": p.get("reviews"), "Listing": p["url"]} for p in P])
    ed = st.data_editor(df, hide_index=True, width="stretch", disabled=[c for c in df.columns if c != "Type"],
                        column_config={"Type": st.column_config.SelectboxColumn(options=["direct", "indirect"]), "Listing": st.column_config.LinkColumn(display_text="open")},
                        key="nearby_editor")
    if not can_edit(): return
    c1, c2, c3 = st.columns(3)
    changed = list(ed["Type"]) != [p["kind"] for p in P]
    if c1.button("Save my corrections", disabled=not changed, width="stretch"):
        s = copy.deepcopy(state)
        for p, t in zip(s["nearby"]["places"], ed["Type"]): p["kind"], p["why"] = t, (p["why"] if p["kind"] == t else "set by you")
        store.save_project(user_id(), ss.pid, state=s); ss.state = s; st.rerun()
    if c2.button("Count this as evidence", width="stretch", help="Adds one record (observed market data) to the evidence ledger and recalculates."):
        store.add_evidence(user_id(), ss.pid, NB.evidence_record(nb, sm))
        refresh(f"Added nearby competition as evidence: {sm['direct']} direct, {sm['indirect']} indirect.")
    if c3.button("Add the 8 closest direct ones to Competition", width="stretch", help="They then appear in the threat ranking and positioning map."):
        s = copy.deepcopy(state); have = {c["name"].lower() for c in s.get("competitors") or []}
        for p in [p for p in P if p["kind"] == "direct" and p["name"].lower() not in have][:8]:
            s.setdefault("competitors", []).append(dict(name=p["name"], type="direct", price_aed=None, rating=p.get("rating"), url=p["url"], features=[],
                                                        note=f"{p['distance_km']:.1f} km away" + (f", {p['address']}" if p["address"] else "") + f" ({p['source']})"))
        refresh("Added nearby direct competitors to the competition analysis.", s)
    for n in nb.get("notes") or []: st.caption(n)
    if "Google Places" not in nb["sources"]:
        st.caption("Ratings and review counts need Google Places: add GOOGLE_PLACES_API_KEY in Streamlit Secrets. With them, the review-count desk test can use real numbers.")
