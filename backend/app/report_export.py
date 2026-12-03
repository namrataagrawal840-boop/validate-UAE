"""The shareable report: a PDF (summary, the five answers, evidence, tests, method, sources, run stamp) and a short
slide deck. Both are built from the same content, so they never disagree with the app."""
import datetime as dt
import io
import os

from . import methods as M
from . import evidence as EV
from . import trust as T
from . import nearby as NB

from . import desk_tests as DT

MEANING = {"launch": "Go ahead, but start lean and compare the first months with the plan.",
           "pivot": "Go ahead only with the changes listed: as described, the plan misses your limits.",
           "test": "Don't spend big yet. Do the checks on the 'What to check next' slide first; most need no customers.",
           "stop": "Don't put money into this version of the idea. Change the idea, the price or the costs and test again."}
GLOSSARY = [("TAM / SAM / SOM", "All the people who use this kind of service (TAM), those one business like yours can reach (SAM), and those you could realistically win (SOM)."),
            ("Payback month", "The month your total cash, after the setup costs, is back to zero: you have your money back."),
            ("Typical / safe payback", "Typical: half of the simulated futures have paid back by then. Safe: 6 in 10 have."),
            ("Simulated futures", "The app plays out thousands of possible versions of the next few years, each with different costs, demand and luck."),
            ("Value (NPV)", "What the business is worth to you over the plan, after paying back what you put in. Money later counts a little less than money now."),
            ("Budget risk", "The chance of needing more cash than your budget at some point."),
            ("Desk test", "A check you can do alone, without customers: quotes, competitor prices, review counts, published figures."),
            ("Evidence confidence", "How much of what decides the result is backed by checked, real-world sources. Simulations and AI count for nothing."),
            ("Direct / indirect competitor", "Direct sells the same thing; indirect meets the same need another way.")]

FONT_DIR = os.path.join(os.path.dirname(__file__), "assets", "fonts")
INK, MUTED = (43, 48, 71), (107, 113, 137)
ACCENT = {"launch": (63, 143, 114), "pivot": (63, 111, 174), "test": (140, 109, 26), "stop": (165, 80, 95)}


def _aed(v):
    if v is None: return "–"
    a = abs(v); s = f"{a / 1e9:.1f}B" if a >= 1e9 else f"{a / 1e6:.1f}M" if a >= 1e6 else f"{round(a / 1e3)}k" if a >= 1e4 else f"{a:,.0f}"
    return ("−" if v < 0 else "") + "AED " + s


def _approx(v):
    if v is None: return "–"
    a = abs(v)
    return f"{a / 1e6:.1f}M" if a >= 1e6 else f"{float(f'{a:.2g}') / 1e3:g}k" if a >= 1e3 else f"{float(f'{a:.2g}'):g}"


