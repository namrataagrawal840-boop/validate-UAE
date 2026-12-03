"""Can I trust this? Where every number that drives the result comes from, how much of the result rests on
checked versus unchecked figures, and how the app itself is checked. Shared by the app, the PDF and the slides."""
import glob
import os

from . import desk_tests as DT

GROUPS = [  # key, plain name, colour, meaning
    ("checked", "Checked by you", "#7fc8a4", "Your own quotes, prices, counts or measurements, logged as evidence"),
    ("published", "Published figures", "#8fb3e8", "Official statistics, published research or benchmarks with a source"),
    ("yours", "Your estimates", "#e8c77a", "Numbers you typed in at setup, not yet checked"),
    ("typical", "Typical figures (unchecked)", "#e8a3ab", "Category averages and model assumptions; true for a typical business, maybe not for yours"),
]
LABEL_GROUP = {"measured": "checked", "ledger": "checked", "benchmarked": "published", "web": "published", "founder": "yours",
               "prior": "typical", "ai": "typical", "critic": "typical", "derived": "typical"}
INPUT_NAME = {"market": "Buyers within reach", "q": "Word of mouth", "p": "Pull from marketing", "arpu": "Spend per customer", "price": "Spend per customer",
              "churn": "Customers leaving each month", "cac": "Marketing cost per customer", "fixed": "Fixed costs (rent, staff, licence)", "setup": "Setup cost",
              "var_pct": "Variable costs", "capacity": "Capacity", "satisfaction": "Customer satisfaction"}
AKEY = {"arpu": "price"}
AREA = {"market": "market", "q": "market", "p": "cac", "satisfaction": "pain"}


def _group(r, key):
    A = r["assumptions"]; ak = AKEY.get(key, key)
    if ak in A: return LABEL_GROUP.get(A[ak].get("label"), "typical")
    area = AREA.get(key)
    led = (r["evidence"].get("areas") or {}).get(area, {}).get("ledger", 0) if area else 0
    return "checked" if led >= .15 else "typical"


def breakdown(r):
    """Share of the uncertainty in the result that rests on each kind of figure (weights = how much each input moves profit)."""
    rows = (r.get("leak") or {}).get("rows") or []
    tot = sum(x["variance_share"] for x in rows) or 1
    share = {g[0]: 0.0 for g in GROUPS}; inputs = []
    for x in rows:
        g = _group(r, x["key"]); w = x["variance_share"] / tot
        share[g] += w; inputs.append(dict(key=x["key"], name=INPUT_NAME.get(x["key"], x["key"]), group=g, weight=w))
    solid = share["checked"] + share["published"]
    level = "High" if solid >= .6 else "Medium" if solid >= .3 else "Low"
    top_unchecked = [i for i in inputs if i["group"] in ("typical", "yours")][:3]
    plain = (f"{solid:.0%} of what decides your result rests on checked or published figures; {share['typical']:.0%} rests on typical figures nobody has checked for your business"
             + (f", and {share['yours']:.0%} on your own estimates." if share["yours"] > .005 else "."))
    fix = ("Check these first: " + ", ".join(i["name"].lower() for i in top_unchecked) + ".") if top_unchecked else "Every input that matters has been checked."
    return dict(shares=share, level=level, solid=solid, inputs=inputs, plain=plain, fix=fix)


def _check_for(key):
    t = DT.FOR_INPUT.get(key) or DT.FOR_INPUT.get(AKEY.get(key, key)) or []
    return DT.TESTS[t[0]]["name"] if t else ""


def items(r, market, state=None):
    """Every headline number with its value, where it comes from, a link and how to check it yourself."""
    out = []
    for s in market["steps"][:5]:
        out.append(dict(number=s["label"].replace("…", "").strip(), value=s["people"], unit="people", kind=s["kind"], source=s.get("source") or "",
                        year=s.get("year"), url=s.get("url") or "", check="Open the source link" if s.get("url") else "Compare with your own knowledge of the area; change it on Market size"))
    A = r["assumptions"]
    for k in ("price", "fixed", "setup", "cac", "churn", "var_pct", "capacity"):
        if k not in A: continue
        a = A[k]; g = LABEL_GROUP.get(a.get("label"), "typical")
        unit = {"price": "AED/month", "fixed": "AED/month", "setup": "AED", "cac": "AED", "churn": "%", "var_pct": "% of sales", "capacity": "customers"}[k]
        out.append(dict(number=INPUT_NAME.get(k, a.get("name", k)), value=a["likely"], unit=unit, kind=g, source=a.get("source") or a.get("label_text") or "",
                        year=None, url=a.get("url") or "", check=_check_for(k) or "Run a desk test"))
    st = state or {}
    sd = st.get("search") or {}
    if sd.get("evidence_id"):
        out.append(dict(number="Google searches a month", value=None, unit="", kind="published", source="Google Ads data (DataForSEO or Keyword Planner)", year=None, url="",
                        check="Re-run the search on Search demand"))
    nb = st.get("nearby") or {}
    if nb.get("places"):
        out.append(dict(number=f"Businesses found within {nb['radius_km']:g} km", value=len(nb["places"]), unit="places", kind="published",
                        source=" + ".join(nb["sources"]) + f", searched {nb['fetched_on']}", year=None, url=nb["places"][0]["url"], check="Walk the area; open each listing"))
    out.append(dict(number="Payback month, budget risk, value", value=None, unit="", kind="calculated", source="Calculated by simulating thousands of possible futures from the numbers above",
                    year=None, url="", check="As reliable as the numbers above; see the Methods page"))
    return out


def test_count():
    """Automated checks shipped with the app (counted from the test files, so the number is never stale)."""
    n = 0
    for f in glob.glob(os.path.join(os.path.dirname(os.path.dirname(__file__)), "tests", "test_*.py")):
        try: n += sum(1 for l in open(f, encoding="utf-8") if l.startswith("def test_"))
        except OSError: pass
    return n
