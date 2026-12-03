"""Can I trust this? One page that answers it plainly: what the result rests on, where every number comes from
(with links), how to check each one yourself, how the app itself is checked, and why numbers changed."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import market_size as MZ
from app import methods as M
from app import public_data as PD
from app import trust as T
from ui.common import ss, esc, section, soft, chart, PLOT, approx, aed, pct

KIND = {"official": ("Official statistic", "good"), "published": ("Published figure", "good"), "checked": ("Checked by you", "good"), "yours": ("Your estimate", "warn"),
        "typical": ("Typical figure", "bad"), "assumption": ("Model assumption", "bad"), "simulated": ("Simulated", "info"), "calculated": ("Calculated", "info"),
        "panel": ("Simulated panel", "info")}
LEVEL = {"High": ("mint", "You can lean on this result: most of what decides it is checked or published."),
         "Medium": ("butter", "Use this result as a strong first view, and check the numbers listed below before you commit money."),
         "Low": ("rose", "Treat this result as a starting point, not an answer: it rests mostly on typical figures. The checks below fix that, without customers.")}


def badge(r):
    """A one-line trust level for other pages."""
    b = T.breakdown(r)
    return b["level"], b


def bar(b):
    fig = go.Figure()
    for key, name, colour, _ in T.GROUPS:
        v = b["shares"][key]
        fig.add_trace(go.Bar(y=[""], x=[v * 100], orientation="h", name=name, marker_color=colour, text=[f"{v:.0%}" if v >= .06 else ""], textposition="inside",
                             hovertemplate=f"{name}: %{{x:.0f}}%<extra></extra>"))
    fig.update_layout(**{**PLOT, "height": 120, "margin": dict(l=0, r=0, t=0, b=0)}, barmode="stack", xaxis=dict(range=[0, 100], visible=False), yaxis=dict(visible=False),
                      legend=dict(orientation="h", y=-0.35, x=0))
    chart(fig)


def page(r, state):
    st.header("Can I trust this?")
    level, b = badge(r)
    colour, line = LEVEL[level]
    st.markdown(soft(f"<span style='font-size:20px'><b>Trust level: {level}.</b> {esc(line)}</span><br>{esc(b['plain'])}", colour), unsafe_allow_html=True)

    section("What your result rests on", "lavender", "Each input counts by how much it moves your profit. Green and blue are solid; yellow and red are not checked yet.")
    bar(b)
    st.markdown(f"**{esc(b['fix'])}** The Run a test page has a desk test for each, no customers needed.")
    with st.expander("Input by input"):
        st.dataframe(pd.DataFrame([{"Input": i["name"], "How much it matters": pct(i["weight"]), "Where it comes from": dict((g[0], g[1]) for g in T.GROUPS)[i["group"]]}
                                   for i in b["inputs"]]), hide_index=True, width="stretch")

    section("Where every number comes from", "sky", "Open a link to see the original source. Rows marked as typical figures or assumptions are the ones to check.")
    m = MZ.size(r, state.get("market_overrides"), state.get("panel"))
    rows = []
    for x in T.items(r, m, state):
        k, _ = KIND.get(x["kind"], (x["kind"], "info"))
        v = x["value"]
        val = "–" if v is None else (aed(v) + ("/month" if x["unit"] == "AED/month" else "") if str(x["unit"]).startswith("AED")
                                    else f"{v:.1f}%" if x["unit"] in ("%", "% of sales") else approx(v))
        rows.append({"Number": x["number"], "Value": val, "Type": k, "Source": x["source"] + (f" ({x['year']})" if x["year"] else ""), "Link": x["url"] or None,
                     "How to check it yourself": x["check"]})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=36 * (len(rows) + 1) + 4,
                 column_config={"Link": st.column_config.LinkColumn(display_text="open source")})

    section("What the app never does", "mint")
    st.markdown("- **It never counts simulations or AI as evidence.** Simulated customers and AI research are shown, labelled, and given zero weight.\n"
                "- **It never invents sources.** Every published figure has its source and year; every business on the competitor map links to its listing.\n"
                "- **It shows ranges, not false precision.** Market sizes and outcomes come with low and high values.\n"
                "- **It tells you what it doesn't know.** Typical figures are labelled as such until you check them.")

    section("How the app itself is checked", "peach")
    v = PD.vintage()
    st.markdown(f"- **{T.test_count()} automated checks** run on every change to the app (sums, payback, evidence weights, desk tests, data imports, access rights).\n"
                "- **Population check:** the simulated UAE population is compared with official emirate and gender shares (Methods page, within 2 points).\n"
                "- **Chance check:** the stability test reruns your forecast with five different random seeds to show how much is luck (Methods page).\n"
                "- **Reality check:** once real monthly results are logged, the calibration log shows how often reality fell inside the forecast range.\n"
                f"- **Data age:** published figures range from {v['oldest']} to {v['newest']}; anything over two years old is flagged.")

    section("Why did my numbers change?", "rose", "Numbers change for two reasons: you changed an input or logged evidence (see Version history), or the app was improved.")
    for c in M.CHANGELOG:
        with st.expander(f"Version {c['version']} · {c['date']}", expanded=c is M.CHANGELOG[1]):
            st.markdown("\n".join(f"- {esc(x)}" for x in c["changes"]) + f"\n\n**Effect on results:** {esc(c['effect'])}")
    st.caption(f"This project was last calculated with version {(r.get('run_info') or {}).get('model_version', 'before 2026.11')}. "
               "Nothing changes by itself: published figures are updated only when the app is updated, and live data (search demand, social posts, nearby businesses) "
               "only when you fetch it.")