def content(r, state, market, ledger, hypotheses, project_name, author=""):
    """Everything the report says, as plain data."""
    b = r["brief"]; f = r["stages"]["forecast"]; F = r["finance"]; pv = F.get("payback") or {}; L = r["limits"]; v = r["validation"]
    R = market.get("ranges") or {}
    rng = lambda k: f"{_approx(R[k][0])}–{_approx(R[k][1])}" if k in R else _approx(market[k]["people"])
    pay = (f"Typical payback in month {pv['typical']}" if pv.get("typical") else f"Typical payback beyond {f['horizon']} months") + \
          (f"; {round(L['min_payback'] * 10)} in 10 futures by month {pv['safe']}" if pv.get("safe") else "") + f"; limit {f['horizon']} months ({'passes' if pv.get('passes') else 'misses'})."
    tests = state.get("desk_tests") or {}
    real = [x for x in ledger if EV.is_real(x)]
    tb = T.breakdown(r)
    nb = state.get("nearby") or {}; ns = NB.summary(nb) if nb.get("places") else None
    sc = F["scenarios"]
    extra = dict(
        meaning=MEANING[b["code"]], trust=tb, trust_groups=[(name, tb["shares"][k], colour) for k, name, colour, _ in T.GROUPS],
        sources=[x for x in T.items(r, market, state) if x["url"]][:8],
        market=dict(tam=R.get("tam", (market["tam"]["people"],) * 2), sam=R.get("sam", (market["sam"]["people"],) * 2), som=R.get("som", (market["som"]["people"],) * 2),
                    tam_aed=market["tam"]["aed"], area=market.get("area", "")),
        nearby=dict(summary=ns, area=nb.get("area"), radius=nb.get("radius_km"), sources=nb.get("sources"), direct=[(p["name"], p["distance_km"]) for p in nb.get("places", []) if p["kind"] == "direct"][:6]) if ns else None,
        typical_rivals=[(x["name"], x["type"]) for x in r["competition"]["competitors"][:5]],
        payback=pv, horizon=f["horizon"], cash_ready=F["runway"]["cash_need_p90"], p_ruin=f["p_ruin"], max_ruin=L["max_ruin"], bep=r["unit"]["bep_customers"],
        futures=[(n, sc[k]["npv"], sc[k]["payback_month"], sc[k]["budget_lasts"]) for k, n in (("bad", "Bad case"), ("typical", "Typical case"), ("good", "Good case"))],
        matters=F["tornado"]["rows"][0]["name"], recommended=[t["name"] for t in DT.recommend(r, state, set(tests), top=3)], glossary=GLOSSARY)
    return dict(**extra,
        title=project_name, author=author, date=dt.date.today().strftime("%d %B %Y"), code=b["code"], verdict=b["label"], plain=b["plain"], reasons=b["reasons"],
        idea=r["idea"]["brief"], where=f"{r['intake'].get('emirate')} · {r['intake'].get('setup')}",
        numbers=[("Typical payback", f"month {pv['typical']}" if pv.get("typical") else f"> {f['horizon']} months"),
                 ("Budget risk", f"{f['p_ruin']:.0%} (limit {L['max_ruin']:.0%})"), ("Evidence confidence", f"{r['evidence']['strength']:.0%}"),
                 ("Validation score", f"{round(v['score'])}/100" + (" (capped)" if v.get("capped") else ""))],
        parts=[(p["name"], round(p["score"]), p["basis"]) for p in (v.get("parts") or {}).values()],
        answers=[("Is there a market?", f"About {rng('tam')} people use this kind of service ({_aed(market['tam']['aed'])} a year); one business can reach {rng('sam')} and could win {rng('som')} customers."),
                 ("Do customers want it?", ("A simulated panel was run (simulated, zero evidence weight). " if state.get("panel") else "") +
                  f"{sum(1 for t in tests.values() if t.get('status') == 'done')} desk tests done; {len(real)} real-world evidence records."),
                 ("Does the money work?", f"About {_approx(r['unit']['bep_customers'])} customers needed to cover monthly costs. {pay} Have about {_aed(F['runway']['cash_need_p90'])} ready."),
                 ("Who are the rivals?", r["competition"]["headline"])],
        market_steps=[(s["label"].replace("…", ""), _approx(s["people"]), s.get("source") or "", s.get("year")) for s in market["steps"]],
        tests=[(t.get("name", k), t.get("status"), t.get("finding") or "", t.get("direction") or "") for k, t in tests.items()],
        evidence=[(x.get("claim") or "", EV.TYPES.get(x.get("ev_type"), ("",))[0], f"{EV.weight(x)[0]:.2f}", x.get("source_url") or "") for x in real],
        hypotheses=[(h["statement"], h.get("status") or "planned") for h in hypotheses],
        next5=[(a["action"], a["why"]) for a in b["next5"]],
        risks=b["risks"], run=r.get("run_info") or {}, models=M.MODELS, limits=M.LIMITS,
        disclaimer="Decision support, not financial advice. Simulated and AI-generated figures are never real customer behaviour and carry no evidence weight.")


def pdf(c):
    from fpdf import FPDF
    p = FPDF(format="A4"); p.set_margins(18, 16, 18); p.set_auto_page_break(True, 16)
    p.add_font("DV", "", os.path.join(FONT_DIR, "DejaVuSans.ttf")); p.add_font("DV", "B", os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf"))
    W = p.w - 36

    def h(t, size=13):
        p.ln(3); p.set_font("DV", "B", size); p.set_text_color(*INK); p.multi_cell(W, 7, t, new_x="LMARGIN", new_y="NEXT"); p.ln(1)

    def para(t, size=10, color=INK, bold=False):
        p.set_font("DV", "B" if bold else "", size); p.set_text_color(*color); p.multi_cell(W, 5.2, t, new_x="LMARGIN", new_y="NEXT"); p.ln(1)

    def table(head, rows, widths, size=8.5):
        p.set_font("DV", "B", size); p.set_text_color(*INK); p.set_fill_color(244, 242, 255)
        with p.table(cell_fill_color=(250, 249, 255), cell_fill_mode="ROWS", col_widths=widths, text_align="LEFT", line_height=4.6, first_row_as_headings=True, borders_layout="HORIZONTAL_LINES") as t:
            rw = t.row()
            for x in head: rw.cell(x)
            p.set_font("DV", "", size)
            for row in rows:
                rw = t.row()
                for x in row: rw.cell(str(x if x is not None else ""))
        p.ln(2)

    p.add_page()
    p.set_font("DV", "", 9); p.set_text_color(*MUTED); p.cell(W, 5, f"ValidateUAE report · {c['date']}" + (f" · prepared by {c['author']}" if c["author"] else ""), new_x="LMARGIN", new_y="NEXT")
    p.set_font("DV", "B", 20); p.set_text_color(*INK); p.multi_cell(W, 10, c["title"], new_x="LMARGIN", new_y="NEXT")
    para(c["where"], 9.5, MUTED)
    p.set_fill_color(*[min(255, x + 175) for x in ACCENT[c["code"]]]); p.set_text_color(*ACCENT[c["code"]]); p.set_font("DV", "B", 15)
    p.cell(W, 11, f"  Recommendation: {c['verdict']}", fill=True, new_x="LMARGIN", new_y="NEXT"); p.ln(2)
    para(c["plain"], 10.5)
    para("What this means for you: " + c["meaning"], 10.5, bold=True)
    for x in c["reasons"]: para("• " + x, 9.5)
    table(["Measure", "Value"], c["numbers"], (45, 55))
    if c["parts"]: table(["Score part", "Score", "Based on"], c["parts"], (35, 12, 53))
    t = c["trust"]
    h(f"How much to trust this: {t['level']}")
    para(t["plain"], 10); para(t["fix"], 10, bold=True)
    table(["Where the inputs that decide the result come from", "Share"], [(name, f"{v:.0%}") for name, v, _ in c["trust_groups"]], (75, 25))
    if c["sources"]: table(["Published source", "Year", "Link"], [(x["source"], x.get("year") or "", x["url"]) for x in c["sources"]], (50, 10, 40), 8)
    h("The idea"); para(c["idea"])
    h("The four answers")
    for q, a in c["answers"]: para(q, 10.5, bold=True); para(a, 9.8)
    if c.get("nearby"):
        nb = c["nearby"]; ns = nb["summary"]
        h(f"Nearby competitors: {ns['direct']} direct, {ns['indirect']} indirect within {nb['radius']:g} km of {nb['area']}")
        table(["Closest direct competitor", "Distance"], [(n, f"{d:.1f} km") for n, d in nb["direct"]], (80, 20))
        para(f"Source: {' + '.join(nb['sources'])}. Map listings can miss small or new businesses.", 8.5, MUTED)
    h("Market size, step by step"); table(["Step", "People", "Source", "Year"], c["market_steps"], (30, 12, 50, 8), 8)
    h("Next five actions")
    for i, (a, why) in enumerate(c["next5"]): para(f"{i + 1}. {a}", 9.8, bold=True); para(why, 9, MUTED)
    if c["risks"]: h("Financial risks"); [para("• " + x, 9.5) for x in c["risks"]]
    h("Tests done without customers (desk tests)")
    table(["Test", "Status", "Finding"], [(n, s, fnd) for n, s, fnd, _ in c["tests"]], (32, 12, 56)) if c["tests"] else para("No desk tests logged yet.", 9.5, MUTED)
    h("Real-world evidence")
    table(["Claim", "Type", "Weight", "Source"], c["evidence"], (42, 24, 10, 24), 8) if c["evidence"] else para("No real-world evidence records yet: the recommendation rests on typical figures and estimates.", 9.5, MUTED)
    if c["hypotheses"]: h("Hypotheses"); table(["Statement", "Status"], c["hypotheses"], (80, 20))
    p.add_page(); h("Words used in this report", 14)
    for a, b_ in c["glossary"]: para(a, 10, bold=True); para(b_, 9.5)
    h("Appendix A · Method", 14)
    for m in c["models"]:
        para(m["name"], 10.5, bold=True); para(f"What it does: {m['what']}", 9); para(f"Assumes: {m['assumes']}", 9); para(f"Limits: {m['limits']}", 9)
        if m["refs"]: para("References: " + "; ".join(m["refs"]), 8.5, MUTED)
    h("Known limits"); [para("• " + x, 9) for x in c["limits"]]
    h("Appendix B · Reproducibility", 14)
    ri = c["run"]
    table(["Item", "Value"], [("Model version", ri.get("model_version", "–")), ("Random seed", ri.get("seed", "–")), ("Simulated futures", ri.get("runs", "–")),
                              ("Safety standard", f"{ri.get('safety_standard', .6):.0%}"), ("Input fingerprint", ri.get("input_hash", "–")),
                              ("Computed at (UTC)", ri.get("computed_at", "–")), ("Published data checked", (ri.get("data_vintage") or {}).get("checked", "–"))], (40, 60))
    para(c["disclaimer"], 8.5, MUTED)
    return bytes(p.output())


def slides(c):
    """A beginner-friendly deck: each slide's title is its answer, one picture, and a 'what this means for you' box."""
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

    pr = Presentation(); pr.slide_width, pr.slide_height = Inches(13.333), Inches(7.5)
    blank = pr.slide_layouts[6]
    rgb = lambda t: RGBColor(*t)
    hexrgb = lambda h: RGBColor(int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))
    PALE = {"lav": (238, 236, 255), "mint": (226, 244, 236), "sky": (228, 238, 252), "butter": (255, 246, 214), "rose": (252, 232, 236)}
    total = 11
    state = dict(n=0)

    def text(slide, x, y, w, h, lines, size=16, bold=False, colour=INK, align=None, anchor=None):
        tf = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame; tf.word_wrap = True
        if anchor: tf.vertical_anchor = anchor
        for k, l in enumerate(lines if isinstance(lines, list) else [lines]):
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            b_ = bold or (isinstance(l, str) and l.startswith("**"))
            p.text = l.strip("*") if isinstance(l, str) else str(l); p.space_after = Pt(6)
            if align: p.alignment = align
            for run in p.runs: run.font.size = Pt(size); run.font.bold = b_; run.font.color.rgb = rgb(colour)
        return tf

    def box(slide, x, y, w, h, fill, lines, size=15, colour=INK, bold=False):
        sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        sh.fill.solid(); sh.fill.fore_color.rgb = rgb(fill); sh.line.fill.background(); sh.adjustments[0] = .12
        tf = sh.text_frame; tf.word_wrap = True; tf.margin_left = tf.margin_right = Inches(.25); tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        for k, l in enumerate(lines):
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            b_ = bold or l.startswith("**"); p.text = l.strip("*"); p.space_after = Pt(4)
            for run in p.runs: run.font.size = Pt(size); run.font.bold = b_; run.font.color.rgb = rgb(colour)
        return sh

    def slide(question, answer, meaning=None):
        state["n"] += 1
        s_ = pr.slides.add_slide(blank)
        text(s_, .6, .35, 12, .4, question.upper(), 12, True, MUTED)
        text(s_, .6, .7, 12.1, 1.1, answer, 28, True)
        if meaning: box(s_, .6, 6.05, 12.1, .85, PALE["lav"], [f"**What this means for you: {meaning}"], 15)
        text(s_, .6, 7.0, 9, .35, f"ValidateUAE · {c['title']} · {c['date']} · simulated estimates, not guarantees", 10, colour=MUTED)
        text(s_, 11.7, 7.0, 1.0, .35, f"{state['n']} / {total}", 10, colour=MUTED, align=PP_ALIGN.RIGHT)
        return s_

    mk = lambda lo, hi: _approx(lo) if _approx(lo) == _approx(hi) else f"{_approx(lo)}–{_approx(hi)}"
    pv = c["payback"]; h = c["horizon"]

    # 1 title
    s_ = slide("ValidateUAE report", c["title"])
    text(s_, .6, 2.0, 12, 1.6, [c["idea"], c["where"]], 18, colour=MUTED)
    box(s_, .6, 3.9, 12.1, 1.6, PALE["sky"], ["**How to read this deck",
        "Each slide answers one question, and its title is the answer. Numbers come from published UAE statistics, your own inputs and checks, "
        "and thousands of simulated futures. The last slide explains the words used."], 15)
    # 2 the answer
    s_ = slide("What do we recommend?", f"Our answer: {c['verdict']}", c["meaning"])
    colour = ACCENT[c["code"]]
    box(s_, .6, 2.0, 12.1, 1.0, tuple(min(255, x + 175) for x in colour), [c["plain"]], 17, colour=INK, bold=True)
    text(s_, .6, 3.2, 12.1, 2.8, ["• " + x for x in c["reasons"][:3]], 15)
    # 3 market
    M_ = c["market"]
    s_ = slide("Is there a market?", f"Yes: about {mk(*M_['tam'])} people use this kind of service" + (f" in {M_['area']}" if M_["area"] else ""),
               f"You don't need the whole market: winning around {mk(*M_['som'])} customers is the realistic goal, and about {_approx(c['bep'])} cover your monthly costs.")
    for k, (lab, key, w, fill) in enumerate([("People who use this kind of service", "tam", 12.1, PALE["sky"]), ("…that one business like yours can reach", "sam", 9.0, PALE["lav"]),
                                              ("…that you could realistically win", "som", 6.0, PALE["mint"])]):
        box(s_, .6 + (12.1 - w) / 2, 2.0 + k * 1.3, w, 1.1, fill, [f"**{mk(*M_[key])} people", lab], 16)
    # 4 competitors
    nb = c["nearby"]
    if nb:
        ns = nb["summary"]
        s_ = slide("Who else is nearby?", f"{ns['direct']} direct and {ns['indirect']} indirect competitors within {nb['radius']:g} km of {nb['area']}",
                   {"crowded": "It's crowded: you need a clear reason for people to pick you over the places next door.",
                    "busy": "Competition is real but there's room for a well-positioned newcomer.",
                    "open": "Few direct rivals nearby. Check why: low demand, or a gap nobody fills?"}[ns["level"]])
        text(s_, .6, 2.0, 6.5, 3.8, ["**Closest direct competitors"] + [f"• {n} — {d:.1f} km" for n, d in nb["direct"]] or ["None found"], 16)
        box(s_, 7.5, 2.0, 5.2, 3.6, PALE["butter"], [f"**{ns['direct_1km']} direct within 1 km", f"Nearest: {ns['nearest_direct']:.1f} km" if ns["nearest_direct"] is not None else "No direct rival found",
                                                      (f"Average rating {ns['avg_rating']:.1f}★" if ns["avg_rating"] else "Ratings need Google Places"), f"Source: {' + '.join(nb['sources'])}"], 16)
    else:
        s_ = slide("Who else does this?", "These kinds of businesses already compete for your customers",
                   "Run 'Nearby competitors' in the app with your neighbourhood to see the real businesses around you on a map.")
        text(s_, .6, 2.0, 12, 3.8, [f"• {n} ({t})" for n, t in c["typical_rivals"]], 17)
    # 5 payback
    if pv.get("typical"):
        ans = f"You most likely get your money back in month {pv['typical']}" + (f"; plan for month {pv['safe']} to be safe" if pv.get("safe") else "")
    else:
        ans = f"In most futures you don't get your money back within {h} months"
    s_ = slide("When do you get your money back?", ans,
               (f"Your limit is {h} months, so this passes." if pv.get("passes") else f"Your limit is {h} months, so this does not pass yet.")
               + f" Have about {_aed(c['cash_ready'])} ready.")
    sp = pv.get("spread") or []
    cats = [("Fast (1 in 10 futures do better)", sp[0] if sp else None), ("Typical (half the futures)", pv.get("typical")), (f"Safe ({round(pv.get('standard', .6) * 10)} in 10 futures)", pv.get("safe"))]
    cd = CategoryChartData(); cd.categories = [x for x, _ in cats] + ["Your limit"]
    cd.add_series("Month money is back", [v if v else h + 6 for _, v in cats] + [h])
    gf = s_.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(.6), Inches(2.0), Inches(8.2), Inches(3.9), cd); ch = gf.chart
    ch.has_legend = False; pl = ch.plots[0]; pl.has_data_labels = True; pl.data_labels.font.size = Pt(13); pl.data_labels.number_format = '"month "0'; pl.data_labels.number_format_is_linked = False
    pl.gap_width = 60; ch.category_axis.tick_labels.font.size = Pt(12); ch.value_axis.visible = False; ch.value_axis.has_major_gridlines = False; ch.category_axis.reverse_order = True
    for k, pt in enumerate(pl.series[0].points):
        pt.format.fill.solid(); pt.format.fill.fore_color.rgb = rgb((200, 200, 210) if k == 3 else (143, 179, 232))
    box(s_, 9.1, 2.0, 3.6, 3.9, PALE["butter"], [f"**Budget risk: {c['p_ruin']:.0%}", f"Chance of needing more cash than your budget (your limit {c['max_ruin']:.0%}).", "",
                                                 f"**Customers to break even: {_approx(c['bep'])}", f"What matters most: {c['matters'].lower()}"], 14)
    # 6 three futures
    s_ = slide("What could the next few years look like?", "Three possible futures, from bad to good",
               "Plan for the bad case: make sure you could live with it. The typical case is the most likely; the good case is not a promise.")
    tb = s_.shapes.add_table(4, 4, Inches(.6), Inches(2.0), Inches(12.1), Inches(2.6)).table
    for j, hd in enumerate(["Future", "Value to you (NPV)", "Money back", "Budget"]): tb.cell(0, j).text = hd
    for k, (n, v_, pm, ok) in enumerate(c["futures"]):
        for j, val in enumerate([n, _aed(v_), f"month {pm}" if pm else f"not within {h} months", "lasts" if ok else "runs out"]): tb.cell(k + 1, j).text = val
    for row in tb.rows:
        for cell in row.cells:
            for p in cell.text_frame.paragraphs:
                for run in p.runs: run.font.size = Pt(16)
    text(s_, .6, 4.8, 12.1, 1.0, "These are ranked by total value, not speed: a future that grows bigger can be worth more and still take longer to pay back, because every new customer costs marketing money first.", 13, colour=MUTED)
    # 7 risks
    s_ = slide("What could go wrong?", "The risks to watch", "Each risk has a check you can do now; the next slides show which.")
    text(s_, .6, 2.0, 12.1, 3.9, ["• " + x for x in (c["risks"] or ["No major financial risks flagged."])[:5]], 16)
    # 8 trust
    t = c["trust"]
    s_ = slide("How much can you trust these numbers?", f"Trust level: {t['level']}", t["fix"])
    cd = CategoryChartData(); cd.categories = ["What decides the result"]
    groups = [g for g in c["trust_groups"] if g[1] >= .005]
    for name, v_, _ in groups: cd.add_series(name, [round(v_ * 100)])
    gf = s_.shapes.add_chart(XL_CHART_TYPE.BAR_STACKED_100, Inches(.6), Inches(2.0), Inches(12.1), Inches(1.9), cd); ch = gf.chart
    ch.has_legend = True; ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False; ch.legend.font.size = Pt(12)
    ch.value_axis.visible = False; ch.category_axis.visible = False; ch.value_axis.has_major_gridlines = False
    for ser, (_, _, colour) in zip(ch.plots[0].series, groups):
        ser.format.fill.solid(); ser.format.fill.fore_color.rgb = hexrgb(colour)
    ch.plots[0].has_data_labels = True; ch.plots[0].data_labels.number_format = '0"%"'; ch.plots[0].data_labels.number_format_is_linked = False; ch.plots[0].data_labels.font.size = Pt(12)
    srcs = "; ".join(x["source"] + (f" ({x['year']})" if x.get("year") else "") for x in c["sources"][:4])
    text(s_, .6, 4.0, 12.1, 2.0, [t["plain"]] + ([f"Published sources used: {srcs}"] if srcs else []), 13)
    # 9 checks
    done = [(n, f) for n, st_, f, _ in c["tests"] if st_ == "done"]
    s_ = slide("What has been checked?", (f"{len(done)} desk test{'s' if len(done) != 1 else ''} done (no customers needed)" if done else "Nothing checked yet: here is where to start"),
               "Each check replaces a typical figure with a real one for your business. No customers are needed.")
    text(s_, .6, 2.0, 6.0, 3.9, ["**Done"] + ([f"• {n}: {f}" for n, f in done] or ["Nothing yet"]), 14)
    text(s_, 6.9, 2.0, 5.8, 3.9, ["**What to check next"] + [f"• {x}" for x in c["recommended"]], 14)
    # 10 next steps
    s_ = slide("What should you do next?", "Your next five steps")
    text(s_, .6, 2.0, 12.1, 4.0, [f"{k + 1}. {a}" for k, (a, _) in enumerate(c["next5"])], 17)
    # 11 glossary
    s_ = slide("Words used in this deck", "What the terms mean")
    text(s_, .6, 1.9, 12.1, 5.0, sum(([f"**{a}", b] for a, b in c["glossary"]), []), 12)
    buf = io.BytesIO(); pr.save(buf); return buf.getvalue()
